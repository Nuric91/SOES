# SOES tools

## `gen_sii.py` — preconfigured SII (slave EEPROM) generator

`gen_sii.py` turns an EtherCAT **ESI** file (`slave.xml`) into a **SII** image —
the *Slave Information Interface* contents an EtherCAT Slave Controller serves
from its EEPROM. It lets a SOES application run from a **preconfigured** image
instead of depending on whatever is in the platform's physical EEPROM
(User Story **US-ZBD-02**, `DesignDoc_US-ZBD-02_20260625T1130`).

The ESI is the single source of truth: Vendor/Product/Revision/Serial, the
Sync-Manager map, the bootstrap and standard mailboxes, the mailbox protocols and
the object/PDO categories are all derived from it, so the generated SII stays
consistent with `ecat_options.h` and the object dictionary.

Pure Python 3 standard library — no third-party packages, no `objcopy`, runs the
same on the Windows dev host and on Linux CI.

### Usage

```sh
python tools/gen_sii.py ESI_XML [options]
```

| Option | Default | Meaning |
|--------|---------|---------|
| `--c OUT_C` | `sii_eeprom.c` | emit a C source with `const uint8_t sii_eeprom[]` + `sii_eeprom_size` |
| `--h OUT_H` | `sii_eeprom.h` | emit a matching header with `extern` declarations |
| `--bin OUT_BIN` | `sii_eeprom.bin` | emit the raw SII binary (to flash a physical EEPROM) |
| `--var NAME` | `sii_eeprom` | C symbol name |
| `--size BYTES` | from `<Eeprom><ByteSize>` / content | image size; pad/expand to this (rounded up to a power of two) |
| `--pad BYTE` | `0xFF` | pad value (erased EEPROM) |
| `--device-index N` | `0` | select the Nth `<Device>` |
| `--product CODE` | — | select the `<Device>` by `ProductCode` |
| `--strict` | off | exit `2` on any ESI/SII inconsistency |
| `--quiet` | off | suppress warnings on stderr |

Exit codes: `0` ok · `1` I/O or XML parse error · `2` validation failure (`--strict`).

Example:

```sh
python tools/gen_sii.py applications/zynqmp_beckhoff_demo/slave.xml \
    --c sii_eeprom.c --bin sii_eeprom.bin --strict
```

### SII binary layout (ETG.1000.6, little-endian)

| Word | Field |
|------|-------|
| `0x00`–`0x06` | config area (PDI control/config, station alias, reserved) |
| `0x07` | config-area checksum — CRC8, poly `0x07`, init `0xFF`, over bytes `0x00`–`0x0D` |
| `0x08`–`0x0F` | identity: Vendor ID, Product Code, Revision, Serial (`u32` LE) |
| `0x10`–`0x13` | reserved |
| `0x14`–`0x17` | bootstrap mailbox (rx offset/size, tx offset/size) |
| `0x18`–`0x1B` | standard mailbox (rx offset/size, tx offset/size) |
| `0x1C` | mailbox protocols bitmask (`AoE EoE CoE FoE SoE VoE`) |
| `0x1D`–`0x3D` | reserved |
| `0x3E` | size code `(bytes / 128) - 1` |
| `0x3F` | version (`= 1`) |
| `0x40`… | category TLVs: `STRINGS(10) General(30) FMMU(40) SyncM(41) TxPDO(50)/RxPDO(51)`, then `End(0xFFFF)` |

> The mailbox section follows ETG.1000.6 and the committed reference image
> `applications/rtl_xmc4_dynpdo/sii_eeprom.bin`. This differs from the byte-offset
> table in design §8.2 (escalated in `VerificationPlan_US-ZBD-02`); the standards
> layout above is what an EtherCAT master accepts.

### Build integration

`applications/zynqmp_beckhoff_demo/CMakeLists.txt` runs this generator with an
`add_custom_command`, so the SII is regenerated automatically whenever
`slave.xml` changes:

- **Mode A** (`ZBD_SII_EMULATION=ON`, default): the generated `sii_eeprom.c` is
  linked into the firmware and served through the SOES EEPROM emulator
  (`soes/hal/zynqmp-beckhoff/esc_hw_eep.c`) — no physical EEPROM needed.
- **Mode B** (`ZBD_SII_EMULATION=OFF`): only `sii_eeprom.bin` is produced, to be
  flashed once into a physical EEPROM with an external programmer.
