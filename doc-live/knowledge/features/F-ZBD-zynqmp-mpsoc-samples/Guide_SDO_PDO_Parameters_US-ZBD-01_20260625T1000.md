# SDO &amp; PDO Parameter Adaptation Guide — `zynqmp_beckhoff_demo`

> **Document type:** Knowledge / Developer Guide (living document)
> **Feature:** F-ZBD — SOES sample applications for Xilinx Zynq UltraScale+ MPSoC targets
> **User Story:** US-ZBD-01 — ZynqMP + Beckhoff ESC EtherCAT slave demo
> **Scope:** `applications/zynqmp_beckhoff_demo`
> **Timestamp (UTC):** 2026-06-25T10:00
> **Status:** Current

---

## 1. Purpose

This guide collects the repeatable, adaptable steps for **adding and removing SDO
parameters and PDO parameters** in the `zynqmp_beckhoff_demo` SOES application. It is the
single reference for anyone extending the object dictionary of this demo (and, by analogy,
any other SOES application that follows the same `slave_objectlist.c` / `utypes.h` pattern).

Use it whenever you need to:

- Add or remove a configuration value exposed over SDO (the `0x8000` "Parameters" record).
- Add or remove a process-data item exchanged cyclically over a PDO (inputs `0x6000` /
  outputs `0x7000`).
- Add or remove a whole PDO and its Sync-Manager assignment.

---

## 2. Source files you will touch

| File | Role in the object dictionary |
|------|-------------------------------|
| [slave_objectlist.c](../../../../applications/zynqmp_beckhoff_demo/slave_objectlist.c) | The CoE object dictionary — all SDO and PDO objects, entries, names, defaults. |
| [utypes.h](../../../../applications/zynqmp_beckhoff_demo/utypes.h) | C `struct _Objects Obj` — the live variables that dictionary entries point at. |
| [ecat_options.h](../../../../applications/zynqmp_beckhoff_demo/ecat_options.h) | Mailbox/SM layout and PDO size & mapping-count limits. |
| [main.c](../../../../applications/zynqmp_beckhoff_demo/main.c) | `cb_get_inputs` / `cb_set_outputs` — where PDO variables are produced/consumed. |
| [slave.xml](../../../../applications/zynqmp_beckhoff_demo/slave.xml) | ESI (EtherCAT Slave Information) — **must mirror** the C dictionary. |
| [esc_coe.h](../../../../soes/esc_coe.h) | Definitions of `_objd`, `_objectlist`, `DTYPE_*`, `ATYPE_*`, `OTYPE_*`. |

> **Golden rule:** the C object dictionary, the ESI XML, and the programmed EEPROM SII must
> always describe the *same* objects. A mismatch makes the master reject the slave or report
> a PDO configuration error.

---

## 3. The data model

### 3.1 The two core structures

Every dictionary entry is an `_objd` row; every object is registered in `_objectlist`
(both from [esc_coe.h](../../../../soes/esc_coe.h)):

```c
typedef struct {
   uint16_t    subindex;   /* sub-index of this entry                       */
   uint16_t    datatype;   /* DTYPE_* (UNSIGNED8/16/32, VISIBLE_STRING, …)  */
   uint16_t    bitlength;  /* size of this entry in bits                    */
   uint16_t    flags;      /* ATYPE_* access flags (RO / RW / RXPDO / …)    */
   const char *name;       /* human-readable name (drives SDO-Information)  */
   uint32_t    value;      /* default/constant value (used when data==NULL) */
   void       *data;       /* pointer to the live variable, or NULL         */
} _objd;

typedef struct {
   uint16_t       index;     /* object index, e.g. 0x8000                   */
   uint16_t       objtype;   /* OTYPE_VAR / OTYPE_ARRAY / OTYPE_RECORD      */
   uint8_t        maxsub;    /* highest sub-index present                   */
   uint8_t        pad1;
   const char    *name;
   const _objd   *objdesc;   /* the _objd[] array for this object           */
} _objectlist;
```

Key behaviours:

- If `data != NULL`, the entry reads/writes the **live variable** in `Obj`. If `data == NULL`,
  the constant in `value` is served (used for `Max SubIndex`, identity, mapping words, …).
- `maxsub` in the `_objectlist` row **and** the default value of sub-index `0x00` must both
  equal the highest sub-index actually present. Keep sub-indices **contiguous**.

### 3.2 Index ranges used in this demo

| Index | `OTYPE` | Role | Backing |
|-------|---------|------|---------|
| `0x8000` | RECORD | **SDO configuration parameters** (RW) | `Obj.Parameters` |
| `0x6000` | RECORD | TxPDO data — *Inputs* (slave → master) | `Obj.Inputs` |
| `0x7000` | RECORD | RxPDO data — *Outputs* (master → slave) | `Obj.Outputs` |
| `0x1A00` | RECORD | TxPDO **mapping** (which entries the TxPDO carries) | constants |
| `0x1600` | RECORD | RxPDO **mapping** | constants |
| `0x1C13` | ARRAY | SM3 PDO **assignment** (lists active TxPDOs) | constants |
| `0x1C12` | ARRAY | SM2 PDO **assignment** (lists active RxPDOs) | constants |
| `0x1C00` | ARRAY | Sync-Manager communication types | constants |

### 3.3 How the PDO objects relate

A single PDO item is described in **three layers**. To put one variable on the wire, all
three must agree:

```mermaid
graph LR
    subgraph TxPDO["TxPDO chain (Inputs, slave → master)"]
        V1["Obj.Inputs.Status<br/>(variable in utypes.h)"]
        D1["0x6000:01<br/>data object → &amp;Obj.Inputs.Status"]
        M1["0x1A00:01 = 0x60000108<br/>mapping word"]
        A1["0x1C13:01 = 0x1A00<br/>SM3 assignment"]
        S1["SM3 @ 0x1D00<br/>(Inputs)"]
        V1 --> D1 --> M1 --> A1 --> S1
    end
```

The same chain exists for RxPDO: `Obj.Outputs.Control` → `0x7000:01` → `0x1600:01 =
0x70000108` → `0x1C12:01 = 0x1600` → SM2 @ `0x1C00`.

### 3.4 The mapping word format

Each mapping entry (`0x1600` / `0x1A00`) is a 32-bit word **`0xIIIISSLL`**:

```
value = (index << 16) | (subindex << 8) | bitlength
```

| Example word | Index | Sub | Bits | Meaning |
|--------------|-------|-----|------|---------|
| `0x70000108` | `0x7000` | `0x01` | `0x08` (8) | map `0x7000:01`, 8 bits → RxPDO |
| `0x60000108` | `0x6000` | `0x01` | `0x08` (8) | map `0x6000:01`, 8 bits → TxPDO |
| `0x60000210` | `0x6000` | `0x02` | `0x10` (16) | map `0x6000:02`, 16 bits |

### 3.5 Useful `DTYPE_` / `ATYPE_` values

| `DTYPE_` | Bits | | `ATYPE_` | Meaning |
|----------|------|---|----------|---------|
| `DTYPE_UNSIGNED8` | 8 | | `ATYPE_RO` | read-only in all states |
| `DTYPE_UNSIGNED16` | 16 | | `ATYPE_RW` | read/write in all states |
| `DTYPE_UNSIGNED32` | 32 | | `ATYPE_RWpre` | RW in Pre-OP, RO otherwise |
| `DTYPE_INTEGER16/32` | 16/32 | | `ATYPE_RXPDO` | entry is RxPDO-mappable |
| `DTYPE_REAL32` | 32 | | `ATYPE_TXPDO` | entry is TxPDO-mappable |
| `DTYPE_VISIBLE_STRING` | per-char | | `ATYPE_SETTING` | flagged as a setting/backup |

---

## 4. Add / remove an **SDO parameter** (`0x8000` record)

The `0x8000` "Parameters" record currently holds two RW values (`0x8000:01 Value 1`,
`0x8000:02 Value 2`). Adding a third value, `0x8000:03 "Value 3"`, is the template.

### 4.1 Add an SDO parameter — step by step

**Step 1 — backing variable** in [utypes.h](../../../../applications/zynqmp_beckhoff_demo/utypes.h):

```c
struct
{
   uint32_t Value1;   /* 0x8000:01 */
   uint32_t Value2;   /* 0x8000:02 */
   uint32_t Value3;   /* 0x8000:03  <-- new */
} Parameters;
```

**Step 2 — name string** in [slave_objectlist.c](../../../../applications/zynqmp_beckhoff_demo/slave_objectlist.c)
(near the other `acName8000_*`):

```c
static const char acName8000_03[] = "Value 3";
```

**Step 3 — entry row + bump sub-0 default** in `SDO8000[]`:

```c
const _objd SDO8000[] = {
  {0x00, DTYPE_UNSIGNED8,  8,  ATYPE_RO, acName8000_00, 3, NULL},                  /* was 2 */
  {0x01, DTYPE_UNSIGNED32, 32, ATYPE_RW, acName8000_01, 0, &Obj.Parameters.Value1},
  {0x02, DTYPE_UNSIGNED32, 32, ATYPE_RW, acName8000_02, 0, &Obj.Parameters.Value2},
  {0x03, DTYPE_UNSIGNED32, 32, ATYPE_RW, acName8000_03, 0, &Obj.Parameters.Value3}, /* new */
};
```

**Step 4 — bump `maxsub`** in the `SDOobjects[]` registration row:

```c
{0x8000, OTYPE_RECORD, 3, 0, acName8000, SDO8000},   /* maxsub 2 -> 3 */
```

**Step 5 — mirror in the ESI** [slave.xml](../../../../applications/zynqmp_beckhoff_demo/slave.xml):
1. In `DataTypes`, add a `<SubItem>` for sub-index 3 to `DT8000` and increase its `<BitSize>`
   (each `UDINT` adds 32 bits; also add 16 bits of sub-0/padding accounting consistent with
   the existing layout, i.e. follow the `BitOffs` progression already in the file).
2. In `Objects`, add a matching `<SubItem>` under the `#x8000` object `<Info>`.
3. Bump the `Max SubIndex` `<DefaultValue>` from `2` to `3`.

**Step 6 — rebuild** (see §7) and regenerate the SII if the object set changed.

### 4.2 Remove an SDO parameter

Reverse §4.1, keeping sub-indices contiguous:

1. Delete the `_objd` row and its `acName8000_03` string from `SDO8000[]`.
2. Decrement the sub-0 default (`3 → 2`) and the `SDOobjects[]` `maxsub` (`3 → 2`).
3. Remove the `Value3` member from the `Parameters` struct in `utypes.h`.
4. Remove the corresponding `<SubItem>` from both the `DT8000` datatype and the `#x8000`
   object in `slave.xml`, lower `DT8000` `<BitSize>`, and lower the `Max SubIndex` default.
5. Rebuild and regenerate the SII.

> **Adding a brand-new SDO object** (a different index, not just a sub-index) follows the same
> pattern: create a new `SDOxxxx[]` array, add a `static const char` name per entry, add one
> `_objectlist` row in `SDOobjects[]` (kept in ascending index order), and add the matching
> `<DataType>` + `<Object>` to the ESI.

---

## 5. Add / remove a **PDO parameter** (cyclic process data)

A PDO item needs the **three-layer** change from §3.3 plus a check of the size limits in
[ecat_options.h](../../../../applications/zynqmp_beckhoff_demo/ecat_options.h). Worked example:
add a 16-bit `Status2` input to the **TxPDO** (`Inputs`, slave → master).

### 5.1 Add a TxPDO entry (input) — step by step

**Step 1 — backing variable** in [utypes.h](../../../../applications/zynqmp_beckhoff_demo/utypes.h):

```c
struct { uint8_t Status; uint16_t Status2; } Inputs;   /* +Status2 */
```

**Step 2 — data object `0x6000`** in [slave_objectlist.c](../../../../applications/zynqmp_beckhoff_demo/slave_objectlist.c):

```c
static const char acName6000_02[] = "Status2";

const _objd SDO6000[] = {
  {0x00, DTYPE_UNSIGNED8,  8,  ATYPE_RO, acName6000_00, 2, NULL},                /* was 1 */
  {0x01, DTYPE_UNSIGNED8,  8,  ATYPE_RO, acName6000_01, 0, &Obj.Inputs.Status},
  {0x02, DTYPE_UNSIGNED16, 16, ATYPE_RO, acName6000_02, 0, &Obj.Inputs.Status2}, /* new */
};
/* SDOobjects[]: {0x6000, OTYPE_RECORD, 2, 0, acName6000, SDO6000}  (maxsub 1 -> 2) */
```

**Step 3 — mapping object `0x1A00`** (the TxPDO that SM3 carries). The mapping word for
`0x6000:02`, 16-bit is `(0x6000<<16)|(0x02<<8)|0x10 = 0x60000210`:

```c
static const char acName1A00_02[] = "Status2";

const _objd SDO1A00[] = {
  {0x00, DTYPE_UNSIGNED8,  8,  ATYPE_RO, acName1A00_00, 2, NULL},                /* was 1 */
  {0x01, DTYPE_UNSIGNED32, 32, ATYPE_RO, acName1A00_01, 0x60000108, NULL},       /* 0x6000:01, 8b */
  {0x02, DTYPE_UNSIGNED32, 32, ATYPE_RO, acName1A00_02, 0x60000210, NULL},       /* 0x6000:02, 16b */
};
/* SDOobjects[]: {0x1A00, OTYPE_RECORD, 2, 0, acName1A00, SDO1A00}  (maxsub 1 -> 2) */
```

> The SM3 **assignment** (`0x1C13`) stays unchanged — it still assigns the single PDO `0x1A00`.
> You only edit `0x1C13` when adding/removing a *whole* PDO (see §5.4).

**Step 4 — size & mapping limits** in [ecat_options.h](../../../../applications/zynqmp_beckhoff_demo/ecat_options.h):

```c
#define MAX_TXPDO_SIZE   128   /* now 8+16 = 24 bits = 3 bytes — still fits */
#define MAX_MAPPINGS_SM3 2     /* was 1 — two mapping entries now */
```

`MAX_*PDO_SIZE` is in **bytes**; `MAX_MAPPINGS_SM*` is the number of mapping entries.

**Step 5 — produce the value** in [main.c](../../../../applications/zynqmp_beckhoff_demo/main.c):

```c
void cb_get_inputs (void)
{
   Obj.Inputs.Status  = read_status();
   Obj.Inputs.Status2 = read_status2();   /* new */
}
```

**Step 6 — mirror in the ESI** [slave.xml](../../../../applications/zynqmp_beckhoff_demo/slave.xml):
1. Extend the `DT6000` and `DT1A00` datatypes (new `<SubItem>`, bump `<BitSize>`).
2. Extend the `#x6000` and `#x1A00` objects (new `<SubItem>` + `Max SubIndex` default).
3. Add an `<Entry>` to the `<TxPdo>` block:

```xml
<Entry>
  <Index>#x6000</Index>
  <SubIndex>#x2</SubIndex>
  <BitLen>16</BitLen>
  <Name>Status2</Name>
  <DataType>UINT</DataType>
</Entry>
```

4. If the total TxPDO image size in bytes changed, keep the SM/FMMU sizing consistent.

**Step 7 — rebuild and regenerate the SII** (§7).

### 5.2 Add an RxPDO entry (output)

Identical to §5.1 but on the **output** chain:

| TxPDO (input) | → use instead → | RxPDO (output) |
|---------------|-----------------|----------------|
| `Obj.Inputs` | | `Obj.Outputs` |
| data `0x6000` | | data `0x7000` |
| mapping `0x1A00` | | mapping `0x1600` |
| assignment `0x1C13` (SM3) | | assignment `0x1C12` (SM2) |
| `MAX_TXPDO_SIZE` / `MAX_MAPPINGS_SM3` | | `MAX_RXPDO_SIZE` / `MAX_MAPPINGS_SM2` |
| `cb_get_inputs` | | `cb_set_outputs` |
| `<TxPdo>` block | | `<RxPdo>` block |

Consume the new output in `cb_set_outputs`, e.g. `drive_output(Obj.Outputs.Control2);`.

### 5.3 Remove a PDO entry

Reverse the procedure, keeping sub-indices contiguous and **every counter** in step:

1. Remove the mapping `_objd` row (`0x1A00`/`0x1600`) and lower its sub-0 default + `maxsub`.
2. Remove the data `_objd` row (`0x6000`/`0x7000`) and lower its sub-0 default + `maxsub`.
3. Remove the variable from `Obj.Inputs`/`Obj.Outputs` and stop reading/writing it in the callback.
4. Lower `MAX_MAPPINGS_SM*` (and `MAX_*PDO_SIZE` if you want a tighter bound).
5. Remove the `<Entry>` from the `<TxPdo>`/`<RxPdo>` block and the matching ESI datatype/object items.
6. Rebuild and regenerate the SII.

### 5.4 Add or remove a *whole* PDO

To add a second TxPDO `0x1A01` (rather than another entry in `0x1A00`):

1. Create a new mapping object `SDO1A01[]` (sub-0 + its mapping entries) and register it in
   `SDOobjects[]` in ascending index order.
2. Extend the SM3 assignment `0x1C13`: add `{0x02, DTYPE_UNSIGNED16, 16, ATYPE_RO,
   acName1C13_02, 0x1A01, NULL}`, bump its sub-0 default and `maxsub` to 2, and raise
   `MAX_MAPPINGS_SM3` if needed.
3. Declare the extra `<TxPdo>` (with its own `<Index>#x1A01</Index>` and entries) in the ESI,
   plus the new mapping `<Object>`/`<DataType>`.
4. Rebuild + regenerate SII. Removing a whole PDO is the exact reverse.

---

## 6. Consistency checklist (do not skip)

Run through this after **every** add/remove:

- [ ] Sub-indices in each `_objd[]` are **contiguous** from `0x01`.
- [ ] Sub-index `0x00` default value == highest sub-index, **and** equals `maxsub` in `SDOobjects[]`.
- [ ] Every PDO mapping word uses the `0xIIIISSLL` format and matches a real data entry's
      index/sub/bit-length.
- [ ] Mapped bytes per direction ≤ `MAX_RXPDO_SIZE` / `MAX_TXPDO_SIZE`.
- [ ] Mapping-entry count per SM ≤ `MAX_MAPPINGS_SM2` / `MAX_MAPPINGS_SM3`.
- [ ] New PDO variables are produced in `cb_get_inputs` / consumed in `cb_set_outputs`.
- [ ] [slave.xml](../../../../applications/zynqmp_beckhoff_demo/slave.xml) `DataTypes`, `Objects`,
      and `RxPdo`/`TxPdo` blocks all updated to match the C dictionary.
- [ ] EEPROM **SII regenerated** from the updated ESI and programmed to the device
      (the in-XML `<Eeprom><ConfigData>`/`<ByteSize>` are still placeholders flagged for the
      confirmed ET1100 SPI PDI — see the comment block at the top of `slave.xml`).
- [ ] Project rebuilt clean (§7).

---

## 7. Build &amp; regenerate

After editing, rebuild the demo via its CMake target
([applications/zynqmp_beckhoff_demo/CMakeLists.txt](../../../../applications/zynqmp_beckhoff_demo/CMakeLists.txt)).
Reference build flags used for verification are recorded in the Verification Plan
([doc/implement/US-ZBD-01/VerificationPlan_US-ZBD-01_20260625T0930.md](../../../../doc/implement/US-ZBD-01/VerificationPlan_US-ZBD-01_20260625T0930.md)):
`gcc` static-library model with `-Wall -Wextra -Wconversion -Wno-unused-parameter -Werror`.

Whenever the object set, PDO mapping, or SM layout changes, **regenerate the EEPROM SII**
from the updated ESI ([slave.xml](../../../../applications/zynqmp_beckhoff_demo/slave.xml)) with
your ESI/SII tool (e.g. the TwinCAT EEPROM writer or `siitool`) and reprogram the device,
otherwise the master will detect an object-dictionary / PDO mismatch.

---

## 8. Quick-reference cheat sheet

| Task | C edits | `ecat_options.h` | ESI edits |
|------|---------|------------------|-----------|
| **Add SDO value** | `Obj.Parameters.*` member; `0x8000` row + sub-0 + `maxsub`; name string | — | `DT8000` + `#x8000` SubItem; `Max SubIndex` |
| **Remove SDO value** | reverse of above (keep contiguous) | — | reverse of above |
| **Add TxPDO entry** | `Obj.Inputs.*`; `0x6000` row; `0x1A00` mapping word; both sub-0/`maxsub`; `cb_get_inputs` | `MAX_TXPDO_SIZE`, `MAX_MAPPINGS_SM3` | `DT6000`/`DT1A00`; `#x6000`/`#x1A00`; `<TxPdo><Entry>` |
| **Add RxPDO entry** | `Obj.Outputs.*`; `0x7000` row; `0x1600` mapping word; both sub-0/`maxsub`; `cb_set_outputs` | `MAX_RXPDO_SIZE`, `MAX_MAPPINGS_SM2` | `DT7000`/`DT1600`; `#x7000`/`#x1600`; `<RxPdo><Entry>` |
| **Add whole PDO** | new `0x1A01`/`0x1601` mapping object; extend `0x1C13`/`0x1C12` assignment | raise `MAX_MAPPINGS_SM*` | new `<TxPdo>`/`<RxPdo>` + mapping object |

**Mapping word:** `value = (index << 16) | (subindex << 8) | bitlength` → `0xIIIISSLL`.

---

## 9. Related documents

- Design Document: [doc/design/US-ZBD-01/DesignDoc_US-ZBD-01_20260625T0829.md](../../../../doc/design/US-ZBD-01/DesignDoc_US-ZBD-01_20260625T0829.md)
- Verification Plan: [doc/implement/US-ZBD-01/VerificationPlan_US-ZBD-01_20260625T0930.md](../../../../doc/implement/US-ZBD-01/VerificationPlan_US-ZBD-01_20260625T0930.md)

---

## Document Sign-off

| Field | Value |
|-------|-------|
| **Signature / Initials** | __________________________ |
| **Date** | __________________________ |
| **Name / Title** | __________________________ |

*Authored by WA05-knowledge for feature F-ZBD (US-ZBD-01). This is a living document; update
it with a new timestamp and archive the previous version when the object-dictionary pattern
changes.*
