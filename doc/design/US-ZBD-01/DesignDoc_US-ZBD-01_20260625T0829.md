# Design Document — `zynqmp_beckhoff_demo`

| Field | Value |
|-------|-------|
| **Document ID** | `DesignDoc_US-ZBD-01_20260625T0829` |
| **User Story ID** | US-ZBD-01 |
| **Feature ID** | F-ZBD — SOES sample applications for Xilinx Zynq UltraScale+ MPSoC targets |
| **Author (agent)** | WA01-Design |
| **Created** | 2026-06-25T08:29 |
| **Revision** | 1 (initial) |
| **Status** | Auto-approved via YOLO mode (`disable-human-review: true`) — handed to WA02-implement |
| **Upstream input** | Verbatim user request (no WA00-Planner artifacts — see §1.2) |
| **Downstream** | WA02-implement |

---

## 1. Purpose & Scope

### 1.1 Purpose
Specify a new SOES (Simple Open Source EtherCAT Slave) sample application, **`zynqmp_beckhoff_demo`**, that runs on a **Xilinx Zynq UltraScale+ MPSoC** host coupled to a **Beckhoff EtherCAT Slave Controller (ESC)**. The application demonstrates the three mailbox protocols **CoE, FoE and EoE**, exposes **two values as read/write SDO objects**, allows an EtherCAT master to **read out the SDO Information** (object dictionary list, object and entry descriptions), and uses a **1486-byte mailbox**.

### 1.2 Pipeline note (no-silent-failure escalation)
This story entered the pipeline **directly at the Design stage**; no WA00-Planner artifacts were supplied. Per the *no-silent-failures* rule, the verbatim user request is recorded in [.memory/US-ZBD-01/handover.md](../../../.memory/US-ZBD-01/handover.md) and treated as the authoritative requirements input. If Planner artifacts are produced later, this document must be reconciled with them before implementation.

### 1.3 In scope
- New application directory `applications/zynqmp_beckhoff_demo/` with all SOES application files.
- CoE object dictionary including the two RW SDO values and full SDO-Information metadata.
- ESI (EtherCAT Slave Information) XML declaring CoE (`SdoInfo`), FoE (+ BootStrap) and EoE.
- Mailbox/Sync-Manager memory map recomputed for `MBXSIZE = 1486`.
- Build wiring (CMake) for the new application and a new platform HAL stub.

### 1.4 Out of scope (flagged dependencies, not implemented here)
- The concrete register/SPI implementation of the ZynqMP↔Beckhoff-ESC HAL (`soes/hal/zynqmp-beckhoff/esc_hw.c`). The **interface** is specified (§7.7); the body is platform integration work and is flagged as dependency **D1**.
- The TCP/IP stack used by EoE. An **lwIP** bridge is assumed as the reference (Assumption A2); the EoE **callback contract** is specified (§8.3).
- Firmware flash programming back-end used by FoE bootstrap (dependency **D2**).
- No changes to the SOES stack core (`soes/*.c`) are required or permitted by this story.

---

## 2. Requirements Traceability

| ID | Requirement (from user request) | Design element(s) | Verification |
|----|----------------------------------|-------------------|--------------|
| **R1** | New SOES app named `zynqmp_beckhoff_demo` | §5.2 file set; `applications/zynqmp_beckhoff_demo/` | App builds & links against `soes` |
| **R2** | FoE enabled | `USE_FOE 1` (§7.1); `FOE_config()` wiring (§7.4); ESI `<FoE/>` + `<BootStrap>` (§7.5) | Master FoE write in BOOT |
| **R3** | EoE enabled | `USE_EOE 1` (§7.1); `EOE_config()` wiring (§7.4); ESI `<EoE/>` (§7.5) | Master EoE set-IP / ping |
| **R4** | CoE enabled | CoE is core in SOES (always compiled); mailbox SM0/SM1 active; ESI `<CoE …/>` (§7.5) | Master reaches PREOP, SDO up/download |
| **R5** | Two values available as SDO | Object `0x8000` sub-1/sub-2 (§7.3, §8.1); storage in `utypes.h` (§7.2) | SDO read & write of `0x8000:01`, `0x8000:02` |
| **R6** | Master can read out SDO info | `SdoInfo="true"` (§7.5); descriptive `name` fields drive `SDO_getodlist`/entry-desc in [esc_coe.c](../../../soes/esc_coe.c#L1152) | Master "Read OD list / object & entry description" succeeds |
| **R7** | Mailbox size 1486 | `MBXSIZE 1486` + recomputed SM map (§7.1, §8.2, §9); ESI `DefaultSize="1486"` (§7.5) | Read SM0/SM1 length registers = 0x5CE |

---

## 3. Assumptions, Dependencies & Constraints

### 3.1 Assumptions
| ID | Assumption |
|----|-----------|
| A1 | The Beckhoff ESC is an **ET1100** (or register-compatible ET1810/EtherCAT IP core) accessed over the ZynqMP **PS-SPI** PDI, mirroring the `rtl_slavedemo` pattern (`user_arg = "/spi0/et1100"`). |
| A2 | EoE is bridged to an **lwIP** TCP/IP stack (the standard stack in Xilinx ZynqMP BSPs). |
| A3 | The address-offset HAL contract (`ESC_read`/`ESC_write`) defined by SOES is honored by the new HAL. |
| A4 | The ESC EEPROM (SII) is programmed from the ESI in §7.5; mailbox-protocol bits and SM defaults come from that EEPROM. |

### 3.2 Dependencies
| ID | Dependency | Owner |
|----|-----------|-------|
| D1 | Concrete HAL `soes/hal/zynqmp-beckhoff/esc_hw.{c,h}` (ET1100-over-SPI). Interface specified §7.7. | WA02-implement / platform team |
| D2 | FoE firmware-write back-end (flash driver) behind `foe_write_firmware()`. | WA02-implement / platform team |
| D3 | lwIP availability + an `eoe` netif on ZynqMP for EoE traffic. | platform team |

### 3.3 Constraints
- **C1** No modification to the SOES stack core (`soes/esc*.c`, `ecat_slv.c`). Only application files + a new HAL folder + CMake wiring.
- **C2** CoE has **no compile-time switch** in SOES (`esc_coe.c` is always built — see [soes/CMakeLists.txt](../../../soes/CMakeLists.txt)). "Enable CoE" therefore means: enable the CoE mailbox protocol bit in the SII/ESI and provide the object dictionary — not a `#define`.
- **C3** The combined mailbox + process-data layout must fit the ESC process-data RAM (ET1100: 8 KiB, `0x1000–0x2FFF`). Budget verified in §9.
- **C4** All endianness-sensitive ESC access goes through the SOES `htoes/etohs` helpers already used by the stack — no new endian handling in the application.

---

## 4. Solution Overview

`zynqmp_beckhoff_demo` follows the established SOES application template (as in `linux_lan9252demo` / `rtl_slavedemo` / `rtl_lwip_eoe`): an `ecat_options.h` build-time configuration, an object dictionary (`slave_objectlist.c` + `utypes.h`), an application entry point (`main.c`) wiring the stack and the FoE/EoE callbacks, an ESI XML, and a `CMakeLists.txt`. The SOES stack itself already implements CoE/SDO-Information, FoE and EoE; the application only **configures and wires** them.

```mermaid
flowchart LR
    subgraph Master["EtherCAT Master (e.g. TwinCAT / SOEM)"]
      M1["CoE SDO up/download"]
      M2["CoE SDO-Information<br/>(read OD list / descriptions)"]
      M3["FoE file / firmware"]
      M4["EoE Ethernet frames"]
    end

    subgraph Slave["zynqmp_beckhoff_demo (ZynqMP)"]
      App["Application layer<br/>main.c · slave_objectlist.c · utypes.h"]
      Stack["SOES stack core<br/>ecat_slv · esc_coe · esc_foe · esc_eoe"]
      HAL["HAL: soes/hal/zynqmp-beckhoff<br/>(ESC_read / ESC_write)"]
      ESC["Beckhoff ESC (ET1100)<br/>DPRAM + Sync Managers"]
    end

    M1 & M2 & M3 & M4 -->|EtherCAT frames| ESC
    ESC <-->|SPI PDI| HAL
    HAL <--> Stack
    Stack <--> App
```

---

## 5. Structural Design

### 5.1 Component / module view
```mermaid
flowchart TB
    subgraph application["applications/zynqmp_beckhoff_demo/"]
      OPT["ecat_options.h<br/>USE_FOE=1, USE_EOE=1<br/>MBXSIZE=1486, SM map"]
      UT["utypes.h<br/>_Objects (Inputs, Outputs,<br/>Parameters.Value1/Value2)"]
      OL["slave_objectlist.c<br/>SDOobjects[] (CoE OD)"]
      MAIN["main.c<br/>ecat_slv_init + FOE_config + EOE_config<br/>cb_get_inputs / cb_set_outputs"]
      XML["slave.xml (ESI)<br/>Mailbox: CoE/FoE/EoE, SdoInfo, BootStrap"]
      CM["CMakeLists.txt"]
    end

    subgraph core["soes/ (unchanged)"]
      SLV["ecat_slv.c"]
      COE["esc_coe.c<br/>SDO + SDO-Information"]
      FOE["esc_foe.c"]
      EOE["esc_eoe.c"]
      ESC["esc.c"]
    end

    subgraph hal["soes/hal/zynqmp-beckhoff/ (NEW, dependency D1)"]
      HW["esc_hw.c / esc_hw.h<br/>ESC_read/ESC_write over SPI"]
    end

    MAIN --> SLV
    OL --> COE
    UT --> OL
    OPT --> SLV
    MAIN --> FOE
    MAIN --> EOE
    SLV --> ESC
    ESC --> HW
    XML -. programs .-> ESC
```

### 5.2 File set (R1)
| File | New? | Role |
|------|------|------|
| `applications/zynqmp_beckhoff_demo/ecat_options.h` | New | Build-time config: protocol enables, mailbox size, SM map |
| `applications/zynqmp_beckhoff_demo/utypes.h` | New | `_Objects` storage struct (incl. the two SDO values) |
| `applications/zynqmp_beckhoff_demo/slave_objectlist.c` | New | CoE object dictionary `SDOobjects[]` |
| `applications/zynqmp_beckhoff_demo/main.c` | New | Stack init + FoE/EoE wiring + I/O callbacks |
| `applications/zynqmp_beckhoff_demo/slave.xml` | New | ESI (SII source) |
| `applications/zynqmp_beckhoff_demo/CMakeLists.txt` | New | Build target |
| `soes/hal/zynqmp-beckhoff/esc_hw.c` / `.h` | New (D1) | Platform HAL — interface in §7.7 |
| `cmake/` wiring | Modify | Select HAL + demo for the new target (§7.8) |

### 5.3 Object-dictionary data model
```mermaid
classDiagram
    class _objectlist {
      +uint16 index
      +uint16 objtype
      +uint8 maxsub
      +const char* name
      +const _objd* objdesc
    }
    class _objd {
      +uint16 subindex
      +uint16 datatype
      +uint16 bitlength
      +uint16 flags  // ATYPE_RO / ATYPE_RW ...
      +const char* name  // drives SDO-Information
      +uint32 value      // default value
      +void* data        // pointer to live storage
    }
    class _Objects {
      +Inputs.Status : uint8
      +Outputs.Control : uint8
      +Parameters.Value1 : uint32  // SDO value #1 (0x8000:01)
      +Parameters.Value2 : uint32  // SDO value #2 (0x8000:02)
    }
    _objectlist "1" --> "1..*" _objd : objdesc[]
    _objd ..> _Objects : data -> live storage
```

---

## 6. Behavioral Design

### 6.1 Stack initialization & mailbox-protocol enable
```mermaid
sequenceDiagram
    participant APP as main()
    participant EOE as esc_eoe
    participant FOE as esc_foe
    participant SLV as ecat_slv_init()
    participant HAL as esc_hw (D1)
    participant ESC as Beckhoff ESC

    APP->>EOE: EOE_config(&eoe_config)
    APP->>FOE: FOE_config(&foe_config)
    APP->>SLV: ecat_slv_init(&config)
    SLV->>HAL: ESC_config()/ESC_init(user_arg="/spi0/et1100")
    HAL->>ESC: open SPI PDI, reset
    SLV->>ESC: wait DLstatus.PDI_operational
    SLV->>FOE: FOE_init()            %% guarded by USE_FOE
    SLV->>EOE: EOE_init()            %% guarded by USE_EOE
    SLV->>ESC: ALstatus = INIT, init OD defaults
    APP->>SLV: loop ecat_slv() / interrupt worker
```

### 6.2 SDO-Information read-out (R6) — the master enumerates the OD
```mermaid
sequenceDiagram
    participant M as EtherCAT Master
    participant ESC as ESC mailbox (SM0/SM1, 1486 B)
    participant COE as esc_coe.c (ESC_coeprocess)
    participant OD as SDOobjects[]

    M->>ESC: CoE SDO-Info: Get OD List request
    ESC->>COE: ESC_mbxprocess -> ESC_coeprocess (service=SDOINFORMATION)
    COE->>OD: iterate indices
    COE-->>ESC: GetODListResponse (indices; few frags due to 1486 B)
    ESC-->>M: OD list

    M->>ESC: Get Object Description (index)
    COE->>OD: lookup _objectlist.name, objtype, maxsub
    COE-->>M: ObjectDescriptionResponse (name, type, maxSub)

    M->>ESC: Get Entry Description (index, subindex)
    COE->>OD: lookup _objd.name, datatype, bitlength, flags
    COE-->>M: EntryDescriptionResponse (access, type, name)
```
> The dispatch and all three responses are already implemented in [esc_coe.c](../../../soes/esc_coe.c#L1435) (`ESC_coeprocess` → `SDO_getodlist` / object- & entry-description). The application supplies **only** the metadata (names/types/flags) in §7.3. A larger mailbox (1486 B) increases `ODLISTSIZE`, so the OD list returns in fewer fragments.

### 6.3 EtherCAT state machine (mailbox vs. process data)
```mermaid
stateDiagram-v2
    [*] --> INIT
    INIT --> PREOP: mailbox (SM0/SM1) active → CoE/FoE/EoE available
    PREOP --> SAFEOP: SM2/SM3 configured, inputs valid
    SAFEOP --> OP: outputs applied
    OP --> SAFEOP
    SAFEOP --> PREOP
    PREOP --> INIT
    INIT --> BOOT: FoE firmware update (boot mailbox 1486 B)
    BOOT --> INIT
    note right of PREOP
      CoE SDO + SDO-Information,
      EoE and FoE all run here
    end note
```

### 6.4 FoE bootstrap activity (R2)
```mermaid
flowchart TD
    A["Master: INIT → BOOT"] --> B["BOOT mailbox active (1486 B)"]
    B --> C["FoE Write 'firmware.bin' (write_only_in_boot=1)"]
    C --> D["esc_foe.c buffers to foe_buffer[]"]
    D --> E{"buffer full or last frag?"}
    E -- yes --> F["foe_write_firmware() → flash back-end (D2)"]
    E -- no --> C
    F --> G["Master: BOOT → INIT, device restarts"]
```

---

## 7. Detailed Code-Change Specification

> The blocks below are **specifications** for WA02-implement. Values such as Vendor/Product code, MAC, and the HAL/flash bodies are flagged where they require confirmation.

### 7.1 `ecat_options.h` (R2, R3, R7)
Protocol enables and the **recomputed** mailbox/SM map for `MBXSIZE = 1486` (`0x5CE`). The default template places SM2 at `0x1100`, which **would overlap** a 1486-byte mailbox; SM2/SM3 are therefore relocated above the operational mailboxes (see §8.2/§9).

```c
#ifndef __ECAT_OPTIONS_H__
#define __ECAT_OPTIONS_H__

#include "cc.h"

#define USE_FOE          1          /* R2 */
#define USE_EOE          1          /* R3 */

#define MBXSIZE          1486       /* R7  (0x5CE) */
#define MBXSIZEBOOT      1486       /* R7  boot mailbox same size for FoE FW */
#define MBXBUFFERS       3

/* --- Operational mailbox --- */
#define MBX0_sma         0x1000                 /* MBoxOut / SM0 */
#define MBX0_sml         MBXSIZE                 /* 1486 */
#define MBX0_sme         MBX0_sma+MBX0_sml-1     /* 0x15CD */
#define MBX0_smc         0x26
#define MBX1_sma         MBX0_sma+MBX0_sml       /* 0x15CE  MBoxIn / SM1 */
#define MBX1_sml         MBXSIZE                 /* 1486 */
#define MBX1_sme         MBX1_sma+MBX1_sml-1     /* 0x1B9B */
#define MBX1_smc         0x22

/* --- Bootstrap mailbox (reuses 0x1000, no process data in BOOT) --- */
#define MBX0_sma_b       0x1000
#define MBX0_sml_b       MBXSIZEBOOT
#define MBX0_sme_b       MBX0_sma_b+MBX0_sml_b-1
#define MBX0_smc_b       0x26
#define MBX1_sma_b       MBX0_sma_b+MBX0_sml_b   /* 0x15CE */
#define MBX1_sml_b       MBXSIZEBOOT
#define MBX1_sme_b       MBX1_sma_b+MBX1_sml_b-1
#define MBX1_smc_b       0x22

/* --- Process data SMs, relocated ABOVE the 1486 B mailboxes --- */
#define SM2_sma          0x1C00     /* > MBX1_sme (0x1B9B); RxPDO/outputs */
#define SM2_smc          0x24
#define SM2_act          1
#define SM3_sma          0x1D00     /* TxPDO/inputs */
#define SM3_smc          0x20
#define SM3_act          1

#define MAX_RXPDO_SIZE   128
#define MAX_TXPDO_SIZE   128
#define MAX_MAPPINGS_SM2 1
#define MAX_MAPPINGS_SM3 1

#endif /* __ECAT_OPTIONS_H__ */
```
**Rationale:** `USE_FOE`/`USE_EOE` switch the FoE/EoE code paths in `ecat_slv.c`. CoE needs no flag (C2). The SM relocation prevents DPRAM overlap created by the large mailbox (§9).

### 7.2 `utypes.h` (R5)
```c
#ifndef __UTYPES_H__
#define __UTYPES_H__

#include "cc.h"

/* Object dictionary storage */
typedef struct
{
   /* Inputs (TxPDO, 0x6000) */
   struct { uint8_t Status; } Inputs;

   /* Outputs (RxPDO, 0x7000) */
   struct { uint8_t Control; } Outputs;

   /* Parameters — the two SDO values (0x8000) */
   struct
   {
      uint32_t Value1;   /* 0x8000:01  RW SDO value #1 */
      uint32_t Value2;   /* 0x8000:02  RW SDO value #2 */
   } Parameters;

} _Objects;

extern _Objects Obj;

#endif /* __UTYPES_H__ */
```
**Rationale:** `Value1`/`Value2` are the live storage that the `0x8000` `_objd.data` pointers reference, making them readable **and** writable over SDO (R5).

### 7.3 `slave_objectlist.c` (R4, R5, R6)
Defines `SDOobjects[]`. Descriptive `name` strings are mandatory because they are what the SDO-Information service returns (R6). Mandatory CoE objects (`0x1000`, `0x1008`, `0x1009`, `0x100A`, `0x1018`, `0x1C00`) plus a minimal PDO image plus the **two SDO values** in `0x8000`.

```c
#include "esc_coe.h"
#include "utypes.h"
#include <stddef.h>

#ifndef HW_REV
#define HW_REV "1.0"
#endif
#ifndef SW_REV
#define SW_REV "1.0"
#endif

/* --- name strings (drive SDO-Information, R6) --- */
static const char acName1000[]    = "Device Type";
static const char acName1008[]    = "Device Name";
static const char acName1009[]    = "Hardware Version";
static const char acName100A[]    = "Software Version";
static const char acName1018[]    = "Identity Object";
static const char acName1018_00[] = "Max SubIndex";
static const char acName1018_01[] = "Vendor ID";
static const char acName1018_02[] = "Product Code";
static const char acName1018_03[] = "Revision Number";
static const char acName1018_04[] = "Serial Number";
static const char acName1600[]    = "Control RxPDO";
static const char acName1600_00[] = "Max SubIndex";
static const char acName1600_01[] = "Control";
static const char acName1A00[]    = "Status TxPDO";
static const char acName1A00_00[] = "Max SubIndex";
static const char acName1A00_01[] = "Status";
static const char acName1C00[]    = "Sync Manager Communication Type";
static const char acName1C00_00[] = "Max SubIndex";
static const char acName1C00_01[] = "Communications Type SM0";
static const char acName1C00_02[] = "Communications Type SM1";
static const char acName1C00_03[] = "Communications Type SM2";
static const char acName1C00_04[] = "Communications Type SM3";
static const char acName1C12[]    = "Sync Manager 2 PDO Assignment";
static const char acName1C12_00[] = "Max SubIndex";
static const char acName1C12_01[] = "PDO Mapping";
static const char acName1C13[]    = "Sync Manager 3 PDO Assignment";
static const char acName1C13_00[] = "Max SubIndex";
static const char acName1C13_01[] = "PDO Mapping";
static const char acName6000[]    = "Inputs";
static const char acName6000_00[] = "Max SubIndex";
static const char acName6000_01[] = "Status";
static const char acName7000[]    = "Outputs";
static const char acName7000_00[] = "Max SubIndex";
static const char acName7000_01[] = "Control";
static const char acName8000[]    = "Parameters";
static const char acName8000_00[] = "Max SubIndex";
static const char acName8000_01[] = "Value 1";   /* R5 SDO value #1 */
static const char acName8000_02[] = "Value 2";   /* R5 SDO value #2 */

const _objd SDO1000[] = {
  {0x0, DTYPE_UNSIGNED32, 32, ATYPE_RO, acName1000, 0x00001389, NULL},
};
const _objd SDO1008[] = {
  {0x0, DTYPE_VISIBLE_STRING, 0, ATYPE_RO, acName1008, 0, "zynqmp_beckhoff_demo"},
};
const _objd SDO1009[] = {
  {0x0, DTYPE_VISIBLE_STRING, 0, ATYPE_RO, acName1009, 0, HW_REV},
};
const _objd SDO100A[] = {
  {0x0, DTYPE_VISIBLE_STRING, 0, ATYPE_RO, acName100A, 0, SW_REV},
};
const _objd SDO1018[] = {
  {0x00, DTYPE_UNSIGNED8,  8,  ATYPE_RO, acName1018_00, 4, NULL},
  {0x01, DTYPE_UNSIGNED32, 32, ATYPE_RO, acName1018_01, 0x00001337, NULL}, /* Vendor (placeholder) */
  {0x02, DTYPE_UNSIGNED32, 32, ATYPE_RO, acName1018_02, 0x00009260, NULL}, /* Product (placeholder) */
  {0x03, DTYPE_UNSIGNED32, 32, ATYPE_RO, acName1018_03, 0x00000001, NULL}, /* Revision */
  {0x04, DTYPE_UNSIGNED32, 32, ATYPE_RO, acName1018_04, 0x00000000, NULL}, /* Serial */
};
const _objd SDO1600[] = {
  {0x00, DTYPE_UNSIGNED8,  8,  ATYPE_RO, acName1600_00, 1, NULL},
  {0x01, DTYPE_UNSIGNED32, 32, ATYPE_RO, acName1600_01, 0x70000108, NULL}, /* 0x7000:01, 8 bit */
};
const _objd SDO1A00[] = {
  {0x00, DTYPE_UNSIGNED8,  8,  ATYPE_RO, acName1A00_00, 1, NULL},
  {0x01, DTYPE_UNSIGNED32, 32, ATYPE_RO, acName1A00_01, 0x60000108, NULL}, /* 0x6000:01, 8 bit */
};
const _objd SDO1C00[] = {
  {0x00, DTYPE_UNSIGNED8, 8, ATYPE_RO, acName1C00_00, 4, NULL},
  {0x01, DTYPE_UNSIGNED8, 8, ATYPE_RO, acName1C00_01, 1, NULL}, /* SM0 = MbxOut */
  {0x02, DTYPE_UNSIGNED8, 8, ATYPE_RO, acName1C00_02, 2, NULL}, /* SM1 = MbxIn */
  {0x03, DTYPE_UNSIGNED8, 8, ATYPE_RO, acName1C00_03, 3, NULL}, /* SM2 = Outputs */
  {0x04, DTYPE_UNSIGNED8, 8, ATYPE_RO, acName1C00_04, 4, NULL}, /* SM3 = Inputs */
};
const _objd SDO1C12[] = {
  {0x00, DTYPE_UNSIGNED8,  8,  ATYPE_RO, acName1C12_00, 1, NULL},
  {0x01, DTYPE_UNSIGNED16, 16, ATYPE_RO, acName1C12_01, 0x1600, NULL},
};
const _objd SDO1C13[] = {
  {0x00, DTYPE_UNSIGNED8,  8,  ATYPE_RO, acName1C13_00, 1, NULL},
  {0x01, DTYPE_UNSIGNED16, 16, ATYPE_RO, acName1C13_01, 0x1A00, NULL},
};
const _objd SDO6000[] = {
  {0x00, DTYPE_UNSIGNED8, 8, ATYPE_RO, acName6000_00, 1, NULL},
  {0x01, DTYPE_UNSIGNED8, 8, ATYPE_RO, acName6000_01, 0, &Obj.Inputs.Status},
};
const _objd SDO7000[] = {
  {0x00, DTYPE_UNSIGNED8, 8, ATYPE_RO, acName7000_00, 1, NULL},
  {0x01, DTYPE_UNSIGNED8, 8, ATYPE_RO, acName7000_01, 0, &Obj.Outputs.Control},
};
/* The two SDO values (R5): read AND write via SDO, visible to SDO-Information */
const _objd SDO8000[] = {
  {0x00, DTYPE_UNSIGNED8,  8,  ATYPE_RO, acName8000_00, 2, NULL},
  {0x01, DTYPE_UNSIGNED32, 32, ATYPE_RW, acName8000_01, 0, &Obj.Parameters.Value1},
  {0x02, DTYPE_UNSIGNED32, 32, ATYPE_RW, acName8000_02, 0, &Obj.Parameters.Value2},
};

const _objectlist SDOobjects[] = {
  {0x1000, OTYPE_VAR,    0, 0, acName1000, SDO1000},
  {0x1008, OTYPE_VAR,    0, 0, acName1008, SDO1008},
  {0x1009, OTYPE_VAR,    0, 0, acName1009, SDO1009},
  {0x100A, OTYPE_VAR,    0, 0, acName100A, SDO100A},
  {0x1018, OTYPE_RECORD, 4, 0, acName1018, SDO1018},
  {0x1600, OTYPE_RECORD, 1, 0, acName1600, SDO1600},
  {0x1A00, OTYPE_RECORD, 1, 0, acName1A00, SDO1A00},
  {0x1C00, OTYPE_ARRAY,  4, 0, acName1C00, SDO1C00},
  {0x1C12, OTYPE_ARRAY,  1, 0, acName1C12, SDO1C12},
  {0x1C13, OTYPE_ARRAY,  1, 0, acName1C13, SDO1C13},
  {0x6000, OTYPE_RECORD, 1, 0, acName6000, SDO6000},
  {0x7000, OTYPE_RECORD, 1, 0, acName7000, SDO7000},
  {0x8000, OTYPE_RECORD, 2, 0, acName8000, SDO8000},
  {0xffff, 0xff, 0xff, 0xff, NULL, NULL}
};
```
**Rationale:** `0x8000:01`/`0x8000:02` use `ATYPE_RW` so the master can both read and write them (R5). Every object/entry carries a `name`, which `esc_coe.c` returns verbatim for the SDO-Information object- and entry-description responses (R6). The minimal `0x6000`/`0x7000` PDO image keeps the slave a realistic, OP-reachable device.

### 7.4 `main.c` (R2, R3) — stack init, FoE & EoE wiring
Key sequencing constraint (from [ecat_slv.c](../../../soes/ecat_slv.c#L350)): `EOE_config()` and `FOE_config()` must be called **before** `ecat_slv_init()`, which then calls `FOE_init()`/`EOE_init()` internally.

```c
#include <stdio.h>
#include "ecat_slv.h"
#include "esc_foe.h"
#include "esc_eoe.h"
#include "esc_hw.h"
#include "utypes.h"

#ifndef NELEMENTS
#define NELEMENTS(x) (sizeof(x)/sizeof((x)[0]))
#endif

_Objects Obj;

/* ---- Process-data callbacks ---- */
void cb_get_inputs (void) { /* Obj.Inputs.Status = <read local input>; */ }
void cb_set_outputs (void) { /* <drive local output> = Obj.Outputs.Control; */ }

/* ---- EoE re-init on INIT (mirrors rtl_lwip_eoe) ---- */
static void cb_state_change (uint8_t * as, uint8_t * an)
{
   if ((*as == INIT_TO_PREOP) && (*an == ESCinit)) { EOE_init(); }
}

/* ---- FoE (R2): one firmware file, writable only in BOOT ---- */
#define FOE_BUFFER_SIZE   1024u
static uint8_t foe_buffer[FOE_BUFFER_SIZE];

static uint32_t foe_write_firmware (foe_file_cfg_t * self, uint8_t * data, size_t length)
{
   /* DEPENDENCY D2: program 'length' bytes of 'data' to
      self->dest_start_address + self->address_offset on the ZynqMP flash.
      Return 0 on success, non-zero abort code on failure. */
   (void)self; (void)data; (void)length;
   return 0;
}

static foe_file_cfg_t foe_files[] = {
   {
      .name               = "firmware.bin",
      .max_data           = 0x00100000u,   /* 1 MiB cap (confirm) */
      .dest_start_address = 0u,
      .address_offset     = 0u,
      .filepass           = 0u,
      .write_only_in_boot = 1u,
      .write_function     = foe_write_firmware,
   },
};
static foe_cfg_t foe_config = {
   .fbuffer     = foe_buffer,
   .buffer_size = FOE_BUFFER_SIZE,
   .n_files     = NELEMENTS(foe_files),
   .files       = foe_files,
};

/* ---- EoE (R3): callbacks bridge to the platform TCP/IP stack (lwIP, A2) ---- */
static void appl_get_buffer (eoe_pbuf_t * ebuf);            /* alloc rx buffer  */
static void appl_free_buffer (eoe_pbuf_t * ebuf);           /* free buffer      */
static int  appl_load_eth_settings (void);                  /* publish local IP */
static int  appl_store_ethernet_settings (void);            /* apply master IP  */
static void appl_handle_recv_buffer (uint8_t port, eoe_pbuf_t * ebuf); /* -> stack */
static int  appl_fetch_send_buffer (uint8_t port, eoe_pbuf_t * ebuf);  /* stack ->  */
static void appl_fragment_sent (void);                      /* pump tx          */

static eoe_cfg_t eoe_config = {
   .get_buffer              = appl_get_buffer,
   .free_buffer             = appl_free_buffer,
   .load_eth_settings       = appl_load_eth_settings,
   .store_ethernet_settings = appl_store_ethernet_settings,
   .handle_recv_buffer      = appl_handle_recv_buffer,
   .fetch_send_buffer       = appl_fetch_send_buffer,
   .fragment_sent_event     = appl_fragment_sent,
};

int main (void)
{
   static esc_cfg_t config = {
      .user_arg                = "/spi0/et1100",   /* A1: ET1100 over PS-SPI */
      .use_interrupt           = 0,
      .watchdog_cnt            = 150,
      .set_defaults_hook       = NULL,
      .pre_state_change_hook   = NULL,
      .post_state_change_hook  = cb_state_change,
      .application_hook        = NULL,
      .safeoutput_override     = NULL,
      .pre_object_download_hook  = NULL,
      .post_object_download_hook = NULL,
      .pre_object_upload_hook    = NULL,
      .post_object_upload_hook   = NULL,
      .rxpdo_override          = NULL,
      .txpdo_override          = NULL,
      .esc_hw_interrupt_enable = NULL,
      .esc_hw_interrupt_disable= NULL,
      .esc_hw_eep_handler      = NULL,
      .esc_check_dc_handler    = NULL,
      .get_device_id           = NULL,
   };

   EOE_config(&eoe_config);   /* before init (R3) */
   FOE_config(&foe_config);   /* before init (R2) */

   ecat_slv_init(&config);
   while (1) { ecat_slv(); }
   return 0;
}
```
**Rationale:** Uses the current single-argument `FOE_config(foe_cfg_t*)` API ([esc_foe.h](../../../soes/esc_foe.h#L116)) and the `eoe_cfg_t` contract ([esc_eoe.h](../../../soes/esc_eoe.h#L25)). `write_only_in_boot = 1` makes `firmware.bin` accepted only in BOOT state, matching the FoE bootstrap pattern. The EoE callback bodies are the lwIP bridge (A2); their contract is in §8.3.

### 7.5 `slave.xml` (ESI) (R2, R3, R4, R6, R7)
Critical fragments (full ESI follows the `linux_lan9252demo`/`rtl_lwip_eoe` structure). The `<Mailbox>` children set the SII mailbox-protocol bits; `SdoInfo="true"` advertises the SDO-Information service (R6); `<Sm DefaultSize>` and `<BootStrap>` encode the 1486-byte mailbox (R7).

```xml
<Device Physics="YY">
  <Type ProductCode="#x9260" RevisionNo="#x1">zynqmp_beckhoff_demo</Type>
  <Name LcId="1033">ZynqMP Beckhoff Demo</Name>

  <Sm ControlByte="#x26" DefaultSize="1486" Enable="1" StartAddress="#x1000">MBoxOut</Sm>
  <Sm ControlByte="#x22" DefaultSize="1486" Enable="1" StartAddress="#x15CE">MBoxIn</Sm>
  <Sm ControlByte="#x24" Enable="1" StartAddress="#x1C00">Outputs</Sm>
  <Sm ControlByte="#x20" Enable="1" StartAddress="#x1D00">Inputs</Sm>

  <Mailbox DataLinkLayer="true">
    <CoE CompleteAccess="false" PdoAssign="false" PdoUpload="false" SdoInfo="true"/>  <!-- R4, R6 -->
    <EoE/>                                                                            <!-- R3 -->
    <FoE/>                                                                            <!-- R2 -->
  </Mailbox>

  <!-- Boot mailbox = 1486 B: SM0 0x1000 len 0x05CE, SM1 0x15CE len 0x05CE -->
  <Bootstrap>0010CE05CE15CE05</Bootstrap>                                             <!-- R2, R7 -->
</Device>
```
> **BootStrap encoding** (4× little-endian uint16: SM0 start, SM0 len, SM1 start, SM1 len): `0x1000→0010`, `0x05CE→CE05`, `0x15CE→CE15`, `0x05CE→CE05` ⇒ `0010CE05CE15CE05`. Verified against the template rule (`0010800080108000` = 128-byte boot mailbox).
>
> The ESI `<Objects>`/`<DataTypes>` sections must mirror `SDOobjects[]` from §7.3 (including `0x8000` with `Value 1`/`Value 2`). **MailboxProtocol** in the SII General category must have CoE|FoE|EoE bits set.

### 7.6 `CMakeLists.txt`
```cmake
add_executable (zynqmp_beckhoff_demo
  main.c
  slave_objectlist.c
  )
target_link_libraries (zynqmp_beckhoff_demo LINK_PUBLIC soes)
```
**Rationale:** Mirrors the existing application targets; the HAL is contributed via `HAL_SOURCES` (§7.8), not by the app target.

### 7.7 HAL interface — `soes/hal/zynqmp-beckhoff/esc_hw.{c,h}` (dependency D1)
The application/stack depend only on the SOES address-offset HAL contract. The new HAL must implement:

| Symbol | Signature | Responsibility |
|--------|-----------|----------------|
| `ESC_read`  | `void ESC_read (uint16_t address, void *buf, uint16_t len)` | Read `len` bytes from ESC offset over SPI |
| `ESC_write` | `void ESC_write (uint16_t address, void *buf, uint16_t len)` | Write `len` bytes to ESC offset over SPI |
| `ESC_init`  | `void ESC_init (const esc_cfg_t *cfg)` | Open SPI PDI named by `cfg->user_arg`, reset ESC |
| `ESC_reset` | `void ESC_reset (void)` | Optional ESC reset sequence |
| `ESC_interrupt_enable` / `_disable` | `void (uint32_t mask)` | Only if `use_interrupt=1` (this demo uses polling) |

**Rationale:** Keeps the application portable. The body (SPI transactions, ET1100 read/write framing) is platform work (D1); only the contract is fixed here. This demo uses polling (`use_interrupt = 0`), so the interrupt hooks may be `NULL`.

### 7.8 Build wiring (`cmake/`)
Add a target selector analogous to [cmake/Linux.cmake](../../../cmake/Linux.cmake): when the ZynqMP-Beckhoff target is selected, set
```cmake
set (SOES_DEMO applications/zynqmp_beckhoff_demo)
set (HAL_SOURCES
  ${SOES_SOURCE_DIR}/soes/hal/zynqmp-beckhoff/esc_hw.c
  ${SOES_SOURCE_DIR}/soes/hal/zynqmp-beckhoff/esc_hw.h)
include_directories(${SOES_SOURCE_DIR}/soes/hal/zynqmp-beckhoff)
```
The top-level [CMakeLists.txt](../../../CMakeLists.txt) already consumes `${SOES_DEMO}` and `${HAL_SOURCES}`.

---

## 8. Interface Contract

### 8.1 CoE object dictionary (master-visible)
| Index:Sub | Name | Type | Access | Default | Storage / note |
|-----------|------|------|--------|---------|----------------|
| 0x1000 | Device Type | U32 | RO | 0x00001389 | profile 5001 |
| 0x1008 | Device Name | STRING | RO | "zynqmp_beckhoff_demo" | — |
| 0x1009 | Hardware Version | STRING | RO | HW_REV | — |
| 0x100A | Software Version | STRING | RO | SW_REV | — |
| 0x1018:01..04 | Identity (Vendor/Product/Rev/Serial) | U32 | RO | 0x1337 / 0x9260 / 1 / 0 | placeholders A-flagged |
| 0x1600:01 | Control RxPDO map | U32 | RO | 0x70000108 | maps 0x7000:01 |
| 0x1A00:01 | Status TxPDO map | U32 | RO | 0x60000108 | maps 0x6000:01 |
| 0x1C00:01..04 | SM communication type | U8 | RO | 1,2,3,4 | — |
| 0x1C12:01 | SM2 assign | U16 | RO | 0x1600 | — |
| 0x1C13:01 | SM3 assign | U16 | RO | 0x1A00 | — |
| 0x6000:01 | Status (input) | U8 | RO | — | `Obj.Inputs.Status` |
| 0x7000:01 | Control (output) | U8 | RO | — | `Obj.Outputs.Control` |
| **0x8000:01** | **Value 1** | **U32** | **RW** | 0 | **`Obj.Parameters.Value1`** (R5) |
| **0x8000:02** | **Value 2** | **U32** | **RW** | 0 | **`Obj.Parameters.Value2`** (R5) |

### 8.2 Mailbox / Sync-Manager memory map (R7)
| SM | Role | Start | Length | End | ControlByte | Active |
|----|------|-------|--------|-----|-------------|--------|
| SM0 | MBoxOut (master→slave) | 0x1000 | 1486 (0x5CE) | 0x15CD | 0x26 | yes |
| SM1 | MBoxIn (slave→master) | 0x15CE | 1486 (0x5CE) | 0x1B9B | 0x22 | yes |
| SM2 | Outputs (RxPDO) | 0x1C00 | ≤128 | — | 0x24 | yes |
| SM3 | Inputs (TxPDO) | 0x1D00 | ≤128 | — | 0x20 | yes |
| SM0_b | Boot MBoxOut | 0x1000 | 1486 | 0x15CD | 0x26 | BOOT |
| SM1_b | Boot MBoxIn | 0x15CE | 1486 | 0x1B9B | 0x22 | BOOT |

### 8.3 EoE callback contract (`eoe_cfg_t`, R3)
| Callback | Direction | Contract |
|----------|-----------|----------|
| `get_buffer` | stack→app | Allocate a frame buffer; set `payload`,`pbuf`,`len`. |
| `free_buffer` | stack→app | Release a previously allocated buffer. |
| `load_eth_settings` | stack→app | Publish local IP/DNS to the master (`EOE_ecat_set_*`). Return 0 on success. |
| `store_ethernet_settings` | stack→app | Apply master-provided IP via `EOE_ecat_get_*` to lwIP. Return 0 on success. |
| `handle_recv_buffer` | stack→app | Hand a reassembled Ethernet frame to the TCP/IP stack. |
| `fetch_send_buffer` | app→stack | Provide the next outbound frame; return length, or −1 if none. |
| `fragment_sent_event` | stack→app | Pump another stack cycle if more fragments are queued. |

### 8.4 FoE file contract (`foe_file_cfg_t`, R2)
| Field | Value | Meaning |
|-------|-------|---------|
| `name` | `"firmware.bin"` | File name the master must use |
| `max_data` | 0x00100000 | Max accepted size (confirm) |
| `write_only_in_boot` | 1 | Accepted only in BOOT state |
| `write_function` | `foe_write_firmware` | Flush buffered data to flash (D2); return 0 / abort code |

---

## 9. Mailbox Sizing Analysis (R7)

**Why SM2/SM3 move.** The default SOES template sets `SM2_sma = 0x1100`, only 256 bytes above the mailbox base. With `MBXSIZE = 1486` the operational mailboxes occupy `0x1000–0x1B9B`, so the default SM2 at `0x1100` would sit **inside** MBoxOut. SM2/SM3 are therefore relocated to `0x1C00`/`0x1D00`.

**DPRAM budget (ET1100 process RAM `0x1000–0x2FFF`, 8 KiB).**
| Region | Range | Size |
|--------|-------|------|
| MBoxOut (SM0) | 0x1000–0x15CD | 1486 B |
| MBoxIn (SM1) | 0x15CE–0x1B9B | 1486 B |
| Outputs (SM2) | 0x1C00–0x1C7F | ≤128 B |
| Inputs (SM3) | 0x1D00–0x1D7F | ≤128 B |
| **Highest used** | **≈0x1D7F** | **< 0x2FFF ✓** |

Total ≈ 3.0 KiB of 8 KiB — comfortable headroom. **Functional benefit:** a 1486-byte mailbox lets a full Ethernet MTU EoE fragment and large CoE SDO-Information responses transfer with minimal fragmentation (note `ODLISTSIZE` scales with `ESC_MBX1_sml` in [esc_coe.c](../../../soes/esc_coe.c#L1147)).

> **Verify at implementation:** confirm the target ESC variant's process-RAM size (ET1100 = 8 KiB). On an ESC with smaller RAM the SM map must be re-budgeted.

---

## 10. Non-Functional Requirements

| Area | Consideration |
|------|---------------|
| **Memory** | +2× ≈1.4 KiB mailbox buffers in ESC DPRAM (host-side mailbox staging is bounded by `MBXSIZE`). `foe_buffer[1024]` + `foe_files[]` are static. Budget verified §9. |
| **Performance** | Polling loop (`use_interrupt = 0`); SPI PDI latency dominates. Larger mailbox reduces FoE/EoE/SDO-Info fragment count → fewer round-trips. |
| **Security** | FoE firmware path is BOOT-only (`write_only_in_boot = 1`); `filepass` available for a password gate (D2 should validate before flashing — **OWASP-style input validation at the FoE boundary**). EoE frames are bridged to lwIP — apply normal network hygiene; do not auto-trust master-provided IP beyond the EoE settings. SDO writes limited to RW objects (`0x8000`) only. |
| **Reliability** | Watchdog `watchdog_cnt = 150`; mailbox SM watchdog per ESC. EoE re-init on INIT transition prevents stale buffers (`cb_state_change`). |
| **Portability** | Application is HAL-agnostic via the address-offset contract (§7.7); only the HAL is platform-specific. |
| **Accessibility / UI** | No human UI on the device; "UI" is the master-tool object-dictionary view (mockup §11). |

---

## 11. UI Mockup — SDO-Information view in the master (R6)

When the master performs *Read OD list → object/entry description*, the operator sees the slave's dictionary, including the two writable values. A wireframe of that view is provided as:

`doc/design/US-ZBD-01/mockup_sdo_info_view_20260625T0829.svg`

It depicts a TwinCAT/SOEM-style object list with `0x8000:01 "Value 1"` and `0x8000:02 "Value 2"` (RW, UDINT) highlighted, plus the mailbox-protocol badges (CoE/FoE/EoE) and mailbox size 1486.

---

## 12. Test & Verification Guidance (for WA03-qa)

| # | Test | Expected |
|---|------|----------|
| T1 | Build `zynqmp_beckhoff_demo` against `soes` | Compiles & links, no warnings (`-Wall -Wextra -Werror` style) |
| T2 | Bring slave to PREOP | Reaches PREOP; SM0/SM1 length registers read `0x5CE` (1486) |
| T3 | SDO read `0x8000:01`/`:02` | Returns current `Value1`/`Value2` |
| T4 | SDO write `0x8000:01`/`:02`, read back | Written value persists in `Obj.Parameters` |
| T5 | SDO-Information: Get OD List | Returns all indices incl. `0x8000` |
| T6 | SDO-Information: object & entry description for `0x8000` | Names "Parameters"/"Value 1"/"Value 2", type UDINT, access RW |
| T7 | FoE: INIT→BOOT, write `firmware.bin` | Accepted only in BOOT; `foe_write_firmware` invoked |
| T8 | EoE: master sets IP / pings | `store_ethernet_settings` applies IP; frames bridged |
| T9 | Reach OP with 1-byte I/O | `0x6000:01` updates; `0x7000:01` drives output |

---

## 13. Risks & Mitigations
| ID | Risk | Likelihood | Impact | Mitigation |
|----|------|-----------|--------|------------|
| RK1 | HAL (D1) not yet available → cannot run on hardware | High | High | Specify HAL contract now (§7.7); allow host-build/lint of app objects independently |
| RK2 | Target ESC has < 8 KiB process RAM → SM map overflow | Low | High | §9 budget + explicit verify-at-impl note |
| RK3 | EoE without lwIP on target | Medium | Medium | Callback contract (§8.3) isolates stack choice; A2 flagged |
| RK4 | Placeholder Vendor/Product/MAC shipped | Medium | Medium | Flag in OD (§8.1); confirm before release |
| RK5 | ESI `<Objects>` drift from `SDOobjects[]` | Medium | Medium | T5/T6 cross-check OD list vs ESI |

---

## 14. Open Questions
1. **Q1 (A1):** Exact Beckhoff ESC part and PDI (ET1100 over PS-SPI assumed). Confirm SPI device path / chip-select.
2. **Q2 (A2):** Confirm EoE TCP/IP stack (lwIP assumed) and whether a dedicated `eoe` netif exists in the BSP.
3. **Q3:** Real Vendor ID / Product Code / serial-number policy and MAC source for EoE.
4. **Q4:** FoE firmware flash layout / partition and password policy (D2).
5. **Q5:** Is process data (1-byte I/O) desired, or should the demo be mailbox-only? (Design includes a minimal PDO image for a connectable device.)

---

## 15. Revision History
| Rev | Timestamp | Author | Change |
|-----|-----------|--------|--------|
| 1 | 2026-06-25T08:29 | WA01-Design | Initial design for `zynqmp_beckhoff_demo` (R1–R7). |

---

## 16. Document Sign-Off

> **Gate status:** The Design → Implement gate is **auto-approved via YOLO mode**
> (`disable-human-review: true` in `agent-instructionset.instructions.md`); the pipeline
> advanced to WA02-implement without waiting for human sign-off. The sign field below is
> retained for the record so a human reviewer may counter-sign retrospectively.

| Field | Entry |
|-------|-------|
| **Signature / Initials** | ____________________________ |
| **Date** | ____________________________ |
| **Name / Title** | ____________________________ |
| **Decision** | ☐ Approved   ☐ Approved w/ comments   ☐ Rejected |
| **Comments** | ____________________________________________________ |

---
*Document ID: `DesignDoc_US-ZBD-01_20260625T0829` · User Story: US-ZBD-01 · Generated by WA01-Design.*
