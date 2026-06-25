# Working Set — US-ZBD-01

## Artifacts produced by WA01-Design (owned by WA01-Design)
| File | Status | Notes |
|------|--------|-------|
| `doc/design/US-ZBD-01/DesignDoc_US-ZBD-01_20260625T0829.md` | Created | Authoritative design specification |
| `doc/design/US-ZBD-01/mockup_sdo_info_view_20260625T0829.svg` | Created | SDO-info view mockup (master tool) |
| `.memory/US-ZBD-01/handover.md` | Created | Story handover context |
| `.memory/US-ZBD-01/task-status.md` | Created | Story task status |
| `.memory/US-ZBD-01/working-set.md` | Created | This file |
| `.memory/US-ZBD-01/daily-log.md` | Created | Action log |

## Files CREATED / MODIFIED by WA02-implement
| File | Action | Status | Design ref |
|------|--------|--------|-----------|
| `applications/zynqmp_beckhoff_demo/ecat_options.h` | created | Done | §7.1 |
| `applications/zynqmp_beckhoff_demo/utypes.h` | created | Done | §7.2 |
| `applications/zynqmp_beckhoff_demo/slave_objectlist.c` | created | Done | §7.3 |
| `applications/zynqmp_beckhoff_demo/main.c` | created | Done | §7.4 |
| `applications/zynqmp_beckhoff_demo/slave.xml` | created | Done | §7.5 |
| `applications/zynqmp_beckhoff_demo/CMakeLists.txt` | created | Done | §7.6 |
| `soes/hal/zynqmp-beckhoff/esc_hw.h` | created | Done | §7.7 |
| `soes/hal/zynqmp-beckhoff/esc_hw.c` | created | Done (D1 stub body) | §7.7 |
| `cmake/Linux.cmake` | modified | Done | §7.8 |
| `doc/implement/US-ZBD-01/VerificationPlan_US-ZBD-01_20260625T0930.md` | created | Done | — |

**Implementation status:** complete. Build T1 **PASS** (gcc 9.4.0, strict flags, CMake static-library
link model). Static-analysis diagnostics: no errors. Changes **staged** (`git add`), **not committed**
(WA04-deploy owns the source commit). SOES core unchanged (C1).

## Reference files consulted (read-only, NOT modified)
- `applications/rtl_lwip_eoe/*` (EoE reference)
- `applications/rtl_slavedemo/*` (FoE/bootstrap + ET1100/SPI reference)
- `applications/linux_lan9252demo/*` (object dictionary + ESI reference)
- `soes/options.h`, `soes/esc.h`, `soes/esc_coe.h`, `soes/esc_eoe.h`, `soes/esc_foe.h`, `soes/ecat_slv.h`
- `soes/CMakeLists.txt`, `CMakeLists.txt`, `cmake/Linux.cmake`
