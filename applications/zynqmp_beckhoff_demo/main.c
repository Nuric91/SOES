/*
 * Licensed under the GNU General Public License version 2 with exceptions. See
 * LICENSE file in the project root for full license information
 */

#include <stdio.h>
#include "ecat_slv.h"
#include "esc_foe.h"
#include "esc_eoe.h"
#include "esc_hw.h"
#include "utypes.h"

#ifndef NELEMENTS
#define NELEMENTS(x) (sizeof(x)/sizeof((x)[0]))
#endif

/* Application variables */
_Objects Obj;

/* ---- Process-data callbacks ---- */
void cb_get_inputs (void)
{
   /* Obj.Inputs.Status = <read local input>; */
}

void cb_set_outputs (void)
{
   /* <drive local output> = Obj.Outputs.Control; */
}

/* ---- EoE re-init on INIT (mirrors rtl_lwip_eoe) ---- */
static void cb_state_change (uint8_t * as, uint8_t * an)
{
   if ((*as == INIT_TO_PREOP) && (*an == ESCinit))
   {
      EOE_init();
   }
}

/* ---- FoE (R2): one firmware file, writable only in BOOT ---- */
#define FOE_BUFFER_SIZE   1024u
static uint8_t foe_buffer[FOE_BUFFER_SIZE];

static uint32_t foe_write_firmware (foe_file_cfg_t * self, uint8_t * data, size_t length)
{
   /* DEPENDENCY D2: program 'length' bytes of 'data' to
      self->dest_start_address + self->address_offset on the ZynqMP flash.
      Return 0 on success, non-zero abort code on failure. */
   (void)self;
   (void)data;
   (void)length;
   return 0;
}

static foe_file_cfg_t foe_files[] = {
   {
      .name               = "firmware.bin",
      .max_data           = 0x00100000u,   /* 1 MiB cap (confirm) */
      .dest_start_address = 0u,
      .address_offset     = 0u,
      .filepass           = 0u,
      .write_only_in_boot = 1u,
      .write_function     = foe_write_firmware,
   },
};
static foe_cfg_t foe_config = {
   .fbuffer     = foe_buffer,
   .buffer_size = FOE_BUFFER_SIZE,
   .n_files     = NELEMENTS(foe_files),
   .files       = foe_files,
};

/* ---- EoE (R3): callbacks bridge to the platform TCP/IP stack (lwIP, A2) ---- */
static void appl_get_buffer (eoe_pbuf_t * ebuf);            /* alloc rx buffer  */
static void appl_free_buffer (eoe_pbuf_t * ebuf);           /* free buffer      */
static int  appl_load_eth_settings (void);                  /* publish local IP */
static int  appl_store_ethernet_settings (void);            /* apply master IP  */
static void appl_handle_recv_buffer (uint8_t port, eoe_pbuf_t * ebuf); /* -> stack */
static int  appl_fetch_send_buffer (uint8_t port, eoe_pbuf_t * ebuf);  /* stack ->  */
static void appl_fragment_sent (void);                      /* pump tx          */

static eoe_cfg_t eoe_config = {
   .get_buffer              = appl_get_buffer,
   .free_buffer             = appl_free_buffer,
   .load_eth_settings       = appl_load_eth_settings,
   .store_ethernet_settings = appl_store_ethernet_settings,
   .handle_recv_buffer      = appl_handle_recv_buffer,
   .fetch_send_buffer       = appl_fetch_send_buffer,
   .fragment_sent_event     = appl_fragment_sent,
};

/* ---- EoE callback bodies ----
 * DEPENDENCY D3 (Assumption A2): bridge these callbacks to the ZynqMP TCP/IP
 * stack (lwIP). The bodies below are self-contained stubs that honor the
 * eoe_cfg_t contract (Design §8.3) without a concrete stack, so the demo can be
 * built and linted independently of the platform integration (Risk RK1).
 */
#define EOE_RX_BUFFER_SIZE   1536u
static uint8_t eoe_rx_buffer[EOE_RX_BUFFER_SIZE];

/* Allocate a frame buffer for a received EoE frame. */
static void appl_get_buffer (eoe_pbuf_t * ebuf)
{
   /* D3: allocate from the TCP/IP stack pool. Stub hands out one static buffer. */
   ebuf->pbuf    = NULL;
   ebuf->payload = eoe_rx_buffer;
   ebuf->len     = EOE_RX_BUFFER_SIZE;
}

/* Release a previously allocated frame buffer. */
static void appl_free_buffer (eoe_pbuf_t * ebuf)
{
   /* D3: return the buffer to the TCP/IP stack pool. */
   ebuf->pbuf    = NULL;
   ebuf->payload = NULL;
   ebuf->len     = 0;
}

/* Publish local IP/DNS to the master. */
static int appl_load_eth_settings (void)
{
   /* D3: publish local IP/DNS to the master via EOE_ecat_set_*. */
   return 0;
}

/* Apply master-provided IP settings to the local TCP/IP stack. */
static int appl_store_ethernet_settings (void)
{
   uint32_t ip = 0;
   uint32_t subnet = 0;
   uint32_t gateway = 0;

   /* D3: apply the master-provided settings to the platform TCP/IP stack. */
   (void)EOE_ecat_get_ip (0, &ip);
   (void)EOE_ecat_get_subnet (0, &subnet);
   (void)EOE_ecat_get_gateway (0, &gateway);
   return 0;
}

/* Hand a reassembled Ethernet frame to the TCP/IP stack. */
static void appl_handle_recv_buffer (uint8_t port, eoe_pbuf_t * ebuf)
{
   /* D3: pass the frame to the TCP/IP stack (e.g. netif->input). */
   (void)port;
   (void)ebuf;
}

/* Provide the next outbound Ethernet frame, or -1 if none queued. */
static int appl_fetch_send_buffer (uint8_t port, eoe_pbuf_t * ebuf)
{
   /* D3: fetch the next outbound frame from the TCP/IP stack. */
   (void)port;
   ebuf->pbuf    = NULL;
   ebuf->payload = NULL;
   ebuf->len     = 0;
   return -1;
}

/* Pump another stack cycle if more fragments are queued. */
static void appl_fragment_sent (void)
{
   /* D3: trigger a stack cycle when more fragments remain to be sent. */
}

int main (void)
{
   static esc_cfg_t config = {
      .user_arg                = "/spi0/et1100",   /* A1: ET1100 over PS-SPI */
      .use_interrupt           = 0,
      .watchdog_cnt            = 150,
      .set_defaults_hook       = NULL,
      .pre_state_change_hook   = NULL,
      .post_state_change_hook  = cb_state_change,
      .application_hook        = NULL,
      .safeoutput_override     = NULL,
      .pre_object_download_hook  = NULL,
      .post_object_download_hook = NULL,
      .pre_object_upload_hook    = NULL,
      .post_object_upload_hook   = NULL,
      .rxpdo_override          = NULL,
      .txpdo_override          = NULL,
      .esc_hw_interrupt_enable = NULL,
      .esc_hw_interrupt_disable= NULL,
#if defined(ZBD_SII_EMULATION)
      .esc_hw_eep_handler      = ESC_eep_handler,  /* serve preconfigured SII (US-ZBD-02, Mode A) */
#else
      .esc_hw_eep_handler      = NULL,
#endif
      .esc_check_dc_handler    = NULL,
      .get_device_id           = NULL,
   };

   EOE_config(&eoe_config);   /* before init (R3) */
   FOE_config(&foe_config);   /* before init (R2) */

#if defined(ZBD_SII_EMULATION)
   EEP_init();   /* load the preconfigured SII into the emulation buffer (Mode A) */
#endif

   ecat_slv_init(&config);
   while (1)
   {
      ecat_slv();
   }
   return 0;
}
