# Verification Plan — `zynqmp_beckhoff_demo`

| Field | Value |
|-------|-------|
| **Document ID** | `VerificationPlan_US-ZBD-01_20260625T0930` |
| **User Story ID** | US-ZBD-01 |
| **Feature ID** | F-ZBD — SOES sample applications for Xilinx Zynq UltraScale+ MPSoC targets |
| **Author (agent)** | WA02-implement |
| **Created** | 2026-06-25T09:30 |
| **Upstream input** | `DesignDoc_US-ZBD-01_20260625T0829` (auto-approved via YOLO mode) |
| **Feature branch** | `feature/US-ZBD-01-zynqmp-beckhoff-demo` |
| **Downstream** | WA03-qa |
| **Status** | Implementation complete — staged, not committed (per Git Commit & Push Policy) |

---

## 1. Purpose

This Verification Plan accompanies the implementation of User Story **US-ZBD-01**
(`zynqmp_beckhoff_demo`). It enumerates every file added or modified, maps each change
back to the approved Design Document, records the local build verification, and proposes
the commit message to be consumed by **WA04-deploy**. No design decisions were made; all
changes implement the Design Document verbatim, with platform dependencies (D1, D2, D3)
stubbed behind the interfaces specified by the design.

---

## 2. Summary of Changes

### 2.1 Files added
| # | File | Role | Design ref |
|---|------|------|-----------|
| A1 | [applications/zynqmp_beckhoff_demo/ecat_options.h](../../../applications/zynqmp_beckhoff_demo/ecat_options.h) | Protocol enables, `MBXSIZE=1486`, recomputed SM map | §7.1 |
| A2 | [applications/zynqmp_beckhoff_demo/utypes.h](../../../applications/zynqmp_beckhoff_demo/utypes.h) | `_Objects` storage incl. the two SDO values | §7.2 |
| A3 | [applications/zynqmp_beckhoff_demo/slave_objectlist.c](../../../applications/zynqmp_beckhoff_demo/slave_objectlist.c) | CoE object dictionary `SDOobjects[]` | §7.3 |
| A4 | [applications/zynqmp_beckhoff_demo/main.c](../../../applications/zynqmp_beckhoff_demo/main.c) | Stack init + FoE/EoE wiring + I/O callbacks | §7.4 |
| A5 | [applications/zynqmp_beckhoff_demo/slave.xml](../../../applications/zynqmp_beckhoff_demo/slave.xml) | ESI (mailbox protocols, SdoInfo, BootStrap) | §7.5 |
| A6 | [applications/zynqmp_beckhoff_demo/CMakeLists.txt](../../../applications/zynqmp_beckhoff_demo/CMakeLists.txt) | Application build target | §7.6 |
| A7 | [soes/hal/zynqmp-beckhoff/esc_hw.h](../../../soes/hal/zynqmp-beckhoff/esc_hw.h) | HAL header (D1) — interrupt hooks | §7.7 |
| A8 | [soes/hal/zynqmp-beckhoff/esc_hw.c](../../../soes/hal/zynqmp-beckhoff/esc_hw.c) | HAL stub (D1) — `ESC_read/write/init/reset` | §7.7 |

### 2.2 Files modified
| # | File | Change | Design ref |
|---|------|--------|-----------|
| M1 | [cmake/Linux.cmake](../../../cmake/Linux.cmake) | Add `ZYNQMP_BECKHOFF_VARIANT` branch selecting the new demo + HAL | §7.8 |

### 2.3 Files deleted
None.

### 2.4 SOES core
Unchanged. Constraint **C1** honored — no edits to `soes/esc*.c` or `soes/ecat_slv.c`.

---

## 3. Change-to-Design Traceability

| Change | Requirement(s) | Design section | Notes |
|--------|----------------|----------------|-------|
| `ecat_options.h`: `USE_FOE=1`, `USE_EOE=1` | R2, R3 | §7.1 | FoE/EoE code paths in `ecat_slv.c` enabled |
| `ecat_options.h`: `MBXSIZE=MBXSIZEBOOT=1486`, SM2→`0x1C00`, SM3→`0x1D00` | R7 | §7.1, §8.2, §9 | Relocation prevents DPRAM overlap (DD3) |
| `utypes.h`: `Parameters.Value1/Value2` (U32) | R5 | §7.2 | Live storage for `0x8000:01/02` |
| `slave_objectlist.c`: `0x8000:01/02` `ATYPE_RW` | R5 | §7.3, §8.1 | Read **and** write via SDO |
| `slave_objectlist.c`: descriptive `name` on every object/entry | R6 | §7.3 | Drives SDO-Information responses |
| `slave_objectlist.c`: mandatory CoE objects + minimal PDO image | R4 | §7.3 | OP-reachable device |
| `main.c`: `EOE_config()`/`FOE_config()` before `ecat_slv_init()` | R2, R3 | §7.4, DD6 | Sequencing constraint honored |
| `main.c`: `foe_files[]` `write_only_in_boot=1`, `foe_write_firmware` | R2 | §7.4, §8.4 | FoE FW path, flash back-end stubbed (D2) |
| `main.c`: `eoe_cfg_t` callbacks | R3 | §7.4, §8.3 | TCP/IP bridge stubbed (D3/A2) |
| `slave.xml`: `<CoE SdoInfo="true"/>`, `<FoE/>`, `<EoE/>` | R2, R3, R4, R6 | §7.5 | Mailbox-protocol declaration |
| `slave.xml`: `<Sm DefaultSize="1486">`, `<BootStrap>0010CE05CE15CE05</BootStrap>` | R7 | §7.5, DD7 | 1486-byte mailbox + boot mailbox |
| `slave.xml`: `<Objects>` mirror `SDOobjects[]` incl. `0x8000` Value 1/2 | R5, R6 | §7.5 | ESI ↔ OD consistency (RK5) |
| `CMakeLists.txt`: `zynqmp_beckhoff_demo` target | R1 | §7.6 | Links against `soes` |
| `esc_hw.{c,h}`: address-offset HAL contract | R1 (enabler) | §7.7, D1 | SPI/ET1100 body stubbed |
| `cmake/Linux.cmake`: variant selection | R1 (enabler) | §7.8 | `-DZYNQMP_BECKHOFF_VARIANT=ON` |

---

## 4. Build & Static-Analysis Verification (Test T1)

**Toolchain available in this environment:** no native CMake on the build host; verification
performed with `gcc (Ubuntu 9.4.0)` via WSL, replicating the exact CMake include paths
(`-I. -Isoes -Isoes/include/sys/gcc -Iapplications/zynqmp_beckhoff_demo
-Isoes/hal/zynqmp-beckhoff`) and the project's strict warning flags from
[cmake/Linux.cmake](../../../cmake/Linux.cmake):
`-Wall -Wextra -Wconversion -Wno-unused-parameter -Werror`.

**Sources compiled & linked:** SOES core (`esc.c`, `esc_coe.c`, `esc_foe.c`, `esc_eoe.c`,
`esc_eep.c`, `ecat_slv.c`) + new HAL (`esc_hw.c`) + new demo (`main.c`,
`slave_objectlist.c`).

| Check | Result |
|-------|--------|
| Compiles with `-Werror` (no warnings) | **PASS** — all SOES core + HAL + demo TUs clean |
| Links to an executable | **PASS** — `zynqmp_beckhoff_demo` (66 920 bytes) |
| VS Code language-server diagnostics on new files | PASS (no errors) |

### 4.1 Build transcript
```text
$ gcc --version | head -1
gcc (Ubuntu 9.4.0-1ubuntu1~20.04.1) 9.4.0

# Mirror the CMake model: build the soes core + new HAL into a static library,
# then link the demo against it (add_library(soes ...) + target_link_libraries).
$ CF="-Wall -Wextra -Wconversion -Wno-unused-parameter -Werror \
      -I. -Isoes -Isoes/include/sys/gcc \
      -Iapplications/zynqmp_beckhoff_demo -Isoes/hal/zynqmp-beckhoff"

# 1) Compile SOES core + new HAL  -> object files
$ gcc $CF -c soes/esc.c soes/esc_coe.c soes/esc_foe.c soes/esc_eoe.c \
            soes/esc_eep.c soes/ecat_slv.c soes/hal/zynqmp-beckhoff/esc_hw.c
$ ar rcs libsoes.a esc.o esc_coe.o esc_foe.o esc_eoe.o esc_eep.o ecat_slv.o esc_hw.o

# 2) Compile the demo translation units
$ gcc $CF -c applications/zynqmp_beckhoff_demo/main.c \
            applications/zynqmp_beckhoff_demo/slave_objectlist.c

# 3) Link the demo against the static soes library
$ gcc main.o slave_objectlist.o -L. -lsoes -o zynqmp_beckhoff_demo
LINK EXIT: 0
$ ls -l zynqmp_beckhoff_demo
-rwxr-xr-x 1 user user 66920 Jun 25 09:01 zynqmp_beckhoff_demo
```

> **Note on `esc_eep.c`:** the `soes` library always archives `esc_eep.o`, but its
> `EEP_read`/`EEP_write` back-end is only supplied by EEPROM-emulation HALs
> (`xmc4`, `tiesc`). The LAN9252/Beckhoff-style HALs never call `EEP_init`/`EEP_process`,
> so the linker drops `esc_eep.o` as unreferenced — both in the CMake static-library
> build and in the transcript above. (A flat compile that force-includes every `.c`
> would spuriously demand those symbols; that is a build-method artifact, not a code
> defect, and does not occur in the canonical CMake build.)

> Note for WA03-qa: the canonical build is `cmake -DZYNQMP_BECKHOFF_VARIANT=ON` on a
> host/cross toolchain where `CMAKE_SYSTEM_NAME=Linux` triggers
> [cmake/Linux.cmake](../../../cmake/Linux.cmake). The gcc invocation above is a faithful
> stand-in for environments without CMake.

---

## 5. Coding-Standard & Lint Conformance

- All new C sources compile clean under `-Wall -Wextra -Wconversion -Wno-unused-parameter -Werror`.
- File layout, naming (`acNameXXXX`, `SDOXXXX`, `_objd`/`_objectlist`), and the
  `esc_cfg_t`/`foe_cfg_t`/`eoe_cfg_t` wiring follow the existing application templates
  (`linux_lan9252demo`, `rtl_slavedemo`, `rtl_lwip_eoe`).
- License header reproduced on new `.c`/`.h` files per project convention.
- Endianness handled exclusively by the stack (`htoes`/`etohs`) — no new endian code (C4).

---

## 6. Carried-Forward Dependencies & Open Questions

These are **not** defects; they are platform-integration items the Design Document flagged
as out of scope for this story. They are stubbed behind the specified interfaces and must be
resolved before hardware bring-up / release.

| ID | Item | Where stubbed |
|----|------|---------------|
| D1 | Concrete ET1100-over-SPI HAL body | [soes/hal/zynqmp-beckhoff/esc_hw.c](../../../soes/hal/zynqmp-beckhoff/esc_hw.c) |
| D2 | FoE firmware flash back-end | `foe_write_firmware()` in [main.c](../../../applications/zynqmp_beckhoff_demo/main.c) |
| D3 | EoE ↔ lwIP TCP/IP bridge | `appl_*` EoE callbacks in [main.c](../../../applications/zynqmp_beckhoff_demo/main.c) |
| Q1 | Exact ESC part / SPI PDI path | `user_arg="/spi0/et1100"`; ESI `ConfigData`/`ByteSize` flagged |
| Q3 | Real Vendor/Product/Serial | `0x1018` placeholders; ESI flagged |
| Q4 | FoE flash layout / password policy | `foe_files[]` (`max_data`, `filepass`) |
| Q5 | Keep minimal PDO image | Implemented as designed (minimal 1-byte I/O) |

---

## 7. Proposed Commit Message (for WA04-deploy)

```
feat(app): add zynqmp_beckhoff_demo SOES slave application (US-ZBD-01)

Add a new SOES sample application for a Xilinx Zynq UltraScale+ MPSoC host
coupled to a Beckhoff ESC (ET1100). The demo enables the CoE, FoE and EoE
mailbox protocols, exposes two RW SDO values (0x8000:01/02), advertises the
SDO-Information service for object-dictionary read-out, and uses a 1486-byte
mailbox with a relocated SM2/SM3 process-data map.

- applications/zynqmp_beckhoff_demo: ecat_options.h, utypes.h,
  slave_objectlist.c, main.c, slave.xml, CMakeLists.txt
- soes/hal/zynqmp-beckhoff: esc_hw.{c,h} address-offset HAL (SPI/ET1100
  body stubbed, dependency D1)
- cmake/Linux.cmake: add ZYNQMP_BECKHOFF_VARIANT demo/HAL selection

No SOES core changes. Platform deps (HAL SPI body, FoE flash back-end,
EoE TCP/IP bridge) are stubbed behind the interfaces specified in
DesignDoc_US-ZBD-01_20260625T0829.

Refs: US-ZBD-01, DesignDoc_US-ZBD-01_20260625T0829
```

**Staged, not committed.** Per the Git Commit & Push Policy, WA02-implement stages changes
only; WA04-deploy performs the source commit using the message above after QA approval.

---

## 8. Handoff to WA03-qa

- Verify build via `cmake -DZYNQMP_BECKHOFF_VARIANT=ON` (or the gcc stand-in in §4).
- Execute the Test & Verification Guidance in Design Document §12 (T1–T9).
- Cross-check ESI `<Objects>` against `SDOobjects[]` (RK5).
- Treat §6 items as known, design-sanctioned stubs — not code defects.

---

## 9. Document Sign-Off

| Field | Entry |
|-------|-------|
| **Signature / Initials** | ____________________________ |
| **Date** | ____________________________ |
| **Name / Title** | ____________________________ |
| **Decision** | ☐ Approved   ☐ Approved w/ comments   ☐ Rejected |
| **Comments** | ____________________________________________________ |

---
*Document ID: `VerificationPlan_US-ZBD-01_20260625T0930` · User Story: US-ZBD-01 · Generated by WA02-implement.*
