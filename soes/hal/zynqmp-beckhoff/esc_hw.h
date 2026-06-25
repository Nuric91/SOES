/*
 * Licensed under the GNU General Public License version 2 with exceptions. See
 * LICENSE file in the project root for full license information
 */

/** \file
 * \brief
 * ESC hardware layer interface for the Xilinx Zynq UltraScale+ MPSoC host
 * coupled to a Beckhoff EtherCAT Slave Controller (ET1100) over the PS-SPI PDI.
 *
 * DEPENDENCY D1 (Design §7.7): this header fixes the HAL contract. The mandatory
 * address-offset access functions (ESC_read / ESC_write / ESC_init / ESC_reset)
 * are declared by the SOES core in esc.h. The optional interrupt hooks below are
 * declared here following the SOES HAL convention; this demo runs in polling
 * mode (use_interrupt = 0) so they are not wired into esc_cfg_t.
 */

#ifndef __esc_hw__
#define __esc_hw__

#include <cc.h>

void ESC_interrupt_enable (uint32_t mask);
void ESC_interrupt_disable (uint32_t mask);

/* Preconfigured-SII EEPROM emulation back-end (US-ZBD-02, Mode A). Defined in
 * soes/hal/zynqmp-beckhoff/esc_hw_eep.c. EEP_init loads the generated SII image
 * into the working buffer at startup; ESC_eep_handler is wired into
 * esc_cfg_t.esc_hw_eep_handler so the SOES core EEPROM emulator runs it. */
void EEP_init (void);
void ESC_eep_handler (void);

#endif /* __esc_hw__ */
