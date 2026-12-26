// The Pico SDK, cyw43 and lwIP as pico.c uses them, over this computer's sockets, 127.0.0.1 only (fake.c). For host.py.
#pragma once
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <strings.h>
typedef unsigned int uint;
typedef uint8_t u8_t; typedef uint16_t u16_t; typedef int8_t err_t;
typedef uint64_t absolute_time_t;
#define count_of(a) (sizeof(a) / sizeof *(a))
absolute_time_t get_absolute_time(void);
#define to_ms_since_boot(t) ((uint32_t)((t) / 1000))
#define time_us_32() ((uint32_t)get_absolute_time())
void sleep_ms(uint32_t ms);
#define busy_wait_us_32(us) ((void)(us))
#define stdio_init_all() ((void)0)

// pins, PIO and DMA
enum { GPIO_OUT = 1, GPIO_DRIVE_STRENGTH_2MA, GPIO_SLEW_RATE_SLOW, clk_sys, pio_pins, pio_pindirs, NUM_ADC_CHANNELS = 5 };
void gpio_put(uint pin, bool v);
void gpio_put_masked(uint32_t mask, uint32_t v);
#define gpio_get(p) true
#define gpio_init(p) ((void)(p))
#define gpio_set_dir(p, d) ((void)(p))
#define gpio_disable_pulls(p) ((void)(p))
#define gpio_set_drive_strength(p, s) ((void)(p))
#define gpio_set_slew_rate(p, s) ((void)(p))
#define clock_get_hz(c) 150000000u
typedef struct { uint32_t rxf[4], txf[4]; } pio_hw_t;
typedef pio_hw_t *PIO;
extern pio_hw_t fake_pio[2];
#define pio0 (&fake_pio[0])
#define pio1 (&fake_pio[1])
typedef int pio_sm_config, dma_channel_config;
#define pio_add_program(p, prog) 0u
#define PROGRAM(n) enum { n##_program }; static inline int n##_program_get_default_config(uint at) { return (int)at; }
PROGRAM(sniff) PROGRAM(answer) PROGRAM(pulses) PROGRAM(mirror) PROGRAM(low_width)
#define sm_config_set_in_pins(c, p) ((void)(p))
#define sm_config_set_jmp_pin(c, p) ((void)(p))
#define sm_config_set_set_pins(c, p, n) ((void)(p))
#define sm_config_set_clkdiv(c, d) ((void)(d))
#define pio_sm_init(p, sm, at, c) ((void)(c))
#define pio_encode_set(d, v) 0
#define pio_sm_exec(p, sm, i) ((void)(p))
#define pio_gpio_init(p, pin) ((void)(p))
void pio_sm_set_enabled(PIO p, uint sm, bool on);
#define pio_sm_is_rx_fifo_empty(p, sm) true
#define pio_sm_get(p, sm) 0u
#define pio_get_dreq(p, sm, tx) 0u
typedef struct { struct { uint32_t write_addr; } ch[16]; } dma_hw_t;
extern dma_hw_t *dma_hw;
int dma_claim_unused_channel(bool required);
#define dma_channel_get_default_config(c) 0
#define channel_config_set_read_increment(c, v) ((void)(c))
#define channel_config_set_write_increment(c, v) ((void)(c))
#define channel_config_set_ring(c, w, b) ((void)(c))
#define channel_config_set_dreq(c, d) ((void)(c))
#define dma_encode_endless_transfer_count() 0u
void dma_channel_configure(uint ch, const int *c, volatile void *to, const volatile void *from, uint32_t n, bool go);
#define adc_init() ((void)0)
#define adc_set_temp_sensor_enabled(v) ((void)0)
#define adc_select_input(n) ((void)0)
#define adc_read() 870u

// flash, watchdog, board
#define FLASH_PAGE_SIZE 256
#define FLASH_SECTOR_SIZE 4096
#define PICO_FLASH_SIZE_BYTES 4194304
extern uint8_t fake_flash[PICO_FLASH_SIZE_BYTES];
#define XIP_BASE ((uintptr_t)fake_flash)
void flash_range_erase(uint32_t at, size_t n);
void flash_range_program(uint32_t at, const uint8_t *d, size_t n);
#define save_and_disable_interrupts() 0u
#define restore_interrupts(i) ((void)(i))
#define watchdog_enable_caused_reboot() false
#define watchdog_enable(ms, p) ((void)0)
#define watchdog_update() ((void)0)
typedef struct { uint8_t id[8]; } pico_unique_board_id_t;
#define pico_get_unique_board_id(u) memcpy((u)->id, "\1\2\3\4\5\6\xAB\xCD", 8)

// lwIP
enum { ERR_OK = 0, ERR_MEM = -1, ERR_VAL = -6, ERR_ABRT = -13 };
typedef struct { uint32_t addr; } ip4_addr_t;
typedef ip4_addr_t ip_addr_t;
struct netif { ip4_addr_t ip, mask; };
struct pbuf { u16_t tot_len; uint8_t d[2048]; };
struct tcp_pcb; struct udp_pcb;
#define IPADDR4_INIT(a) {a}
#define IP_ANY_TYPE NULL
#define IPADDR_TYPE_V4 0
#define SOF_BROADCAST 1
#define PBUF_TRANSPORT 0
#define PBUF_RAM 0
#define TCP_WRITE_FLAG_COPY 1
#define ip4_addr_get_u32(a) ((a)->addr)
#define netif_ip4_addr(n) (&(n)->ip)
#define netif_ip4_netmask(n) (&(n)->mask)
#define ip_set_option(p, o) ((void)(p))
char *ip4addr_ntoa(const ip4_addr_t *a);
struct pbuf *pbuf_alloc(int layer, u16_t n, int type);
void pbuf_free(struct pbuf *p);
u16_t pbuf_copy_partial(const struct pbuf *p, void *to, u16_t n, u16_t at);
void pbuf_take(struct pbuf *p, const void *d, u16_t n);
typedef err_t (*recv_fn)(void *, struct tcp_pcb *, struct pbuf *, err_t);
typedef err_t (*sent_fn)(void *, struct tcp_pcb *, u16_t);
typedef err_t (*conn_fn)(void *, struct tcp_pcb *, err_t);
typedef void (*err_fn)(void *, err_t);
struct tcp_pcb { int fd; bool listening, connecting, used; ip_addr_t remote_ip; void *arg; recv_fn recv; sent_fn sent; conn_fn conn; err_fn err; u16_t unsent; };
struct tcp_pcb *tcp_new(void);
#define tcp_new_ip_type(t) tcp_new()
err_t tcp_bind(struct tcp_pcb *p, const ip_addr_t *a, u16_t port);
#define tcp_listen_with_backlog(p, n) tcp_listen_(p)
struct tcp_pcb *tcp_listen_(struct tcp_pcb *p);
#define tcp_arg(p, a) ((p)->arg = (a))
#define tcp_recv(p, f) ((p)->recv = (f))
#define tcp_sent(p, f) ((p)->sent = (f))
#define tcp_err(p, f) ((p)->err = (f))
#define tcp_accept(p, f) ((p)->conn = (f))
#define tcp_recved(p, n) ((void)(n))
#define tcp_nagle_disable(p) ((void)(p))
#define tcp_sndbuf(p) ((size_t)(2920 - (p)->unsent))
#define tcp_output(p) ((void)(p), ERR_OK)
err_t tcp_write(struct tcp_pcb *p, const void *d, u16_t n, u8_t flags);
err_t tcp_close(struct tcp_pcb *p);
void tcp_abort(struct tcp_pcb *p);
err_t tcp_connect(struct tcp_pcb *p, const ip_addr_t *a, u16_t port, conn_fn f);
typedef void (*udp_fn)(void *, struct udp_pcb *, struct pbuf *, const ip_addr_t *, u16_t);
struct udp_pcb *udp_new(void);
err_t udp_bind(struct udp_pcb *p, const ip_addr_t *a, u16_t port);
void udp_recv(struct udp_pcb *p, udp_fn f, void *arg);
err_t udp_sendto(struct udp_pcb *p, struct pbuf *b, const ip_addr_t *a, u16_t port);
#define SNTP_OPMODE_POLL 0
#define sntp_setoperatingmode(m) ((void)0)
#define sntp_setservername(n, s) ((void)0)
#define sntp_init() ((void)0)

// cyw43
enum { CYW43_ITF_STA, CYW43_LINK_UP = 3, CYW43_PERFORMANCE_PM, CYW43_AUTH_WPA2_AES_PSK, CYW43_AUTH_OPEN };
typedef struct { struct netif netif[2]; } cyw43_t;
extern cyw43_t cyw43_state;
#define CYW43_COUNTRY(a, b, r) 0
#define cyw43_arch_init_with_country(c) 0
#define cyw43_arch_enable_sta_mode() ((void)0)
#define cyw43_wifi_pm(s, m) ((void)0)
#define netif_set_hostname(n, h) ((void)(n))
#define cyw43_tcpip_link_status(s, i) CYW43_LINK_UP
#define cyw43_arch_wifi_connect_async(s, k, a) ((void)0)
void cyw43_arch_poll(void);
