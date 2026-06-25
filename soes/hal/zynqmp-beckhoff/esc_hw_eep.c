/*
 * Licensed under the GNU General Public License version 2 with exceptions. See
 * LICENSE file in the project root for full license information
 */

/** \file
 * \brief
 * ESC hardware specific EEPROM emulation back-end for the Xilinx Zynq
 * UltraScale+ MPSoC / Beckhoff ESC demo (US-ZBD-02, Mode A).
 *
 * Serves the preconfigured SII image generated from slave.xml by
 * tools/gen_sii.py (and linked into the application as sii_eeprom[]) through the
 * SOES core EEPROM emulator (esc_eep.c, EEP_process). This lets the device run
 * from a baked-in EEPROM image instead of the platform's physical EEPROM.
 *
 * The image is a plain RAM working copy: writes (e.g. the Configured Station
 * Alias) update the RAM buffer only and are not persisted (Design Risk RK4),
 * which is sufficient for the demo. For a flash-backed, persistent emulation see
 * the soes/hal/rt-kernel-xmc4 reference.
 */

#include <string.h>
#include <stddef.h>
#include "cc.h"
#include "esc.h"
#include "esc_eep.h"
#include "esc_hw.h"

/* Preconfigured SII image (generated from slave.xml by tools/gen_sii.py and
 * linked into the application; see applications/zynqmp_beckhoff_demo/CMakeLists.txt).
 * Declared here directly rather than through the generated sii_eeprom.h so this
 * translation unit, which is compiled into the soes library, does not depend on a
 * header produced in the application's build directory. The symbols are resolved
 * at application link time. */
extern const uint8_t sii_eeprom[];
extern const size_t  sii_eeprom_size;

/* Working-image size; must be >= the generated SII content (Assumption A8). */
#define EEP_EMU_BYTES   2048u

static uint8_t eep_buf[EEP_EMU_BYTES];

/** Initialize EEPROM emulation: load the preconfigured SII into the working
 * buffer. Must run once at startup before the stack services EEPROM events.
 */
void EEP_init (void)
{
   size_t n = (sii_eeprom_size < sizeof(eep_buf)) ? sii_eeprom_size : sizeof(eep_buf);

   memset(eep_buf, 0xFF, sizeof(eep_buf));   /* erased-EEPROM default */
   memcpy(eep_buf, sii_eeprom, n);           /* load the preconfigured image */
}

/** EEPROM read function.
 *
 * @param[in]   addr     = EEPROM byte address
 * @param[out]  data     = pointer to buffer of output data
 * @param[in]   count    = number of bytes to read
 * @return 0 on OK, 1 on error
 */
int8_t EEP_read (uint32_t addr, uint8_t * data, uint16_t count)
{
   if (((size_t)addr + (size_t)count) > sizeof(eep_buf))
   {
      return 1;
   }
   memcpy(data, &eep_buf[addr], count);
   return 0;
}

/** EEPROM write function (RAM-only; not persisted, Design Risk RK4).
 *
 * @param[in]   addr     = EEPROM byte address
 * @param[in]   data     = pointer to buffer of input data
 * @param[in]   count    = number of bytes to write
 * @return 0 on OK, 1 on error
 */
int8_t EEP_write (uint32_t addr, uint8_t * data, uint16_t count)
{
   if (((size_t)addr + (size_t)count) > sizeof(eep_buf))
   {
      return 1;
   }
   memcpy(&eep_buf[addr], data, count);
   return 0;
}

/** ESC emulated EEPROM handler. Wired into esc_cfg_t.esc_hw_eep_handler and
 * called periodically by the SOES stack to run the core emulator state machine.
 */
void ESC_eep_handler (void)
{
   EEP_process();
}
