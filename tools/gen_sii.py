#!/usr/bin/env python3
# Licensed under the GNU General Public License version 2 with exceptions. See
# LICENSE file in the project root for full license information.
"""Generate an EtherCAT SII (Slave Information Interface / slave EEPROM) image
from an ESI XML file.

US-ZBD-02 (DesignDoc_US-ZBD-02_20260625T1130, RQ1/RQ4/RQ5). The ESI
(``slave.xml``) is the single source of truth (Assumption A6); this tool parses
it and emits a byte-for-byte SII image plus a portable C source so a SOES
application can serve a *preconfigured* EEPROM instead of relying on whatever is
in the platform's physical EEPROM.

Outputs
  --bin OUT.bin   raw SII image (flash a physical EEPROM, Mode B)
  --c   OUT.c     const uint8_t array + size (embed + emulate, Mode A)
  --h   OUT.h     matching extern declarations

SII binary layout (ETG.1000.6, little-endian, anchored against the committed
known-good image applications/rtl_xmc4_dynpdo/sii_eeprom.bin):

    word 0x00..0x06  config area (PDI control/config, alias, reserved)
    word 0x07        config-area checksum (CRC8, poly 0x07, init 0xFF)
    word 0x08..0x0F  identity (Vendor / Product / Revision / Serial, u32 LE)
    word 0x10..0x13  reserved
    word 0x14..0x17  bootstrap mailbox (rx off/size, tx off/size)
    word 0x18..0x1B  standard  mailbox (rx off/size, tx off/size)
    word 0x1C        mailbox protocols bitmask
    word 0x1D..0x3D  reserved
    word 0x3E        size code  ((bytes / 128) - 1)
    word 0x3F        version (= 1)
    word 0x40..      category TLVs: STRINGS(10) General(30) FMMU(40)
                     SyncM(41) TxPDO(50)/RxPDO(51), terminated by End(0xFFFF)

NOTE on the mailbox section: the approved design's §8.2 byte-offset table places
the bootstrap mailbox at 0x10, the standard mailbox at 0x14 and the protocol word
at 0x18. That table is inconsistent with ETG.1000.6 and with the known-good
reference image the same design mandates matching (§7.1.3, §7.1.5, test T6). This
generator implements the standards-correct layout above so the produced SII is
accepted by an EtherCAT master (RQ4). The discrepancy is escalated to WA01-Design
in the Verification Plan. For the zynqmp_beckhoff_demo the bootstrap and standard
mailboxes are identical (1000 05CE 15CE 05CE), so the design's expected values at
words 0x14..0x17 are preserved either way.

Pure Python 3 standard library only (Assumption A7); no third-party packages and
no toolchain-specific objcopy (Constraint C3, RQ5).
"""

import argparse
import struct
import sys
import xml.etree.ElementTree as ET


# --------------------------------------------------------------------------- #
# Low-level serialisation helpers
# --------------------------------------------------------------------------- #
def crc8(data):
    """ESC SII config-area checksum (Constraint C4): poly 0x07, init 0xFF."""
    crc = 0xFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if (crc & 0x80) else (crc << 1) & 0xFF
    return crc


def w16(value):
    return struct.pack("<H", value & 0xFFFF)


def w32(value):
    return struct.pack("<I", value & 0xFFFFFFFF)


def category(ctype, payload):
    """Frame a category as type/size(words)/payload, word-aligned."""
    if len(payload) & 1:
        payload = payload + b"\x00"
    return w16(ctype) + w16(len(payload) // 2) + bytes(payload)


def parse_int(text, default=0):
    """Parse an ESI numeric value: '#x1337', '0x1337', '#4919' or '4919'."""
    if text is None:
        return default
    text = text.strip()
    if not text:
        return default
    if text[:2].lower() == "#x":
        return int(text[2:], 16)
    if text[0] == "#":
        return int(text[1:], 10)
    return int(text, 0)


def parse_hexblob(text):
    """Parse an even-length hex string (e.g. '0010CE05CE15CE05') into bytes."""
    if text is None:
        return b""
    cleaned = "".join(text.split())
    if not cleaned:
        return b""
    if len(cleaned) & 1:
        raise ValueError("hex blob has an odd number of nibbles: %r" % text)
    return bytes.fromhex(cleaned)


# --------------------------------------------------------------------------- #
# CoE basic data-type code map (ETG.1000.6 / ETG.1020). Used for PDO entries.
# --------------------------------------------------------------------------- #
COE_TYPE = {
    "BOOL": 0x01, "BOOLEAN": 0x01,
    "SINT": 0x02, "INTEGER8": 0x02,
    "INT": 0x03, "INTEGER16": 0x03,
    "DINT": 0x04, "INTEGER32": 0x04,
    "USINT": 0x05, "UNSIGNED8": 0x05, "BYTE": 0x05,
    "UINT": 0x06, "UNSIGNED16": 0x06,
    "UDINT": 0x07, "UNSIGNED32": 0x07,
    "REAL": 0x08, "REAL32": 0x08,
    "LINT": 0x15, "INTEGER64": 0x15,
    "ULINT": 0x1B, "UNSIGNED64": 0x1B,
    "LREAL": 0x11, "REAL64": 0x11,
}

# SyncManager type code by manager name (ETG.1000.6 SyncM category).
SM_TYPE = {"MBOXOUT": 1, "MBOXIN": 2, "OUTPUTS": 3, "INPUTS": 4}

# FMMU usage code by FMMU name.
FMMU_USE = {"OUTPUTS": 1, "INPUTS": 2, "MBOXSTATE": 3}


# --------------------------------------------------------------------------- #
# String table (STRINGS category) with 1-based, de-duplicated indices.
# --------------------------------------------------------------------------- #
class StringTable:
    def __init__(self):
        self._strings = []  # index 0 means "no string"

    def add(self, text):
        if not text:
            return 0
        text = text.strip()
        if not text:
            return 0
        if text in self._strings:
            return self._strings.index(text) + 1
        self._strings.append(text)
        return len(self._strings)

    def category(self):
        payload = bytearray([len(self._strings) & 0xFF])
        for s in self._strings:
            raw = s.encode("ascii", "replace")[:255]
            payload.append(len(raw))
            payload += raw
        return category(10, payload)


# --------------------------------------------------------------------------- #
# ESI (EtherCATInfo) parsing
# --------------------------------------------------------------------------- #
class Esi(object):
    """Flat view of the ESI fields needed to build the SII."""

    vendor_id = 0
    product_code = 0
    revision = 0
    serial = 0
    order_name = ""
    device_name = ""
    group_name = ""
    config_data = b""
    bootstrap = b""
    byte_size = 0
    sms = ()            # list of dicts: name, start, size, control, enable, type
    fmmus = ()          # list of usage codes
    pdos = ()           # list of dicts: tx, index, sm, name, entries[]
    mbx_protocols = 0


def _text(elem, default=""):
    return elem.text.strip() if (elem is not None and elem.text) else default


def _read_dtd_guard(path):
    """Reject a DOCTYPE/DTD to mitigate XXE / entity expansion (OWASP A05).

    ESI files do not use DTDs; their presence in a (possibly untrusted) ESI is a
    red flag, so we refuse to parse rather than hand it to the XML parser.
    """
    with open(path, "rb") as fh:
        head = fh.read(4096)
    if b"<!DOCTYPE" in head or b"<!ENTITY" in head:
        raise ValueError("ESI contains a DTD/entity declaration; refusing to parse")


def parse_esi(path, device_index=0, product=None):
    _read_dtd_guard(path)
    root = ET.parse(path).getroot()  # default parser does not fetch external entities
    esi = Esi()

    vendor_id_el = root.find("./Vendor/Id")
    esi.vendor_id = parse_int(_text(vendor_id_el))

    devices = root.findall("./Descriptions/Devices/Device")
    if not devices:
        raise ValueError("no <Device> found in ESI")

    device = None
    if product is not None:
        want = parse_int(product)
        for dev in devices:
            tp = dev.find("./Type")
            if tp is not None and parse_int(tp.get("ProductCode")) == want:
                device = dev
                break
        if device is None:
            raise ValueError("no <Device> with ProductCode %s" % product)
    else:
        if device_index >= len(devices):
            raise ValueError("device index %d out of range (%d devices)"
                             % (device_index, len(devices)))
        device = devices[device_index]

    type_el = device.find("./Type")
    esi.product_code = parse_int(type_el.get("ProductCode") if type_el is not None else None)
    esi.revision = parse_int(type_el.get("RevisionNo") if type_el is not None else None)
    esi.order_name = _text(type_el)

    serial_el = device.find("./Info/SerialNo")
    esi.serial = parse_int(_text(serial_el))

    name_el = device.find("./Name")
    esi.device_name = _text(name_el, esi.order_name)

    # Group name: resolve the device <GroupType> against the <Groups> table,
    # falling back to the GroupType text itself.
    group_type = _text(device.find("./GroupType"))
    esi.group_name = group_type
    for grp in root.findall("./Descriptions/Groups/Group"):
        if _text(grp.find("./Type")) == group_type:
            esi.group_name = _text(grp.find("./Name"), group_type)
            break

    # Sync managers (document order: MBoxOut, MBoxIn, Outputs, Inputs).
    sms = []
    for sm in device.findall("./Sm"):
        name = _text(sm)
        sms.append({
            "name": name,
            "start": parse_int(sm.get("StartAddress")),
            "size": parse_int(sm.get("DefaultSize")),
            "control": parse_int(sm.get("ControlByte")),
            "enable": parse_int(sm.get("Enable"), 1),
            "type": SM_TYPE.get(name.upper(), 0),
        })
    esi.sms = sms

    # FMMUs.
    esi.fmmus = [FMMU_USE.get(_text(f).upper(), 0) for f in device.findall("./Fmmu")]

    # PDOs (RxPdo -> category 51, TxPdo -> category 50), document order.
    pdos = []
    for tag, is_tx in (("RxPdo", False), ("TxPdo", True)):
        for pdo in device.findall("./" + tag):
            entries = []
            for entry in pdo.findall("./Entry"):
                entries.append({
                    "index": parse_int(_text(entry.find("./Index"))),
                    "subindex": parse_int(_text(entry.find("./SubIndex"))),
                    "bitlen": parse_int(_text(entry.find("./BitLen"))),
                    "name": _text(entry.find("./Name")),
                    "datatype": COE_TYPE.get(_text(entry.find("./DataType")).upper(), 0),
                })
            pdos.append({
                "tx": is_tx,
                "index": parse_int(_text(pdo.find("./Index"))),
                "sm": parse_int(pdo.get("Sm")),
                "name": _text(pdo.find("./Name")),
                "entries": entries,
            })
    esi.pdos = pdos

    # Mailbox protocol bitmask (word 0x1C) + per-protocol details.
    mbx = device.find("./Mailbox")
    proto = 0
    esi._coe = esi._foe = esi._eoe = esi._soe = esi._aoe = esi._voe = None
    if mbx is not None:
        bit = {"AoE": 0x01, "EoE": 0x02, "CoE": 0x04,
               "FoE": 0x08, "SoE": 0x10, "VoE": 0x20}
        for name, mask in bit.items():
            el = mbx.find("./" + name)
            if el is not None:
                proto |= mask
                setattr(esi, "_" + name.lower(), el)
    esi.mbx_protocols = proto

    # EEPROM block.
    eeprom = device.find("./Eeprom")
    if eeprom is not None:
        esi.config_data = parse_hexblob(_text(eeprom.find("./ConfigData")))
        esi.bootstrap = parse_hexblob(_text(eeprom.find("./BootStrap")))
        esi.byte_size = parse_int(_text(eeprom.find("./ByteSize")))
    return esi


# --------------------------------------------------------------------------- #
# Category builders
# --------------------------------------------------------------------------- #
def _coe_details(esi):
    el = getattr(esi, "_coe", None)
    if el is None:
        return 0
    val = 0x01  # Enable SDO
    if el.get("SdoInfo", "false").lower() == "true":
        val |= 0x02
    if el.get("PdoAssign", "false").lower() == "true":
        val |= 0x04
    if el.get("PdoUpload", "false").lower() == "true":
        val |= 0x08
    if el.get("CompleteAccess", "false").lower() == "true":
        val |= 0x10
    return val


def general_category(esi, group_idx, image_idx, order_idx, name_idx):
    data = bytearray(32)  # 16 words
    data[0] = group_idx & 0xFF
    data[1] = image_idx & 0xFF
    data[2] = order_idx & 0xFF
    data[3] = name_idx & 0xFF
    data[4] = 0  # reserved
    data[5] = _coe_details(esi)
    data[6] = 0x01 if getattr(esi, "_foe", None) is not None else 0x00
    data[7] = 0x01 if getattr(esi, "_eoe", None) is not None else 0x00
    # bytes 8..31 reserved (SoE/DS402 channels, sysman class, flags, EBus
    # current, physical ports) — left zero for this demo.
    return category(30, data)


def fmmu_category(esi):
    if not esi.fmmus:
        return b""
    return category(40, bytes(u & 0xFF for u in esi.fmmus))


def syncm_category(esi):
    if not esi.sms:
        return b""
    payload = bytearray()
    for sm in esi.sms:
        payload += w16(sm["start"]) + w16(sm["size"])
        payload += bytes([sm["control"] & 0xFF, 0x00,
                          0x01 if sm["enable"] else 0x00, sm["type"] & 0xFF])
    return category(41, payload)


def pdo_category(pdo, name_idx, entry_name_idx):
    payload = bytearray()
    payload += w16(pdo["index"])
    payload += bytes([len(pdo["entries"]) & 0xFF, pdo["sm"] & 0xFF, 0x00,
                      name_idx & 0xFF])
    payload += w16(0)  # flags
    for entry, eidx in zip(pdo["entries"], entry_name_idx):
        payload += w16(entry["index"])
        payload += bytes([entry["subindex"] & 0xFF, eidx & 0xFF,
                          entry["datatype"] & 0xFF, entry["bitlen"] & 0xFF])
        payload += w16(0)  # flags
    return category(50 if pdo["tx"] else 51, payload)


def build_categories(esi):
    strings = StringTable()
    order_idx = strings.add(esi.order_name)
    name_idx = strings.add(esi.device_name)
    group_idx = strings.add(esi.group_name)
    pdo_idx = []
    for pdo in esi.pdos:
        nidx = strings.add(pdo["name"])
        eidx = [strings.add(e["name"]) for e in pdo["entries"]]
        pdo_idx.append((nidx, eidx))

    cats = bytearray()
    cats += strings.category()
    cats += general_category(esi, group_idx, 0, order_idx, name_idx)
    cats += fmmu_category(esi)
    cats += syncm_category(esi)
    for pdo, (nidx, eidx) in zip(esi.pdos, pdo_idx):
        cats += pdo_category(pdo, nidx, eidx)
    cats += w16(0xFFFF)  # End category
    return bytes(cats)


# --------------------------------------------------------------------------- #
# SII image assembly
# --------------------------------------------------------------------------- #
def _next_pow2(value):
    p = 1
    while p < value:
        p <<= 1
    return p


def _size_word(byte_size):
    # ETG.1000.6 word 0x3E: EEPROM size in KiBit - 1 (1 KiBit = 128 bytes).
    return max(0, (byte_size // 128) - 1)


def validate(esi, image, warnings, errors):
    mbox_out = next((s for s in esi.sms if s["name"].upper() == "MBOXOUT"), None)
    mbox_in = next((s for s in esi.sms if s["name"].upper() == "MBOXIN"), None)
    if esi.mbx_protocols and (mbox_out is None or mbox_in is None):
        errors.append("mailbox protocols declared but MBoxOut/MBoxIn SyncManager missing")
    if mbox_out and mbox_in and mbox_out["size"] != mbox_in["size"]:
        warnings.append("MBoxOut size (%d) != MBoxIn size (%d)"
                        % (mbox_out["size"], mbox_in["size"]))
    for pdo in esi.pdos:
        if pdo["sm"] >= len(esi.sms):
            errors.append("PDO 0x%04X references SyncManager %d which does not exist"
                          % (pdo["index"], pdo["sm"]))
        for entry in pdo["entries"]:
            if entry["index"] != 0 and entry["datatype"] == 0:
                warnings.append("PDO entry 0x%04X:%02X has an unmapped data type"
                                % (entry["index"], entry["subindex"]))
    if esi.vendor_id == 0:
        warnings.append("Vendor Id is 0 (placeholder?)")
    # Re-verify the config-area checksum we wrote.
    if crc8(image[0:14]) != image[14]:
        errors.append("config-area CRC8 mismatch (internal error)")
    if image[-2:] != b"\xff\xff":
        errors.append("image does not end with the 0xFFFF End category")


def build_sii(esi, size_bytes=None, pad=0xFF):
    warnings = []
    errors = []
    img = bytearray()

    # Config area words 0x00..0x06 (14 bytes), from <Eeprom><ConfigData>.
    cfg = bytearray(14)
    take = min(len(esi.config_data), 14)
    cfg[0:take] = esi.config_data[0:take]
    img += cfg
    img += w16(crc8(bytes(cfg)))                       # word 0x07 checksum

    # Identity words 0x08..0x0F.
    img += w32(esi.vendor_id) + w32(esi.product_code)
    img += w32(esi.revision) + w32(esi.serial)

    # Words 0x10..0x13 reserved.
    img += b"\x00" * 8

    # Bootstrap mailbox words 0x14..0x17 (<Eeprom><BootStrap>, 8 bytes).
    boot = (esi.bootstrap + b"\x00" * 8)[:8]
    img += boot

    # Standard mailbox words 0x18..0x1B (from MBoxOut / MBoxIn SyncManagers).
    mbox_out = next((s for s in esi.sms if s["name"].upper() == "MBOXOUT"),
                    esi.sms[0] if esi.sms else None)
    mbox_in = next((s for s in esi.sms if s["name"].upper() == "MBOXIN"),
                   esi.sms[1] if len(esi.sms) > 1 else None)
    img += w16(mbox_out["start"] if mbox_out else 0)
    img += w16(mbox_out["size"] if mbox_out else 0)
    img += w16(mbox_in["start"] if mbox_in else 0)
    img += w16(mbox_in["size"] if mbox_in else 0)

    # Mailbox protocols word 0x1C.
    img += w16(esi.mbx_protocols)

    # Reserved words 0x1D..0x3D.
    img += b"\x00" * (0x3E * 2 - len(img))

    # Size (0x3E, filled once final size is known) + Version (0x3F).
    size_pos = len(img)
    img += w16(0) + w16(0x0001)

    # Category area.
    img += build_categories(esi)

    # Choose the final image size and pad/expand to it.
    content = len(img)
    requested = size_bytes or esi.byte_size or 0
    final = _next_pow2(max(requested, content, 128))
    if requested and requested < content:
        warnings.append("requested EEPROM size %d B is smaller than the %d B of "
                        "content; expanding to %d B" % (requested, content, final))
    img += bytes([pad & 0xFF]) * (final - len(img))
    img[size_pos:size_pos + 2] = w16(_size_word(final))

    validate(esi, img, warnings, errors)
    return bytes(img), warnings, errors


# --------------------------------------------------------------------------- #
# Output writers
# --------------------------------------------------------------------------- #
def write_bin(path, image):
    with open(path, "wb") as fh:
        fh.write(image)


def _c_array(name, image):
    lines = []
    for i in range(0, len(image), 12):
        chunk = image[i:i + 12]
        lines.append("   " + " ".join("0x%02X," % b for b in chunk))
    body = "\n".join(lines)
    return (
        "/* %s.c - GENERATED from the ESI by tools/gen_sii.py. DO NOT EDIT. */\n"
        "#include <stdint.h>\n"
        "#include <stddef.h>\n\n"
        "const uint8_t %s[] = {\n%s\n};\n"
        "const size_t %s_size = sizeof(%s);\n" % (name, name, body, name, name)
    )


def _c_header(name):
    guard = "__%s_H__" % name.upper()
    return (
        "/* %s.h - GENERATED from the ESI by tools/gen_sii.py. DO NOT EDIT. */\n"
        "#ifndef %s\n#define %s\n\n"
        "#include <stdint.h>\n#include <stddef.h>\n\n"
        "extern const uint8_t %s[];\n"
        "extern const size_t  %s_size;\n\n"
        "#endif /* %s */\n" % (name, guard, guard, name, name, guard)
    )


def write_c(path, name, image):
    with open(path, "w", newline="\n") as fh:
        fh.write(_c_array(name, image))


def write_h(path, name):
    with open(path, "w", newline="\n") as fh:
        fh.write(_c_header(name))


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def parse_args(argv):
    ap = argparse.ArgumentParser(
        prog="gen_sii.py",
        description="Generate an EtherCAT SII (slave EEPROM) image from an ESI XML file.")
    ap.add_argument("esi_xml", help="path to the ESI file (e.g. slave.xml)")
    ap.add_argument("--c", dest="c", default="sii_eeprom.c",
                    help="emit a C source with a const byte array (default: sii_eeprom.c)")
    ap.add_argument("--h", dest="h", default="sii_eeprom.h",
                    help="emit a matching header (default: sii_eeprom.h)")
    ap.add_argument("--bin", dest="bin", default="sii_eeprom.bin",
                    help="emit the raw SII binary (default: sii_eeprom.bin)")
    ap.add_argument("--var", default="sii_eeprom", help="C symbol name (default: sii_eeprom)")
    ap.add_argument("--size", type=lambda v: parse_int(v), default=None,
                    help="EEPROM image size in bytes; pad/expand to this")
    ap.add_argument("--pad", type=lambda v: parse_int(v) & 0xFF, default=0xFF,
                    help="pad value (default 0xFF, i.e. erased EEPROM)")
    ap.add_argument("--device-index", type=int, default=0,
                    help="select the Nth <Device> (default: 0)")
    ap.add_argument("--product", default=None,
                    help="select the <Device> by ProductCode instead of index")
    ap.add_argument("--strict", action="store_true",
                    help="fail (exit 2) on any ESI/SII inconsistency")
    ap.add_argument("--quiet", action="store_true", help="suppress warnings on stderr")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        esi = parse_esi(args.esi_xml, device_index=args.device_index, product=args.product)
        image, warnings, errors = build_sii(esi, size_bytes=args.size, pad=args.pad)
    except (OSError, ET.ParseError, ValueError) as exc:
        print("gen_sii: error: %s" % exc, file=sys.stderr)
        return 1

    if not args.quiet:
        for msg in warnings:
            print("gen_sii: warning: %s" % msg, file=sys.stderr)
    for msg in errors:
        print("gen_sii: error: %s" % msg, file=sys.stderr)
    if errors and args.strict:
        return 2

    try:
        if args.bin:
            write_bin(args.bin, image)
        if args.c:
            write_c(args.c, args.var, image)
        if args.h:
            write_h(args.h, args.var)
    except OSError as exc:
        print("gen_sii: error: %s" % exc, file=sys.stderr)
        return 1

    if not args.quiet:
        print("gen_sii: wrote %d bytes (vendor 0x%08X product 0x%08X rev 0x%08X)"
              % (len(image), esi.vendor_id, esi.product_code, esi.revision),
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
