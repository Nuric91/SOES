# Handover — US-ZBD-01

> **Story:** US-ZBD-01 — ZynqMP + Beckhoff ESC EtherCAT slave demo (`zynqmp_beckhoff_demo`)
> **Feature:** F-ZBD — SOES sample applications for Xilinx Zynq UltraScale+ MPSoC targets
> **Current stage:** WA02-implement → handed off to WA03-qa

---

## Upstream Context

> ⚠️ **Pipeline note (no-silent-failure escalation):** This story entered the pipeline
> **directly at the Design stage**. No WA00-Planner artifacts (user-story breakdown, task
> schedule, dependency/risk analysis) were provided. The **verbatim user request** below is
> therefore treated as the authoritative requirements input for design. If formal Planner
> artifacts are produced later, this Design Document must be reconciled against them.

### Verbatim user request
> Create a new application using the SOES. This application should be named
> `zynqmp_beckhoff_demo`. It should have FoE, EoE and CoE activated. It should have two
> values as SDO value available. A EtherCAT master should be able to read out SDO info.
> The mailbox size should be 1486.

### Derived requirements
| # | Requirement | Source |
|---|-------------|--------|
| R1 | New SOES application named `zynqmp_beckhoff_demo` under `applications/` | User request |
| R2 | FoE (File over EtherCAT) enabled | User request |
| R3 | EoE (Ethernet over EtherCAT) enabled | User request |
| R4 | CoE (CANopen over EtherCAT) enabled with SDO Information service | User request |
| R5 | Two values exposed as readable/writable SDO entries | User request |
| R6 | EtherCAT master can read out SDO Information (OD list, object & entry descriptions) | User request |
| R7 | Mailbox size = 1486 bytes (and recomputed SM memory layout) | User request |

---

## WA01-Design — Summary & Handoff to WA02-implement

- Design Document: `doc/design/US-ZBD-01/DesignDoc_US-ZBD-01_20260625T0829.md`
- UI mockup: `doc/design/US-ZBD-01/mockup_sdo_info_view_20260625T0829.svg`
- **Gate status:** Design → Implement gate **auto-approved via YOLO mode**
  (`disable-human-review: true` in `agent-instructionset.instructions.md`). Logged in daily-log.
- **Next agent:** WA02-implement.

### Key design decisions (authoritative for WA02-implement)
| # | Decision |
|---|----------|
| DD1 | New app at `applications/zynqmp_beckhoff_demo/` (6 files) + new HAL folder `soes/hal/zynqmp-beckhoff/` + CMake wiring. No SOES core changes. |
| DD2 | `USE_FOE=1`, `USE_EOE=1`; CoE is core (no flag) — enable via mailbox + ESI `SdoInfo="true"`. |
| DD3 | `MBXSIZE=MBXSIZEBOOT=1486`; **relocate** SM2→`0x1C00`, SM3→`0x1D00` to avoid DPRAM overlap (see Design §9). |
| DD4 | Two SDO values = `0x8000:01 "Value 1"` / `0x8000:02 "Value 2"`, UNSIGNED32, **RW**, backed by `Obj.Parameters.Value1/Value2`. |
| DD5 | SDO-Information (R6) needs only descriptive `name` fields + `SdoInfo="true"`; service already in `esc_coe.c`. |
| DD6 | `FOE_config()`/`EOE_config()` MUST run before `ecat_slv_init()`. Use current single-arg `FOE_config(foe_cfg_t*)`. |
| DD7 | ESI BootStrap = `0010CE05CE15CE05` (1486-byte boot mailbox). |
| DD8 | HAL (D1) and FoE flash back-end (D2) bodies are platform deps — interfaces specified, bodies stubbed. |

### WA02-implement must resolve open questions (Design §14)
Q1 ESC/PDI (ET1100 over PS-SPI?), Q2 EoE stack (lwIP?), Q3 Vendor/Product/MAC, Q4 FoE flash layout, Q5 keep minimal PDO image.

## Open Questions / Assumptions for Downstream Agents
- **A1** Target ESC is the Beckhoff **ET1100**, accessed over the ZynqMP PS-SPI PDI
  (mirrors the `rtl_slavedemo` `user_arg = "/spi0/et1100"` pattern). Confirm exact PDI.
- **A2** EoE is bridged to an **lwIP** TCP/IP stack on ZynqMP (Xilinx standard). Confirm stack.
- **A3** A platform HAL (`soes/hal/zynqmp-beckhoff/`) is required; its concrete
  register/SPI implementation is a separate dependency flagged in the Design Document.

---

## WA02-implement — Summary & Handoff to WA03-qa

- **Upstream input:** `doc/design/US-ZBD-01/DesignDoc_US-ZBD-01_20260625T0829.md` (auto-approved via YOLO).
- **Feature branch:** `feature/US-ZBD-01-zynqmp-beckhoff-demo` (branched from `dev_cw_costa`).
- **Verification Plan:** `doc/implement/US-ZBD-01/VerificationPlan_US-ZBD-01_20260625T0930.md`.
- **Gate status:** Implement → QA handoff under YOLO mode (no human review gate).
- **Git state:** changes **staged only** (`git add`); **no commit/push/tag** (reserved for WA04-deploy per Git Commit & Push Policy). Proposed commit message is in Verification Plan §7.

### Code changes (8 added, 1 modified, 0 deleted; SOES core unchanged — C1)
| File | Action | Design ref |
|------|--------|-----------|
| `applications/zynqmp_beckhoff_demo/ecat_options.h` | added | §7.1 |
| `applications/zynqmp_beckhoff_demo/utypes.h` | added | §7.2 |
| `applications/zynqmp_beckhoff_demo/slave_objectlist.c` | added | §7.3 |
| `applications/zynqmp_beckhoff_demo/main.c` | added | §7.4 |
| `applications/zynqmp_beckhoff_demo/slave.xml` | added | §7.5 |
| `applications/zynqmp_beckhoff_demo/CMakeLists.txt` | added | §7.6 |
| `soes/hal/zynqmp-beckhoff/esc_hw.h` | added | §7.7 |
| `soes/hal/zynqmp-beckhoff/esc_hw.c` | added | §7.7 |
| `cmake/Linux.cmake` | modified | §7.8 |

### Verification result (T1)
- Built with `gcc 9.4.0` replicating the CMake static-library model + strict flags
  (`-Wall -Wextra -Wconversion -Wno-unused-parameter -Werror`): **all TUs compile clean, demo links**
  (`zynqmp_beckhoff_demo`, 66 920 bytes). VS Code diagnostics: no errors.
- Full transcript + the `esc_eep.o` drop rationale are in Verification Plan §4.

### Requirement coverage
- R1 new app; R2 FoE (`USE_FOE=1`, `foe_files[]`); R3 EoE (`USE_EOE=1`, `EOE_config` + callbacks);
  R4 CoE/SDO-info (`SdoInfo="true"` + full OD); R5 two RW values (`0x8000:01/02`);
  R6 descriptive names on all objects/entries; R7 `MBXSIZE=1486` with SM2→`0x1C00`, SM3→`0x1D00`.

### Carried-forward dependencies & open questions (not defects — platform integration, stubbed behind specified interfaces)
| ID | Item |
|----|------|
| D1 | Concrete ET1100-over-SPI HAL body (`soes/hal/zynqmp-beckhoff/esc_hw.c`). |
| D2 | FoE firmware flash back-end (`foe_write_firmware()` in `main.c`). |
| D3 | EoE ↔ lwIP TCP/IP bridge (EoE callbacks in `main.c`; self-contained stubs for host build). |
| Q1 | Exact ESC part / SPI PDI path (`user_arg="/spi0/et1100"`; ESI `ConfigData`/`ByteSize` placeholder flagged in `slave.xml`). |
| Q3 | Final Vendor ID / Product code / MAC (placeholders `0x1337` / `0x9260`). |
| Q4 | FoE flash partition layout. |
| Q5 | PDO image kept minimal (1 RxPDO `0x1600`, 1 TxPDO `0x1A00`). |

### Notes for WA03-qa
- Use Design §12 (tests T1–T9) as the QA checklist. T1 (build) is **PASS** (Verification Plan §4).
- ESI ↔ object-dictionary consistency (RK5) and the 1486-byte SM relocation (DD3) are the highest-value review targets.
- EoE callbacks are self-contained stubs (no lwIP) so the demo is host-buildable; the lwIP bridge is dependency D3/A2.

---

_Last updated: 2026-06-25T08:29 by WA01-Design — design complete, YOLO-approved, handed to WA02-implement._
_Last updated: 2026-06-25T09:30 by WA02-implement — implementation complete, T1 build PASS, changes staged (not committed), handed off to WA03-qa._
