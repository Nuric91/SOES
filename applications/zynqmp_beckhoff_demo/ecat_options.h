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
