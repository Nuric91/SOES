# Working Set — US-ZBD-02

## Artifacts produced by WA01-Design (owned by WA01-Design)
| File | Status | Notes |
|------|--------|-------|
| `doc/design/US-ZBD-02/DesignDoc_US-ZBD-02_20260625T1130.md` | Created | Authoritative design specification |
| `doc/design/US-ZBD-02/sii_layout_map_20260625T1130.svg` | Created | SII binary layout map (structural diagram) |
| `.memory/US-ZBD-02/handover.md` | Created | Story handover context |
| `.memory/US-ZBD-02/task-status.md` | Created | Story task status |
| `.memory/US-ZBD-02/working-set.md` | Created | This file |
| `.memory/US-ZBD-02/daily-log.md` | Created | Action log |

## Files to be CREATED / MODIFIED by WA02-implement (per Design §5.2, §7)
| File | Action | Design ref |
|------|--------|-----------|
| `tools/gen_sii.py` | create | §7.1 |
| `tools/README.md` | create (optional) | §5.2 |
| `applications/zynqmp_beckhoff_demo/CMakeLists.txt` | modify (Python3 + custom cmd + link) | §7.2 |
| `soes/hal/zynqmp-beckhoff/esc_hw_eep.c` | create (Mode A back-end) | §7.3 |
| `soes/hal/zynqmp-beckhoff/esc_hw.h` | modify (declare `ESC_eep_handler`/`EEP_init`) | §7.3, §7.4 |
| `applications/zynqmp_beckhoff_demo/main.c` | modify (`esc_hw_eep_handler = ESC_eep_handler`) | §7.4 |
| `cmake/Linux.cmake` | modify (optional: add `esc_hw_eep.c` to HAL_SOURCES) | §7.2.4 |
| `sii_eeprom.bin` / `sii_eeprom.c` | generated (build dir, NOT committed) | §7.1.4 |

## Input / reference files (read-only, NOT modified)
- `applications/zynqmp_beckhoff_demo/slave.xml` (ESI — generator input, single source of truth)
- `applications/zynqmp_beckhoff_demo/ecat_options.h` (SM/mailbox consistency check)
- `applications/rtl_xmc4_dynpdo/{CMakeLists.txt,sii_eeprom.bin,slave.esx,slave.xml}` (known-good reference)
- `soes/esc_eep.c`, `soes/esc_eep.h` (core EEPROM emulator — unchanged, C1)
- `soes/hal/xmc4/esc_hw.c`, `soes/hal/rt-kernel-xmc4/esc_hw_eep.{c,h}` (back-end reference)
- `soes/esc.h` (`esc_cfg_t.esc_hw_eep_handler`), `soes/ecat_slv.c` (handler call site)

**Design status:** complete. Gate auto-approved (YOLO). Handed to WA02-implement. No code implemented by WA01-Design (stayed in lane).
