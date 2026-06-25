# Handover — US-ZBD-02

> **Story:** US-ZBD-02 — Preconfigured SII EEPROM image generator + build integration for `zynqmp_beckhoff_demo`
> **Feature:** F-ZBD — SOES sample applications for Xilinx Zynq UltraScale+ MPSoC targets
> **Current stage:** WA01-Design → handed off to WA02-implement
> **Builds on:** US-ZBD-01 (the `zynqmp_beckhoff_demo` application)

---

## Upstream Context

> ⚠️ **Pipeline note (no-silent-failure escalation):** This story entered the pipeline
> **directly at the Design stage**. No WA00-Planner artifacts were provided. The **verbatim user
> request** below is therefore treated as the authoritative requirements input. If formal Planner
> artifacts are produced later, the Design Document must be reconciled against them.

### Verbatim user request
> Create a design for a script, which creates `slave_eeprom` so I do not need to use the platform
> EEPROM but I have one preconfigured. Do I also need something on CMAKE for the
> `applications/zynqmp_beckhoff_demo`?

### Derived requirements
| # | Requirement | Source |
|---|-------------|--------|
| RQ1 | A script that creates the slave EEPROM (SII) image from the preconfigured ESI (`slave.xml`) | User request |
| RQ2 | "Preconfigured" image so the **platform EEPROM is not needed** (emulation) | User request |
| RQ3 | CMake integration for `applications/zynqmp_beckhoff_demo` | User request (explicit question) |
| RQ4 | Generated SII must be valid (CRC8) and consistent with `ecat_options.h` / ESI | Derived |
| RQ5 | Reproducible on Windows dev host + CI, no exotic toolchain | Derived |

---

## WA01-Design — Summary & Handoff to WA02-implement

- **Design Document:** `doc/design/US-ZBD-02/DesignDoc_US-ZBD-02_20260625T1130.md`
- **SII layout map (SVG):** `doc/design/US-ZBD-02/sii_layout_map_20260625T1130.svg`
- **Gate status:** Design → Implement gate **auto-approved via YOLO mode**
  (`disable-human-review: true` in `agent-instructionset.instructions.md`). Logged in daily-log.
- **Next agent:** WA02-implement.

### Direct answer to the user's CMake question
**Yes — CMake changes are required** for `applications/zynqmp_beckhoff_demo` (Design §4.2, §7.2):
1. `find_package(Python3 REQUIRED COMPONENTS Interpreter)`.
2. `add_custom_command` that runs `tools/gen_sii.py slave.xml --c sii_eeprom.c --bin sii_eeprom.bin --strict`
   so the SII auto-regenerates whenever `slave.xml` changes.
3. Add the generated `sii_eeprom.c` to `add_executable(zynqmp_beckhoff_demo …)` and include the
   build dir (Mode A). Mode B needs only steps 1–2 (the `.bin` is the deliverable).

### Key design decisions (authoritative for WA02-implement)
| # | Decision |
|---|----------|
| DD1 | **Script** = `tools/gen_sii.py` (Python 3 stdlib, reusable SOES-wide). ESI → `sii_eeprom.bin` **and** a portable `sii_eeprom.c` (`const uint8_t sii_eeprom[]` + `sii_eeprom_size`). |
| DD2 | **Two modes**, same generated artifact: **Mode A** (firmware EEPROM emulation — recommended, matches the request) and **Mode B** (flash a physical EEPROM once). CMake option `ZBD_SII_EMULATION` (default ON = Mode A). |
| DD3 | **Primary link path = generated C array** (no `objcopy`/target-triple dependency, host- and aarch64-portable). `objcopy` blob path offered only as alternative (§7.2.2). |
| DD4 | **Consumption path (Mode A):** new HAL back-end `soes/hal/zynqmp-beckhoff/esc_hw_eep.c` (`EEP_init`/`EEP_read`/`EEP_write`/`ESC_eep_handler`) serving the embedded SII via the core `EEP_process` (`esc_eep.c`, unchanged). Mirrors the `xmc4`/`tiesc` pattern. |
| DD5 | **`main.c` wiring:** set `config.esc_hw_eep_handler = ESC_eep_handler` (was NULL) and call `EEP_init()` at startup. |
| DD6 | **ESI is the single source of truth** (A6). Generator derives Vendor/Product/Rev/Serial, SM map, BootStrap, mailbox protocols, strings + categories from `slave.xml`. CRC8 (poly 0x07, init 0xFF, bytes 0–13) recomputed into word 0x07 (C4). |
| DD7 | **Validation (`--strict`)** asserts CRC, 1486-byte mailbox words 0x14–0x17 = `1000 05CE 15CE 05CE`, protocol word 0x18 = 0x0E, word-aligned categories, `0xFFFF` terminator. Cross-check vs known-good `rtl_xmc4_dynpdo/sii_eeprom.bin`. |
| DD8 | **No SOES core changes** (C1). Only `tools/`, the demo `CMakeLists.txt`/`main.c`, the new HAL `esc_hw_eep.c`/`esc_hw.h`, and (optional) `cmake/Linux.cmake` HAL_SOURCES. |

### WA02-implement must resolve open questions (Design §12)
- **Q1 (A5):** Does the target Beckhoff ESC/PDI support host-side EEPROM emulation (Mode A) or
  must the SII be in a physical I²C EEPROM (Mode B)? Determines whether DD4/DD5 are wired.
- **Q2 (D5):** Confirm `<ConfigData>` (PDI control/config words 0x00–0x03). Generator uses
  defaults + a `--configdata` override until confirmed.
- **Q3:** EEPROM size (2/4/8 Kibit) → word 0x3E + padding.
- **Q4:** Place generator at `tools/` (recommended) vs app-local.
- **Q5:** Default to Mode A embed (recommended) vs `.bin`-only (Mode B).

### Implementation pointers (verified against the codebase)
- Core emulator already present: `soes/esc_eep.c` `EEP_process` calls `EEP_read`/`EEP_write`
  and is invoked via `ESCvar.esc_hw_eep_handler` from `ecat_slv.c` (`ecat_slv_poll`/`_worker`).
- Reference back-end + handler: `soes/hal/xmc4/esc_hw.c` (`ESC_eep_handler` → `EEP_process()`),
  `soes/hal/rt-kernel-xmc4/esc_hw_eep.c` (RAM buffer loaded from `_binary_sii_eeprom_bin_*`).
- Reference CMake blob pattern: `applications/rtl_xmc4_dynpdo/CMakeLists.txt` (`objcopy` → `.o`).
- `esc_cfg_t.esc_hw_eep_handler` field: `soes/esc.h` (~L341/L466); set in `soes/esc.c` (~L1363).
- The US-ZBD-01 demo currently sets `.esc_hw_eep_handler = NULL` in
  `applications/zynqmp_beckhoff_demo/main.c` (L184) — this is the line DD5 changes.

## Open Questions / Assumptions for Downstream Agents
- **A5** Mode A requires ESC host-side EEPROM-emulation support — confirm for the chosen Beckhoff ESC.
- **A6** `slave.xml` already mirrors the C object dictionary (US-ZBD-01 golden rule) — keep it so.
- **A7** Python 3.8+ available on dev host + CI (stdlib only).

---

_Last updated: 2026-06-25T11:30 by WA01-Design — design complete, YOLO-approved, handed to WA02-implement._
