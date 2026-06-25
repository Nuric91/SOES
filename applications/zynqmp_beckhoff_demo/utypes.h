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
