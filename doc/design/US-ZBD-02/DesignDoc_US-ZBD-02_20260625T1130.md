# Design Document — Preconfigured SII EEPROM image generator (`zynqmp_beckhoff_demo`)

| Field | Value |
|-------|-------|
| **Document ID** | `DesignDoc_US-ZBD-02_20260625T1130` |
| **User Story ID** | US-ZBD-02 |
| **Feature ID** | F-ZBD — SOES sample applications for Xilinx Zynq UltraScale+ MPSoC targets |
| **Author (agent)** | WA01-Design |
| **Created** | 2026-06-25T11:30 |
| **Revision** | 1 (initial) |
| **Status** | Auto-approved via YOLO mode (`disable-human-review: true`) — handed to WA02-implement |
| **Upstream input** | Verbatim user request (no WA00-Planner artifacts — see §1.2) |
| **Builds on** | `DesignDoc_US-ZBD-01_20260625T0829` (the `zynqmp_beckhoff_demo` application) |
| **Downstream** | WA02-implement |

---

## 1. Purpose & Scope

### 1.1 Purpose
Specify a **script that generates a preconfigured slave EEPROM image (SII — Slave Information
Interface)** from the application's ESI XML ([applications/zynqmp_beckhoff_demo/slave.xml](../../../applications/zynqmp_beckhoff_demo/slave.xml)),
together with the **build (CMake) integration** that wires that image into the
`zynqmp_beckhoff_demo` firmware so the device runs from a **preconfigured EEPROM instead of
depending on the platform's physical EEPROM contents**.

This directly answers the two parts of the request:

> *"Create a design for a script which creates `slave_eeprom` so I do not need to use the
> platform EEPROM but I have one preconfigured. Do I also need something on CMAKE for the
> `applications/zynqmp_beckhoff_demo`?"*

- **The script** → §7.1 (generator `tools/gen_sii.py`, ESI → `sii_eeprom.bin` + `sii_eeprom.c`).
- **CMake — yes, you need changes** → §7.2 (regenerate + link the SII at build time). The
  *short answer* and rationale are in §4.2.

### 1.2 Pipeline note (no-silent-failure escalation)
This story entered the pipeline **directly at the Design stage**; no WA00-Planner artifacts were
supplied. Per the *no-silent-failures* rule, the verbatim user request is recorded in
[.memory/US-ZBD-02/handover.md](../../../.memory/US-ZBD-02/handover.md) and treated as the
authoritative requirements input. If Planner artifacts are produced later, this document must be
reconciled with them before implementation.

### 1.3 In scope
- A reusable **SII generator script** `tools/gen_sii.py` (ESI XML → SII binary + a portable C array).
- **CMake wiring** in [applications/zynqmp_beckhoff_demo/CMakeLists.txt](../../../applications/zynqmp_beckhoff_demo/CMakeLists.txt)
  to regenerate the SII from `slave.xml` on every build and link it into the target.
- The **consumption path** that makes the preconfigured EEPROM actually replace the platform
  EEPROM: a HAL EEPROM-emulation back-end (`soes/hal/zynqmp-beckhoff/esc_hw_eep.c`) serving the
  embedded image through SOES' `EEP_read`/`EEP_process`, plus the one-line `main.c` wiring.
- A **mode decision** (§4.1): *(A)* firmware EEPROM emulation (no physical EEPROM) vs
  *(B)* generate a `.bin` to flash a physical EEPROM once.

### 1.4 Out of scope (flagged dependencies, not implemented here)
- The concrete ET1100-over-SPI HAL body (`ESC_read`/`ESC_write`) — still dependency **D1** from
  US-ZBD-01. The EEPROM back-end specified here is RAM/flash-backed and HAL-PDI-independent.
- The physical EEPROM flashing procedure for Mode B (vendor tool / `i2c` programmer) — operational, dependency **D4**.
- Whether the target ESC/PDI supports **host-side EEPROM emulation** for Mode A — hardware
  capability assumption **A5** (see §3.1); must be confirmed against the chosen Beckhoff ESC.
- No changes to the SOES stack core (`soes/*.c`) — `esc_eep.c` already implements the emulator
  state machine; this story only supplies the data + the HAL back-end.

---

## 2. Requirements Traceability

| ID | Requirement (from user request) | Design element(s) | Verification |
|----|----------------------------------|-------------------|--------------|
| **RQ1** | A script that creates the slave EEPROM (SII) image from the preconfigured ESI | `tools/gen_sii.py` (§7.1); SII layout (§8.2) | Run script on `slave.xml` → valid `sii_eeprom.bin` |
| **RQ2** | "Preconfigured" image so the **platform EEPROM is not needed** | HAL EEPROM back-end (§7.3) + `main.c` wiring (§7.4); Mode A (§4.1) | Slave reaches PREOP using only the generated SII; no external EEPROM read |
| **RQ3** | CMake integration for `applications/zynqmp_beckhoff_demo` | `add_custom_command` + linked `sii_eeprom.c` (§7.2) | Editing `slave.xml` and rebuilding regenerates + relinks the SII |
| **RQ4** | Generated SII must be **valid & self-consistent** | CRC8 config-area checksum + category framing (§7.1.3, §8.2); ESI↔OD golden rule | EtherCAT master accepts the SII; SM/mbx match `ecat_options.h` |
| **RQ5** | Reproducible on the dev host (Windows) and CI, no exotic toolchain | Python 3 stdlib only; portable C-array link path (§7.2, §4.2) | `python tools/gen_sii.py …` runs on Windows/Linux; no `objcopy` required |

---

## 3. Assumptions, Dependencies & Constraints

### 3.1 Assumptions
| ID | Assumption |
|----|-----------|
| A5 | **Mode A only:** the chosen Beckhoff ESC/PDI supports **host-side EEPROM emulation** (the µC serves the SII to the ESC via the EEPROM registers, as `esc_eep.c` drives). If the ESC always loads its SII from a dedicated I²C EEPROM at power-up, use **Mode B** (flash the generated `.bin` once). |
| A6 | The ESI [slave.xml](../../../applications/zynqmp_beckhoff_demo/slave.xml) is the **single source of truth** for the SII (Vendor/Product/Revision/Serial, SM map, BootStrap, mailbox protocols, strings, categories). It already mirrors the C object dictionary (the "golden rule" from the US-ZBD-01 knowledge guide). |
| A7 | **Python 3.8+** is available on the dev host and CI (stdlib `xml.etree`, no third-party packages). |
| A8 | The SII content is small (≤ 2 KiB typical for this demo); a 2 Kibit/4 Kibit/8 Kibit EEPROM image size is sufficient. The `Size` word (0x3E) is taken from the ESI `<Eeprom><ByteSize>` (or defaulted, §7.1.4). |

### 3.2 Dependencies
| ID | Dependency | Owner |
|----|-----------|-------|
| D1 | Concrete ET1100-over-SPI HAL body (`ESC_read`/`ESC_write`) — carried from US-ZBD-01. | WA02-implement / platform team |
| D4 | Mode-B physical-EEPROM flashing step (vendor EEPROM writer / TwinCAT / `i2c` tool). | platform team / operator |
| D5 | Confirmation of `<Eeprom><ConfigData>`/`<ByteSize>` and PDI-control word for the target ESC (flagged in `slave.xml`, Q1 of US-ZBD-01). | platform team |

### 3.3 Constraints
- **C1** No modification to the SOES stack core. `esc_eep.c` already implements `EEP_process`
  (the EEPROM-emulation state machine) and calls the HAL `EEP_read`/`EEP_write`
  ([soes/esc_eep.c](../../../soes/esc_eep.c)). Only application/HAL files + a new `tools/` script.
- **C2** The generated SII **must** be byte-for-byte consistent with `ecat_options.h`
  (SM offsets/sizes, 1486-byte mailbox, BootStrap) — both derive from the same ESI (A6).
- **C3** The build must stay reproducible across the Windows dev host and Linux CI. The primary
  link path therefore uses a **generated C source** (no toolchain-specific `objcopy`); the
  `objcopy` blob path is offered only as an alternative (§7.2.2).
- **C4** The config-area checksum (word 0x07) is a **CRC8** (poly 0x07, init 0xFF, over bytes 0..13).
  An invalid CRC makes the ESC reject the SII — the generator must always recompute it.

---

## 4. Solution Overview

### 4.1 Mode decision — how a "preconfigured EEPROM" replaces the "platform EEPROM"

There are two ways to stop depending on whatever is currently in the platform EEPROM. The
generator script (§7.1) is **common to both**; they differ only in how the image is delivered.

| | **Mode A — Firmware EEPROM emulation (recommended)** | **Mode B — Flash a physical EEPROM once** |
|---|---|---|
| Idea | The µC **emulates** the EEPROM toward the ESC, serving the generated SII baked into the firmware. No physical SII EEPROM is read. | The generated `sii_eeprom.bin` is written **once** into the ESC's attached EEPROM with an external programmer; firmware unchanged. |
| Needs | Generator + CMake embed + HAL back-end (§7.3) + `main.c` wiring (§7.4). Requires ESC EEPROM-emulation support (A5). | Generator only (+ CMake to produce the `.bin`). A one-time flashing step (D4). |
| "No platform EEPROM" | **Fully** — image lives in firmware; matches the request literally. | Physical EEPROM still present, but now holds **your** preconfigured image. |
| Reference in repo | `rt-kernel-xmc4` / `xmc4` / `tiesc` HALs (`EEP_init`/`EEP_read` + `ESC_eep_handler`). | `applications/rtl_xmc4_dynpdo/sii_eeprom.bin` + `objcopy` link. |

> **This design implements Mode A as the primary path** (it is what "I do not need to use the
> platform EEPROM but I have one preconfigured" asks for), and keeps Mode B reachable because it
> reuses the exact same generated artifacts. The mode is selected by a single CMake option
> `ZBD_SII_EMULATION` (§7.2.3).

```mermaid
flowchart LR
    subgraph build["Build time (host / CI)"]
      ESI["slave.xml (ESI)<br/>single source of truth"]
      GEN["tools/gen_sii.py<br/>ESI → SII bytes + CRC8"]
      BIN["sii_eeprom.bin"]
      CARR["sii_eeprom.c / .h<br/>const uint8_t sii_eeprom[]"]
      ESI --> GEN --> BIN
      GEN --> CARR
    end

    subgraph A["Mode A — emulation (recommended)"]
      FW["firmware (links sii_eeprom.c)"]
      HALEEP["esc_hw_eep.c<br/>EEP_read/EEP_init"]
      EEP["esc_eep.c (core)<br/>EEP_process"]
      ESC["Beckhoff ESC"]
      CARR --> FW --> HALEEP --> EEP --> ESC
    end

    subgraph B["Mode B — flash once"]
      PROG["EEPROM writer / TwinCAT / i2c"]
      PEE["physical SII EEPROM"]
      BIN --> PROG --> PEE --> ESC
    end
```

### 4.2 Short answer: do you need CMake changes? — **Yes**
Three things must happen in [applications/zynqmp_beckhoff_demo/CMakeLists.txt](../../../applications/zynqmp_beckhoff_demo/CMakeLists.txt):

1. **Find Python 3** (`find_package(Python3 …)`), so the generator can run in the build.
2. **Add a custom command** that runs `gen_sii.py` on `slave.xml` and emits
   `${CMAKE_CURRENT_BINARY_DIR}/sii_eeprom.c` (+ `sii_eeprom.bin`) — so the SII is **regenerated
   automatically whenever `slave.xml` changes**.
3. **Compile & link the generated `sii_eeprom.c`** into the `zynqmp_beckhoff_demo` executable
   (Mode A). For Mode B you only need steps 1–2 (the `.bin` is the deliverable).

Full spec in §7.2. The current CMakeLists only lists `main.c` + `slave_objectlist.c`, so it
**does** require the additions above.

---

## 5. Structural Design

### 5.1 Component / file view
```mermaid
flowchart TB
    subgraph tools["tools/ (NEW)"]
      GEN["gen_sii.py<br/>ESI parser + SII serializer + CRC8"]
    end

    subgraph app["applications/zynqmp_beckhoff_demo/"]
      XML["slave.xml (ESI) — input, unchanged"]
      CM["CMakeLists.txt — MODIFIED<br/>find Python3 + custom cmd + link"]
    end

    subgraph gen["build dir (generated, not committed)"]
      BIN["sii_eeprom.bin"]
      CSRC["sii_eeprom.c / sii_eeprom.h"]
    end

    subgraph hal["soes/hal/zynqmp-beckhoff/"]
      EEPC["esc_hw_eep.c — NEW<br/>EEP_init/EEP_read/EEP_write/ESC_eep_handler"]
      HWH["esc_hw.h — MODIFIED (declare ESC_eep_handler)"]
    end

    subgraph appmain["applications/zynqmp_beckhoff_demo/"]
      MAIN["main.c — MODIFIED<br/>esc_hw_eep_handler = ESC_eep_handler"]
    end

    subgraph core["soes/ (unchanged, C1)"]
      EEP["esc_eep.c — EEP_process"]
      SLV["ecat_slv.c — calls esc_hw_eep_handler"]
    end

    XML --> GEN
    CM -. invokes .-> GEN
    GEN --> BIN
    GEN --> CSRC
    CSRC --> EEPC
    EEPC --> EEP
    MAIN --> SLV
    SLV --> EEPC
    HWH --> EEPC
```

### 5.2 File set
| File | New/Mod | Role |
|------|---------|------|
| `tools/gen_sii.py` | **New** | ESI → SII generator (CLI; emits `.bin` and `.c`/`.h`) |
| `tools/README.md` | **New** | Usage, CLI, SII layout notes (optional but recommended) |
| `applications/zynqmp_beckhoff_demo/CMakeLists.txt` | **Mod** | Find Python3, custom command, link generated SII |
| `soes/hal/zynqmp-beckhoff/esc_hw_eep.c` | **New** | EEPROM-emulation back-end over the embedded SII (Mode A) |
| `soes/hal/zynqmp-beckhoff/esc_hw.h` | **Mod** | Declare `ESC_eep_handler` (and `EEP_init`) |
| `applications/zynqmp_beckhoff_demo/main.c` | **Mod** | Set `config.esc_hw_eep_handler = ESC_eep_handler` |
| `cmake/Linux.cmake` | **Mod (opt)** | Add `esc_hw_eep.c` to `HAL_SOURCES` for the ZynqMP variant (§7.2.4) |
| `sii_eeprom.bin` / `sii_eeprom.c` | Generated | Build artifacts (in build dir; **not** committed) |

### 5.3 SII binary structure (the data model the script emits)
```mermaid
classDiagram
    class SII_Image {
      +ConfigArea  words_0x00_0x07   "PDI ctrl/cfg, alias, CRC8"
      +Identity    words_0x08_0x0F   "Vendor/Product/Rev/Serial"
      +MailboxCfg  words_0x10_0x18   "Boot+std mbx offset/size, protocols"
      +Reserved    words_0x19_0x3D
      +SizeWord    word_0x3E         "EEPROM size code"
      +VersionWord word_0x3F         "= 1"
      +Categories  from_word_0x40    "TLV list"
    }
    class Category {
      +uint16 type   "10=STRINGS 30=General 40=FMMU 41=SyncM 50/51=PDO"
      +uint16 size_words
      +bytes  data
    }
    class EndCategory {
      +uint16 type = 0xFFFF
    }
    SII_Image "1" --> "0..*" Category : categories
    SII_Image "1" --> "1" EndCategory : terminator
```

---

## 6. Behavioral Design

### 6.1 Build-time generation (RQ1, RQ3)
```mermaid
sequenceDiagram
    participant CM as CMake (configure/build)
    participant PY as tools/gen_sii.py
    participant ESI as slave.xml
    participant OUT as build dir

    CM->>PY: python gen_sii.py slave.xml --c sii_eeprom.c --bin sii_eeprom.bin
    PY->>ESI: parse Vendor/Product/Rev/Serial, Sm[], Bootstrap, Mailbox, Strings, General, FMMU, SyncM, PDOs
    PY->>PY: build config area (words 0..6)
    PY->>PY: crc8(bytes 0..13) -> word 0x07 low byte (C4)
    PY->>PY: identity + mailbox cfg (words 0x08..0x18)
    PY->>PY: size(0x3E)+version(0x3F)
    PY->>PY: append category TLVs + End(0xFFFF); pad to EEPROM size
    PY->>OUT: write sii_eeprom.bin
    PY->>OUT: write sii_eeprom.c (const uint8_t sii_eeprom[]; size)
    PY-->>CM: exit 0 (non-zero on validation failure)
    CM->>CM: compile+link sii_eeprom.c into zynqmp_beckhoff_demo
```

### 6.2 Run-time EEPROM emulation (Mode A, RQ2)
```mermaid
sequenceDiagram
    participant M as EtherCAT Master
    participant ESC as Beckhoff ESC
    participant CORE as esc_eep.c (EEP_process)
    participant HAL as esc_hw_eep.c
    participant IMG as sii_eeprom[] (in flash/RAM)

    Note over HAL,IMG: boot: EEP_init() copies sii_eeprom[] into the RAM working buffer
    M->>ESC: request SII word(s)
    ESC->>CORE: EEPROM event (ALevent EEP) via esc_hw_eep_handler
    CORE->>CORE: read EECONTSTAT; cmd = READ/RELOAD
    CORE->>HAL: EEP_read(addr_bytes, buf, 8)
    HAL->>IMG: memcpy from working buffer
    HAL-->>CORE: 0 (ok)
    CORE->>ESC: ESC_write(EEDATA, buf, 8); ack command
    ESC-->>M: SII word(s) — from the preconfigured image, not the platform EEPROM
```

### 6.3 CRC8 computation (C4)
```mermaid
flowchart TD
    A["bytes[0..13] = config area words 0..6"] --> B["crc = 0xFF"]
    B --> C{"for each byte b"}
    C --> D["crc ^= b"]
    D --> E["8x: crc = (crc&0x80) ? (crc<<1)^0x07 : crc<<1  (mask 0xFF)"]
    E --> C
    C -->|done| F["word[0x07] = crc (low byte), high byte = 0"]
```

---

## 7. Detailed Code-Change Specification

> The blocks below are **specifications** for WA02-implement. WA01-Design does not implement code.

### 7.1 `tools/gen_sii.py` — the generator (RQ1, RQ4, RQ5)

#### 7.1.1 CLI contract
```
usage: gen_sii.py ESI_XML [--c OUT_C] [--h OUT_H] [--bin OUT_BIN]
                  [--var NAME] [--size BYTES] [--pad BYTE] [--strict]

positional:
  ESI_XML        Path to the ESI file (e.g. slave.xml). The first <Device> is used
                 unless --device-index/--product is given.

options:
  --c   OUT_C    Emit a C source with a const byte array (default: sii_eeprom.c)
  --h   OUT_H    Emit a matching header with extern decls (default: sii_eeprom.h)
  --bin OUT_BIN  Emit the raw SII binary (default: sii_eeprom.bin)
  --var NAME     C symbol name (default: sii_eeprom)
  --size BYTES   EEPROM image size; pad/truncate to this. Default: from
                 <Eeprom><ByteSize> or next power-of-two >= content, min 128.
  --pad  BYTE    Pad value (default 0xFF, i.e. erased EEPROM).
  --strict       Fail (exit 2) on any ESI/SII inconsistency instead of warning.
```
Exit codes: `0` ok · `1` I/O or XML parse error · `2` validation failure (RQ4).

#### 7.1.2 ESI → SII field mapping (single source of truth, A6)
| SII word(s) | Field | ESI source |
|-------------|-------|-----------|
| 0x00 | PDI Control | `<Eeprom><ConfigData>` byte 0..1 (else default per A5/D5) |
| 0x01 | PDI Configuration | `<Eeprom><ConfigData>` byte 2..3 (else default) |
| 0x02 | SyncImpulseLen | `<Eeprom><ConfigData>` (else 0) |
| 0x03 | Extended PDI Config | `<Eeprom><ConfigData>` (else 0) |
| 0x04 | Configured Station Alias | `0` (set at runtime) |
| 0x05–0x06 | Reserved | `0` |
| 0x07 | **Checksum** | **computed CRC8** (§6.3, C4) |
| 0x08–0x09 | Vendor ID | `<Vendor><Id>` |
| 0x0A–0x0B | Product Code | `<Device><Type ProductCode>` |
| 0x0C–0x0D | Revision Number | `<Device><Type RevisionNo>` |
| 0x0E–0x0F | Serial Number | `<Device><Info><SerialNo>` (else 0) |
| 0x10–0x11 | Bootstrap Rx Mbx offset/size | `<Device><Bootstrap>` words 0–1 |
| 0x12–0x13 | Bootstrap Tx Mbx offset/size | `<Device><Bootstrap>` words 2–3 |
| 0x14–0x15 | Std Rx Mbx offset/size (SM0) | `<Sm>MBoxOut` `StartAddress`/`DefaultSize` |
| 0x16–0x17 | Std Tx Mbx offset/size (SM1) | `<Sm>MBoxIn` `StartAddress`/`DefaultSize` |
| 0x18 | Mailbox Protocol | bits from `<Mailbox>`: EoE=bit1, CoE=bit2, FoE=bit3 ⇒ `0x0E` here |
| 0x19–0x3D | Reserved | `0` |
| 0x3E | Size | from `--size`/`<ByteSize>` (encoded size code) |
| 0x3F | Version | `1` |
| 0x40… | Categories | STRINGS(10), General(30), FMMU(40), SyncM(41), TxPDO(50), RxPDO(51), End(0xFFFF) |

> For the demo's 1486-byte mailbox this yields words 0x14–0x17 = `1000 05CE 15CE 05CE`, matching
> the `<Bootstrap>0010CE05CE15CE05</Bootstrap>` and `ecat_options.h` SM map (C2).

#### 7.1.3 Representative core (CRC8 + framing) — implement verbatim
```python
#!/usr/bin/env python3
"""Generate an EtherCAT SII (slave EEPROM) image from an ESI XML file."""
import argparse, struct, sys, xml.etree.ElementTree as ET

def crc8(data: bytes) -> int:                 # ESC SII config-area CRC (C4)
    crc = 0xFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if (crc & 0x80) else (crc << 1) & 0xFF
    return crc

def w16(v):  return struct.pack('<H', v & 0xFFFF)
def w32(v):  return struct.pack('<I', v & 0xFFFFFFFF)

def category(ctype: int, payload: bytes) -> bytes:
    if len(payload) & 1:                       # categories are word-aligned
        payload += b'\x00'
    return w16(ctype) + w16(len(payload) // 2) + payload

def build_sii(esi) -> bytes:
    img  = bytearray()
    cfg  = bytearray(14)                        # words 0x00..0x06 (defaults / from <ConfigData>)
    # ... fill cfg[0..13] from <Eeprom><ConfigData> when present (D5) ...
    img += cfg
    img += w16(crc8(bytes(cfg)))                # word 0x07 = CRC8 (high byte 0)
    img += w32(esi.vendor_id) + w32(esi.product_code)
    img += w32(esi.revision)  + w32(esi.serial)
    img += w16(esi.boot_rx_off) + w16(esi.boot_rx_len)     # 0x10..0x11
    img += w16(esi.boot_tx_off) + w16(esi.boot_tx_len)     # 0x12..0x13
    img += w16(esi.std_rx_off)  + w16(esi.std_rx_len)      # 0x14..0x15
    img += w16(esi.std_tx_off)  + w16(esi.std_tx_len)      # 0x16..0x17
    img += w16(esi.mbx_proto)                              # 0x18
    img += b'\x00' * (0x3E * 2 - len(img))                 # reserve up to word 0x3E
    img += w16(esi.size_code) + w16(0x0001)                # 0x3E size, 0x3F version
    img += category(10, esi.strings_payload())             # STRINGS
    img += category(30, esi.general_payload())             # General
    img += category(40, esi.fmmu_payload())                # FMMU
    img += category(41, esi.syncm_payload())               # SyncM
    for c in esi.pdo_categories():                         # TxPDO(50)/RxPDO(51)
        img += c
    img += w16(0xFFFF)                                     # End category
    return bytes(img)
```
> The ESI-parsing helpers (`strings_payload`, `general_payload`, `fmmu_payload`,
> `syncm_payload`, `pdo_categories`) follow the **ETG.1000.6** category encodings (the same
> layout `siitool` emits). They are deterministic table-fills; WA02-implement encodes each per
> the standard and validates against an existing known-good SII (e.g.
> [applications/rtl_xmc4_dynpdo/sii_eeprom.bin](../../../applications/rtl_xmc4_dynpdo/sii_eeprom.bin) +
> its [slave.esx](../../../applications/rtl_xmc4_dynpdo/slave.esx)).

#### 7.1.4 C output shape (portable link path, C3)
```c
/* sii_eeprom.c — GENERATED from slave.xml by tools/gen_sii.py. DO NOT EDIT. */
#include <stdint.h>
#include <stddef.h>
const uint8_t  sii_eeprom[] = { 0x80,0x0C, /* … */ 0xFF,0xFF };
const size_t   sii_eeprom_size = sizeof(sii_eeprom);
```
```c
/* sii_eeprom.h */
#include <stdint.h>
#include <stddef.h>
extern const uint8_t sii_eeprom[];
extern const size_t  sii_eeprom_size;
```

#### 7.1.5 Validation (RQ4, `--strict`)
- Recompute and verify CRC8 (word 0x07).
- Assert std mailbox words (0x14–0x17) equal the `<Sm>` offsets/sizes **and** that
  `len(MBoxOut)=len(MBoxIn)=1486`.
- Assert every category is word-aligned and the image ends with `0xFFFF`.
- Warn (or fail under `--strict`) if `<Objects>` referenced by PDO categories are missing from
  the dictionary (cross-check against the ESI `<Objects>` block).

### 7.2 CMake integration — `applications/zynqmp_beckhoff_demo/CMakeLists.txt` (RQ3)

#### 7.2.1 Primary (portable C-array) — **recommended**
```cmake
# Locate the SII generator and Python.
find_package (Python3 REQUIRED COMPONENTS Interpreter)
set (SII_GEN  ${SOES_SOURCE_DIR}/tools/gen_sii.py)
set (SII_XML  ${CMAKE_CURRENT_SOURCE_DIR}/slave.xml)
set (SII_C    ${CMAKE_CURRENT_BINARY_DIR}/sii_eeprom.c)
set (SII_BIN  ${CMAKE_CURRENT_BINARY_DIR}/sii_eeprom.bin)

# Regenerate the SII whenever slave.xml (or the generator) changes.
add_custom_command (
  OUTPUT  ${SII_C} ${SII_BIN}
  COMMAND ${Python3_EXECUTABLE} ${SII_GEN} ${SII_XML}
          --c ${SII_C} --bin ${SII_BIN} --var sii_eeprom --strict
  DEPENDS ${SII_XML} ${SII_GEN}
  COMMENT "Generating preconfigured SII EEPROM from slave.xml"
  VERBATIM)

add_executable (zynqmp_beckhoff_demo
  main.c
  slave_objectlist.c
  ${SII_C}                       # link the preconfigured EEPROM image (Mode A)
  )
target_include_directories (zynqmp_beckhoff_demo PRIVATE ${CMAKE_CURRENT_BINARY_DIR})
target_link_libraries (zynqmp_beckhoff_demo LINK_PUBLIC soes)
```
**Why C-array, not `objcopy`:** the demo also host-builds via [cmake/Linux.cmake](../../../cmake/Linux.cmake)
(`gcc`) and may cross-build for aarch64; a generated C source compiles identically everywhere,
whereas `objcopy` needs a target-specific triple (C3).

#### 7.2.2 Alternative (`objcopy` blob, matches `rtl_xmc4_dynpdo`)
```cmake
# aarch64 target example — triple differs from the xmc4 (arm) reference.
add_custom_command (
  OUTPUT  ${CMAKE_CURRENT_BINARY_DIR}/sii_eeprom.o
  DEPENDS ${SII_BIN}
  COMMAND ${CMAKE_OBJCOPY} -I binary -O elf64-littleaarch64 -B aarch64
          sii_eeprom.bin ${CMAKE_CURRENT_BINARY_DIR}/sii_eeprom.o
  WORKING_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR})
# link sii_eeprom.o; HAL then references _binary_sii_eeprom_bin_start/_end
```
Use only if you specifically want the raw-blob symbols (`_binary_sii_eeprom_bin_start`) as the
`rt-kernel-xmc4` HAL does. Otherwise prefer §7.2.1.

#### 7.2.3 Mode switch
```cmake
option (ZBD_SII_EMULATION "Embed + emulate the preconfigured SII (Mode A)" ON)
# Mode A (ON): link sii_eeprom.c + esc_hw_eep.c (HAL back-end), wire esc_hw_eep_handler.
# Mode B (OFF): still build sii_eeprom.bin as a deliverable to flash a physical EEPROM (D4),
#               but do not link the image or the emulation back-end.
```

#### 7.2.4 HAL source wiring (`cmake/Linux.cmake`, optional)
For Mode A, add the EEPROM back-end to the ZynqMP variant's `HAL_SOURCES`:
```cmake
elseif(ZYNQMP_BECKHOFF_VARIANT)
  set (SOES_DEMO applications/zynqmp_beckhoff_demo)
  set(HAL_SOURCES
        ${SOES_SOURCE_DIR}/soes/hal/zynqmp-beckhoff/esc_hw.c
        ${SOES_SOURCE_DIR}/soes/hal/zynqmp-beckhoff/esc_hw_eep.c   # NEW (Mode A)
        ${SOES_SOURCE_DIR}/soes/hal/zynqmp-beckhoff/esc_hw.h)
  include_directories(${SOES_SOURCE_DIR}/soes/hal/zynqmp-beckhoff)
```

### 7.3 HAL EEPROM back-end — `soes/hal/zynqmp-beckhoff/esc_hw_eep.c` (NEW, Mode A, RQ2)
Serves the embedded SII through SOES' `EEP_read`. Minimal RAM-backed emulation (the demo does not
need persistent EEPROM writes; writes update the RAM copy only — see Risk RK4).
```c
#include <string.h>
#include "cc.h"
#include "esc.h"
#include "esc_eep.h"
#include "sii_eeprom.h"          /* const uint8_t sii_eeprom[]; const size_t sii_eeprom_size; */

#define EEP_EMU_BYTES   2048u     /* working image size; >= content, A8 */
static uint8_t eep_buf[EEP_EMU_BYTES];

void EEP_init (void)
{
   size_t n = (sii_eeprom_size < sizeof(eep_buf)) ? sii_eeprom_size : sizeof(eep_buf);
   memset(eep_buf, 0xFF, sizeof(eep_buf));     /* erased-EEPROM default */
   memcpy(eep_buf, sii_eeprom, n);             /* load the preconfigured image */
}

int8_t EEP_read (uint32_t addr, uint8_t * data, uint16_t count)
{
   if ((addr + count) > sizeof(eep_buf)) return 1;
   memcpy(data, eep_buf + addr, count);
   return 0;
}

int8_t EEP_write (uint32_t addr, uint8_t * data, uint16_t count)
{
   if ((addr + count) > sizeof(eep_buf)) return 1;
   memcpy(eep_buf + addr, data, count);        /* RAM-only (non-persistent), RK4 */
   return 0;
}

/* Wired into esc_cfg_t.esc_hw_eep_handler; called from ecat_slv_poll/worker. */
void ESC_eep_handler (void)
{
   EEP_process();                               /* core SII emulator state machine */
}
```
**Rationale:** mirrors the proven `rt-kernel-xmc4`/`xmc4` pattern
([soes/hal/xmc4/esc_hw.c](../../../soes/hal/xmc4/esc_hw.c) `ESC_eep_handler` →
`EEP_process()`), minus the flash persistence. `EEP_init()` must be called once at startup
(from `ESC_reset`/`ESC_init` in the HAL, or from `main`).

### 7.4 `main.c` wiring (one line) — `applications/zynqmp_beckhoff_demo/main.c`
```c
   /* was: .esc_hw_eep_handler = NULL,  */
   .esc_hw_eep_handler      = ESC_eep_handler,   /* serve preconfigured SII (Mode A) */
```
and ensure `EEP_init()` runs at startup (either inside the HAL `ESC_init`/`ESC_reset`, matching
`xmc4`, or explicitly before `ecat_slv_init`). Declare `ESC_eep_handler`/`EEP_init` in
`soes/hal/zynqmp-beckhoff/esc_hw.h`.

---

## 8. Interface Contract

### 8.1 Script CLI contract
See §7.1.1. Stable surface: positional `ESI_XML`; `--c/--h/--bin/--var/--size/--strict`; exit
codes `0/1/2`. CMake depends only on this surface (§7.2).

### 8.2 SII binary layout (normative, ETG.1000.6)
| Word (hex) | Bytes | Field | Notes |
|------------|-------|-------|-------|
| 0x00 | 0–1 | PDI Control | from ESI `<ConfigData>` / default |
| 0x01 | 2–3 | PDI Configuration | " |
| 0x02 | 4–5 | SyncImpulseLen | " |
| 0x03 | 6–7 | Extended PDI Config | " |
| 0x04 | 8–9 | Configured Station Alias | 0 |
| 0x05–0x06 | 10–13 | Reserved | 0 |
| 0x07 | 14–15 | **Checksum (CRC8 of bytes 0–13)** | high byte 0 (C4) |
| 0x08–0x0F | 16–31 | Vendor / Product / Revision / Serial | u32 LE each |
| 0x10–0x13 | 32–39 | Bootstrap Rx/Tx mbx offset+size | = ESI `<Bootstrap>` |
| 0x14–0x17 | 40–47 | Standard Rx/Tx mbx offset+size | = `<Sm>` MBoxOut/In (1486) |
| 0x18 | 48–49 | Mailbox Protocol bitmask | CoE|EoE|FoE ⇒ 0x0E |
| 0x19–0x3D | 50–125 | Reserved | 0 |
| 0x3E | 124–125→ word 0x3E | Size | EEPROM size code |
| 0x3F | → word 0x3F | Version | 1 |
| 0x40… | 128… | Categories (TLV) | STRINGS/General/FMMU/SyncM/PDO + End 0xFFFF |

### 8.3 Generated C symbols
| Symbol | Type | Meaning |
|--------|------|---------|
| `sii_eeprom` | `const uint8_t[]` | The SII image bytes |
| `sii_eeprom_size` | `const size_t` | Number of bytes in `sii_eeprom` |

### 8.4 HAL EEPROM back-end (consumed by `esc_eep.c`)
| Symbol | Signature | Contract |
|--------|-----------|----------|
| `EEP_init` | `void EEP_init(void)` | Load `sii_eeprom[]` into the working buffer once at startup |
| `EEP_read` | `int8_t EEP_read(uint32_t addr, uint8_t *data, uint16_t count)` | Copy `count` bytes from byte `addr`; return 0 ok / 1 range error |
| `EEP_write` | `int8_t EEP_write(uint32_t addr, uint8_t *data, uint16_t count)` | Update working buffer (RAM-only here); 0 ok / 1 error |
| `ESC_eep_handler` | `void ESC_eep_handler(void)` | Call `EEP_process()`; assigned to `esc_cfg_t.esc_hw_eep_handler` |

---

## 9. Non-Functional Requirements

| Area | Consideration |
|------|---------------|
| **Reproducibility** | Pure-stdlib Python 3; deterministic byte output (sorted, fixed padding). Same `slave.xml` ⇒ identical `sii_eeprom.bin` (good for CI diffing). |
| **Portability** | Generator runs on the Windows dev host and Linux CI. Primary link path is a generated C source — no `objcopy`/target triple dependency (C3). |
| **Memory** | `sii_eeprom[]` (~≤2 KiB) in `.rodata` + one `EEP_EMU_BYTES` RAM working buffer. Negligible. |
| **Security** | The generator only parses a local, trusted ESI; use `xml.etree` defusedxml-style hardening (disable external entities) to avoid XXE if ESI provenance is ever untrusted (OWASP A05). No network, no shell-out. Validate sizes before `memcpy` in the HAL (bounds checks in §7.3) — no OOB write from a malformed image. |
| **Maintainability** | One generator reused by any SOES app (not zynqmp-specific). `slave.xml` stays the single source of truth (A6); the "regenerate SII" manual step in the US-ZBD-01 knowledge guide becomes an automatic build step. |
| **Reliability** | `--strict` fails the build on ESI/SII inconsistency (RQ4), catching SM/mailbox drift before flashing. |

---

## 10. Test & Verification Guidance (for WA03-qa)

| # | Test | Expected |
|---|------|----------|
| T1 | `python tools/gen_sii.py applications/zynqmp_beckhoff_demo/slave.xml --bin /tmp/sii.bin` | Exit 0; file produced |
| T2 | Validate CRC8 (word 0x07) of the output | Recomputed CRC matches stored byte |
| T3 | Words 0x14–0x17 vs `ecat_options.h` | `1000 05CE 15CE 05CE` (1486 mbx) (C2) |
| T4 | Word 0x18 mailbox protocol | `0x000E` (EoE|CoE|FoE) |
| T5 | Image ends with `0xFFFF` End category; all categories word-aligned | PASS |
| T6 | Regenerate against the known-good `rtl_xmc4_dynpdo` ESI; compare to its committed `sii_eeprom.bin` | Byte-identical (or differences explained) |
| T7 | CMake build with `ZBD_SII_EMULATION=ON` | `sii_eeprom.c` generated + linked; `zynqmp_beckhoff_demo` links |
| T8 | Edit `slave.xml`, rebuild | SII auto-regenerates (RQ3) |
| T9 | Mode A on hardware/sim: master reads SII | SII served from `sii_eeprom[]`; slave reaches PREOP without platform EEPROM (RQ2) |
| T10 | `--strict` on a deliberately inconsistent ESI | Exit 2; build fails |

---

## 11. Risks & Mitigations
| ID | Risk | Likelihood | Impact | Mitigation |
|----|------|-----------|--------|------------|
| RK1 | ESC does not support host-side EEPROM emulation (A5) | Medium | High | Offer Mode B (flash physical EEPROM with the same `.bin`); confirm ESC capability early (D5/Q1) |
| RK2 | Category encoding deviates from ETG.1000.6 → master rejects SII | Medium | High | Validate against known-good `rtl_xmc4_dynpdo/sii_eeprom.bin` (T6); `--strict` checks |
| RK3 | `<Eeprom><ConfigData>`/PDI-control still a placeholder (Q1/D5) | High | Medium | Generator accepts a default + `--configdata` override; flag in output header comment |
| RK4 | Emulated EEPROM writes are RAM-only (Configured Station Alias not persisted) | Low | Low | Acceptable for a demo; note in HAL; Mode-B or flash-backed EEP (xmc4 pattern) if persistence needed |
| RK5 | `objcopy` triple wrong on aarch64 (if §7.2.2 chosen) | Medium | Medium | Prefer the portable C-array path (§7.2.1, C3) |
| RK6 | Python not on the build host | Low | Medium | `find_package(Python3 REQUIRED)` fails fast with a clear message; document prerequisite |

---

## 12. Open Questions
1. **Q1 (A5):** Does the target Beckhoff ESC/PDI support host-side EEPROM emulation (Mode A), or
   must the SII live in a physical I²C EEPROM (Mode B)? Determines whether §7.3/§7.4 are wired.
2. **Q2 (D5):** Confirm the SII `<ConfigData>` (PDI control/config words 0x00–0x03) for the target
   ESC. Until then the generator uses documented defaults + a `--configdata` override.
3. **Q3:** Required EEPROM size (2/4/8 Kibit)? Drives word 0x3E and image padding (A8).
4. **Q4:** Is the generator expected to be SOES-wide (placed at `tools/`) or app-local? This design
   recommends `tools/gen_sii.py` for reuse.
5. **Q5:** Should the build embed the SII (Mode A) by default, or only produce the `.bin`
   (Mode B)? This design defaults `ZBD_SII_EMULATION=ON` (Mode A) per the request.

---

## 13. Revision History
| Rev | Timestamp | Author | Change |
|-----|-----------|--------|--------|
| 1 | 2026-06-25T11:30 | WA01-Design | Initial design: SII EEPROM generator script + CMake integration + Mode-A consumption path for `zynqmp_beckhoff_demo` (RQ1–RQ5). |

---

## 14. Document Sign-Off

> **Gate status:** The Design → Implement gate is **auto-approved via YOLO mode**
> (`disable-human-review: true` in `agent-instructionset.instructions.md`); the pipeline may
> advance to WA02-implement without waiting for human sign-off. The sign field below is retained
> for the human authorization of record.

| Field | Entry |
|-------|-------|
| **Signature / Initials** | _____________________________ |
| **Date** | _____________________________ |
| **Name / Title** | _____________________________ |
| **Decision** | ☐ Approved ☐ Approved with changes ☐ Rejected |
| **Comments** | _____________________________________________________________ |

---
*End of `DesignDoc_US-ZBD-02_20260625T1130`.*
