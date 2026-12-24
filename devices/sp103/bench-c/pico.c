// The SP103 bridge in C on the Pico 2 W: pins, network and turns. What anything means is core.c's. README.md says what of
// the MicroPython program is not here.
//
// SAFETY, as in firmware/sniffer.py, busy.py, ir.py and panel.py: GP2..GP12, GP0, GP1, GP14 and GP15 carry the amp's 5 V
// lines. None is ever driven to 1: where a line is pulled, its output value stays 0 and only the direction changes, at 2 mA.
#define _GNU_SOURCE                     // memmem
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "core.h"
#include "hardware/adc.h"
#include "hardware/clocks.h"
#include "hardware/dma.h"
#include "hardware/flash.h"
#include "hardware/pio.h"
#include "hardware/sync.h"
#include "hardware/watchdog.h"
#include "lwip/apps/sntp.h"
#include "lwip/tcp.h"
#include "lwip/udp.h"
#include "page.h"
#include "pico/cyw43_arch.h"
#include "pico/stdlib.h"
#include "pico/unique_id.h"
#include "pins.pio.h"

enum { E_PIN = 2, RW_PIN = 4, D7_PIN = 12, IR_PIN = 15, KNOB_PIN = 14, SCAN_PIN = 0, READ_PIN = 1, LCD_RS = 16, LCD_E = 17, LCD_D4 = 18 };
enum { RING_BITS = 14, RING_WORDS = (1 << RING_BITS) / 4 };
#define VERSION "c-bench"

static uint32_t now_ms(void) { return to_ms_since_boot(get_absolute_time()); }
static int32_t since(uint32_t at) { return (int32_t)(now_ms() - at); }

static Bus bus;
static Amp amp;
static Names names;
static Vu vu;
static Info info;
static Source source;
static BusLog blog;
static char my_name[16];
static uint32_t changes;                // web.py's Publisher.version
static uint32_t busy_high;
static bool answered;

// ---- the display (lcd1602.py)
static uint8_t shown[2][COLS], shown_glyphs[64];
static bool shown_valid[2], glyphs_valid, shown_on = true;

static void lcd_nibble(uint v) {
    gpio_put_masked(0xFu << LCD_D4, v << LCD_D4);
    gpio_put(LCD_E, 1); busy_wait_us_32(1);
    gpio_put(LCD_E, 0); busy_wait_us_32(1);
}
static void lcd_byte(uint8_t b, bool rs) { gpio_put(LCD_RS, rs); lcd_nibble(b >> 4); lcd_nibble(b & 15); busy_wait_us_32(50); }
static void lcd_cmd(uint8_t b) { lcd_byte(b, 0); if (b == 1 || b == 2) busy_wait_us_32(2000); }
static void lcd_resync(void) {
    static const uint16_t WAIT[] = {4500, 150, 150};
    gpio_put(LCD_RS, 0);
    for (int i = 0; i < 3; i++) { lcd_nibble(3); busy_wait_us_32(WAIT[i]); }
    lcd_nibble(2); busy_wait_us_32(150);
    lcd_cmd(0x28); lcd_cmd(shown_on ? 0x0C : 0x08); lcd_cmd(0x06);
}
static void lcd_line(int r, const uint8_t *text) {
    uint8_t base = r ? 0xC0 : 0x80;
    int at = shown_valid[r] ? -1 : 0;
    if (!shown_valid[r]) { lcd_cmd(base); for (int c = 0; c < COLS; c++) lcd_byte(text[c], 1); }
    else for (int c = 0; c < COLS; c++) {
        if (text[c] == shown[r][c]) continue;
        if (at >= 0 && c - at == 1) lcd_byte(text[at], 1);
        else if (c != at) lcd_cmd((uint8_t)(base + c));
        lcd_byte(text[c], 1);
        at = c + 1;
    }
    memcpy(shown[r], text, COLS);
    shown_valid[r] = true;
}
static uint32_t last_full;
static void show(const uint8_t l[2][COLS], const uint8_t *glyphs, bool full) {
    if (full) { lcd_resync(); shown_valid[0] = shown_valid[1] = glyphs_valid = false; last_full = now_ms(); }
    if (!glyphs_valid || memcmp(glyphs, shown_glyphs, 64)) {
        for (int c = 0; c < 8; c++) { lcd_cmd((uint8_t)(0x40 | c << 3)); for (int r = 0; r < 8; r++) lcd_byte(glyphs[8 * c + r], 1); lcd_cmd(0x80); }
        memcpy(shown_glyphs, glyphs, 64);
        glyphs_valid = true;
    }
    for (int r = 0; r < 2; r++) if (!shown_valid[r] || memcmp(l[r], shown[r], COLS)) lcd_line(r, l[r]);
}

// ---- the amp's pins
static uint32_t __attribute__((aligned(1 << RING_BITS))) ring[RING_WORDS];
static uint32_t ring_at;
static int ring_dma, ir_dma;
static uint mirror_at, width_at;
static uint32_t ir_words[IR_WORDS], ir_at, ir_ms, ir_sent, knob_edges, wakes;

static void quiet_pad(uint pin) { gpio_set_drive_strength(pin, GPIO_DRIVE_STRENGTH_2MA); gpio_set_slew_rate(pin, GPIO_SLEW_RATE_SLOW); }
static void pull_only(PIO p, uint sm, uint pin) {       // value 0 and released, before the pin is the PIO's
    pio_sm_exec(p, sm, pio_encode_set(pio_pins, 0));
    pio_sm_exec(p, sm, pio_encode_set(pio_pindirs, 0));
    pio_gpio_init(p, pin);
    quiet_pad(pin);
    gpio_disable_pulls(pin);
}
static void pins_start(void) {
    for (uint p = E_PIN; p <= D7_PIN; p++) { gpio_init(p); gpio_disable_pulls(p); }
    uint sniff_at = pio_add_program(pio0, &sniff_program);
    pio_sm_config c = sniff_program_get_default_config(sniff_at);
    sm_config_set_in_pins(&c, E_PIN);
    sm_config_set_jmp_pin(&c, E_PIN);
    pio_sm_init(pio0, 0, sniff_at, &c);
    ring_dma = dma_claim_unused_channel(true);
    dma_channel_config d = dma_channel_get_default_config((uint)ring_dma);
    channel_config_set_read_increment(&d, false);
    channel_config_set_write_increment(&d, true);
    channel_config_set_ring(&d, true, RING_BITS);
    channel_config_set_dreq(&d, pio_get_dreq(pio0, 0, false));
    dma_channel_configure((uint)ring_dma, &d, ring, &pio0->rxf[0], dma_encode_endless_transfer_count(), true);
    pio_sm_set_enabled(pio0, 0, true);

    uint at = pio_add_program(pio1, &answer_program);
    c = answer_program_get_default_config(at);
    sm_config_set_set_pins(&c, D7_PIN, 1);
    sm_config_set_jmp_pin(&c, RW_PIN);
    pio_sm_init(pio1, 0, at, &c);
    pull_only(pio1, 0, D7_PIN);
    pio_sm_set_enabled(pio1, 0, true);

    gpio_init(IR_PIN); gpio_disable_pulls(IR_PIN);
    gpio_init(KNOB_PIN); gpio_disable_pulls(KNOB_PIN);
    at = pio_add_program(pio1, &pulses_program);
    c = pulses_program_get_default_config(at);
    sm_config_set_set_pins(&c, IR_PIN, 1);
    sm_config_set_clkdiv(&c, (float)clock_get_hz(clk_sys) / 1e6f);
    pio_sm_init(pio1, 1, at, &c);
    pull_only(pio1, 1, IR_PIN);
    pio_sm_set_enabled(pio1, 1, true);
    ir_dma = dma_claim_unused_channel(true);

    gpio_init(SCAN_PIN); gpio_disable_pulls(SCAN_PIN);
    mirror_at = pio_add_program(pio1, &mirror_program);
    c = mirror_program_get_default_config(mirror_at);
    sm_config_set_set_pins(&c, READ_PIN, 1);
    sm_config_set_clkdiv(&c, (float)clock_get_hz(clk_sys) / 1e7f);
    pio_sm_init(pio1, 2, mirror_at, &c);
    pull_only(pio1, 2, READ_PIN);
    width_at = pio_add_program(pio1, &low_width_program);

    for (uint p = LCD_RS; p < LCD_D4 + 4; p++) { gpio_init(p); gpio_set_dir(p, GPIO_OUT); }
    sleep_ms(50);
    lcd_resync();
    lcd_cmd(1);
}
static bool ir_sending(void) { if (ir_ms && since(ir_at) >= (int32_t)ir_ms) ir_ms = 0; return ir_ms; }
static void ir_send(int key) {
    ir_ms = (uint32_t)ir_frame(key, ir_words);
    ir_at = now_ms();
    ir_sent++;
    dma_channel_config d = dma_channel_get_default_config((uint)ir_dma);
    channel_config_set_dreq(&d, pio_get_dreq(pio1, 1, true));
    dma_channel_configure((uint)ir_dma, &d, &pio1->txf[1], ir_words, IR_WORDS, true);
}

// panel.py: the widths of the low pulses on a pin for ms, in tenths of a µs
static uint16_t widths[3200];
static int by_width(const void *a, const void *b) { return *(const uint16_t *)a - *(const uint16_t *)b; }
static int measure(uint pin, uint32_t ms) {
    pio_sm_config c = low_width_program_get_default_config(width_at);
    sm_config_set_in_pins(&c, pin);
    sm_config_set_jmp_pin(&c, pin);
    sm_config_set_clkdiv(&c, (float)clock_get_hz(clk_sys) / 1e7f);
    pio_sm_init(pio1, 3, width_at, &c);
    pio_sm_set_enabled(pio1, 3, true);
    int n = 0;
    for (uint32_t t = now_ms(); since(t) < (int32_t)ms;)
        while (!pio_sm_is_rx_fifo_empty(pio1, 3)) {
            uint32_t w = pio_sm_get(pio1, 3) * 2;
            if (n < (int)count_of(widths)) widths[n++] = (uint16_t)(w > 65535 ? 65535 : w);
        }
    pio_sm_set_enabled(pio1, 3, false);
    return n;
}
static int panel_press(bool watch) {
    int n = 0;
    pio_sm_set_enabled(pio1, 2, true);
    if (watch) n = measure(READ_PIN, 60); else sleep_ms(60);
    pio_sm_set_enabled(pio1, 2, false);
    pio_sm_exec(pio1, 2, pio_encode_set(pio_pindirs, 0));
    return n;
}
static void widths_json(int n, Buf *b) {
    static const uint8_t TOPS[] = {5, 10, 13, 20, 25, 30, 40, 60, 100};
    if (!n) { put(b, "{\"pulses\": 0}"); return; }
    qsort(widths, (size_t)n, sizeof *widths, by_width);
    put(b, "{\"pulses\": %d, \"min_us\": %d.%d, \"median_us\": %d.%d, \"max_us\": %d.%d, \"us\": {", n, widths[0] / 10, widths[0] % 10,
        widths[n / 2] / 10, widths[n / 2] % 10, widths[n - 1] / 10, widths[n - 1] % 10);
    int i = 0;
    for (size_t t = 0; t <= count_of(TOPS); t++) {
        int k = 0;
        while (i < n && (t == count_of(TOPS) || widths[i] < TOPS[t] * 10)) { k++; i++; }
        put(b, t == count_of(TOPS) ? ", \">=%d\": %d" : t ? ", \"<%d\": %d" : "\"<%d\": %d", t == count_of(TOPS) ? 100 : TOPS[t], k);
    }
    put(b, "}}");
}

// ---- the settings on the flash: two sectors, written in turn, the newest whole one read
typedef struct { uint32_t magic, turn; Names names; uint32_t sum; } Saved;
enum { SAVED_MAGIC = 0x31303353 };
static_assert(sizeof(Saved) <= 2 * FLASH_PAGE_SIZE, "two pages hold the settings");
static uint32_t saved_turn;
static uint32_t slot_at(uint32_t turn) { return PICO_FLASH_SIZE_BYTES - (3 + turn % 2) * FLASH_SECTOR_SIZE; }    // the last sector is left alone (RP2350 erratum E10)
static uint32_t sum(const Saved *s) {
    uint32_t h = 2166136261u;
    for (const uint8_t *p = (const uint8_t *)s; p < (const uint8_t *)&s->sum; p++) h = (h ^ *p) * 16777619u;
    return h;
}
static void settings_load(void) {
    names_default(&names);
    for (uint32_t k = 0; k < 2; k++) {
        const Saved *s = (const Saved *)(XIP_BASE + slot_at(k));
        if (s->magic == SAVED_MAGIC && s->sum == sum(s) && s->turn >= saved_turn) { names = s->names; saved_turn = s->turn; }
    }
}
static void settings_save(void) {
    static union { Saved s; uint8_t page[2 * FLASH_PAGE_SIZE]; } u;
    memset(&u, 0, sizeof u);
    u.s.magic = SAVED_MAGIC;
    u.s.turn = ++saved_turn;
    u.s.names = names;
    u.s.sum = sum(&u.s);
    uint32_t irq = save_and_disable_interrupts();       // about 50 ms, once per change; the bus goes on in the ring
    flash_range_erase(slot_at(saved_turn), FLASH_SECTOR_SIZE);
    flash_range_program(slot_at(saved_turn), u.page, sizeof u.page);
    restore_interrupts(irq);
}

// ---- UDP: the VU, what is playing, discovery and announcements
static struct udp_pcb *vu_pcb, *info_pcb, *find_pcb;
static uint32_t vu_asked, info_asked;
static bool new_frame, new_info;
static void wake_heard(const char *name, uint32_t ip);

static bool online(void) { return cyw43_tcpip_link_status(&cyw43_state, CYW43_ITF_STA) == CYW43_LINK_UP; }
static uint32_t my_ip(void) { return ip4_addr_get_u32(netif_ip4_addr(&cyw43_state.netif[CYW43_ITF_STA])); }
static void udp_say(struct udp_pcb *pcb, const void *data, size_t n, uint32_t ip, uint16_t port) {
    struct pbuf *p = pbuf_alloc(PBUF_TRANSPORT, (u16_t)n, PBUF_RAM);
    if (!p) return;
    pbuf_take(p, data, (u16_t)n);
    const struct netif *nif = &cyw43_state.netif[CYW43_ITF_STA];
    ip_addr_t to = IPADDR4_INIT(ip ? ip : my_ip() | ~ip4_addr_get_u32(netif_ip4_netmask(nif)));
    udp_sendto(pcb, p, &to, port);
    pbuf_free(p);
}
static void on_vu(void *arg, struct udp_pcb *pcb, struct pbuf *p, const ip_addr_t *from, u16_t port) {
    uint8_t d[13];
    size_t n = pbuf_copy_partial(p, d, sizeof d, 0);
    pbuf_free(p);
    if (vu.on && n == 12 && !memcmp(d, "VU\x01", 3) && source_heard(&source, ip4_addr_get_u32(from), now_ms())) new_frame |= vu_packet(&vu, d, n, now_ms());
}
static void on_info(void *arg, struct udp_pcb *pcb, struct pbuf *p, const ip_addr_t *from, u16_t port) {
    uint8_t d[512];
    size_t n = pbuf_copy_partial(p, d, sizeof d, 0);
    pbuf_free(p);
    if (n >= 4 && !memcmp(d, "NP\x01", 3) && source_heard(&source, ip4_addr_get_u32(from), now_ms())) new_info |= info_packet(&info, d, n, now_ms());
}
static void on_find(void *arg, struct udp_pcb *pcb, struct pbuf *p, const ip_addr_t *from, u16_t port) {
    static struct { char name[16]; uint32_t seq; } heard[16];
    static int next;
    char d[257], who[LINK_MAX + 1];
    size_t n = pbuf_copy_partial(p, d, sizeof d - 1, 0);
    pbuf_free(p);
    while (n && strchr(" \r\n\t", d[n - 1]) && d[n - 1]) n--;
    d[n] = 0;
    if (!strcmp(d, "DEVICELINK?")) {
        char out[200];
        Buf b = {out, 0, sizeof out, false};
        put(&b, "{\"name\": \"%s\", \"model\": \"sp103\", \"ip\": \"%s\", \"api\": 2, \"label\": \"Acoustic Solutions SP103\", \"kind\": \"amplifier\"}",
            my_name, ip4addr_ntoa(netif_ip4_addr(&cyw43_state.netif[CYW43_ITF_STA])));
        udp_say(pcb, out, b.n, ip4_addr_get_u32(from), port);
        return;
    }
    uint32_t seq = 0;
    if (!announce_read(d, n, who, sizeof who, &seq) || !strcmp(who, my_name)) return;
    for (int i = 0; i < 16; i++) if (!strncmp(heard[i].name, who, 15)) { if (heard[i].seq == seq) return; heard[i].seq = seq; goto fresh; }
    snprintf(heard[next].name, 16, "%.15s", who);
    heard[next].seq = seq;
    next = (next + 1) % 16;
fresh:
    wake_heard(who, ip4_addr_get_u32(from));
}
static void udp_start(void) {
    vu_pcb = udp_new(); info_pcb = udp_new(); find_pcb = udp_new();
    ip_set_option(vu_pcb, SOF_BROADCAST); ip_set_option(info_pcb, SOF_BROADCAST); ip_set_option(find_pcb, SOF_BROADCAST);
    udp_bind(vu_pcb, IP_ANY_TYPE, 0); udp_bind(info_pcb, IP_ANY_TYPE, 0); udp_bind(find_pcb, IP_ANY_TYPE, 47800);
    udp_recv(vu_pcb, on_vu, NULL); udp_recv(info_pcb, on_info, NULL); udp_recv(find_pcb, on_find, NULL);
}
static void feeds_ask(void) {
    if (!online()) return;
    if (vu.on && (!vu_asked || since(vu_asked) >= 2000)) { vu_asked = now_ms(); udp_say(vu_pcb, "SUB1", 4, source_target(&source, vu_asked), 7091); }
    if (!info_asked || since(info_asked) >= 2000) { info_asked = now_ms(); udp_say(info_pcb, "SUB2\x02", 5, source_target(&source, info_asked), 7091); }
}
void clock_set_utc(uint32_t s) { blog.clock = true; blog.clock_s = s; blog.clock_ms = now_ms(); }

// ---- steps that wait (control.py, wake.py): each function goes on from where it left, and says when it is done
#define START(at) switch (at) { case 0:
#define WAIT(at, cond) do { at = __LINE__; __attribute__((fallthrough)); case __LINE__: if (!(cond)) return false; } while (0)
#define WAIT_MS(at, t, cond, ms) do { t = now_ms(); WAIT(at, (cond) || since(t) >= (int32_t)(ms)); } while (0)
#define END(at) } at = 0; return true

enum { T_VOLUME, T_BASS, T_TREBLE, T_BALANCE, T_LOUDNESS, T_SPEAKERS, T_KEY };
static const char *const TARGETS[] = {"volume", "bass", "treble", "balance", "loudness", "speakers"};
static const uint8_t SCREEN_OF[] = {S_VOLUME, S_BASS, S_TREBLE, S_BALANCE, S_LOUDNESS, S_SPEAKERS};
enum { SCREEN_MS = 900, SETTLE_MS = 300, MENU_END_MS = 7500, MAX_PRESSES = 12 };
static struct { int at, go_at, target, arg, tries, wanted, old, old_side, screen; uint32_t t; bool running; char error[48]; } ctl;

static bool in_menu(void) { return amp.screen >= S_BASS && amp.screen <= S_SPEAKERS; }
static int value_of(int t) {
    return t == T_VOLUME ? amp.volume : t == T_BASS ? amp.bass : t == T_TREBLE ? amp.treble : t == T_BALANCE ? amp.balance
        : t == T_LOUDNESS ? amp.loudness : amp.speakers;
}
static bool fail(const char *what, const char *target) { snprintf(ctl.error, sizeof ctl.error, "%s%s", what, target); ctl.at = ctl.go_at = 0; return true; }
static bool ctl_goto(void) {                            // Function, until the menu opens
    START(ctl.go_at)
    ctl.wanted = amp.input;
    for (ctl.tries = 0; ctl.tries < MAX_PRESSES; ctl.tries++) {
        if (amp.screen == SCREEN_OF[ctl.target]) { WAIT_MS(ctl.go_at, ctl.t, false, SETTLE_MS); ctl.go_at = 0; return true; }
        ctl.screen = amp.screen;
        panel_press(false);
        WAIT_MS(ctl.go_at, ctl.t, amp.screen != ctl.screen || amp.input != ctl.wanted, SCREEN_MS);
        if (ctl.wanted >= 0 && amp.input != ctl.wanted) {
            WAIT_MS(ctl.go_at, ctl.t, !ir_sending(), SCREEN_MS);
            ir_send(5 + ctl.wanted);
            WAIT_MS(ctl.go_at, ctl.t, amp.input == ctl.wanted, SCREEN_MS);
        }
    }
    fail("The amp didn't open ", TARGETS[ctl.target]);
    END(ctl.go_at);
}
static bool ctl_step(void) {                            // true: done, ctl.error says how
    START(ctl.at)
    if (ctl.target == T_KEY) {
        WAIT_MS(ctl.at, ctl.t, !ir_sending(), SCREEN_MS);
        ir_send(ctl.arg);
        WAIT_MS(ctl.at, ctl.t, !ir_sending(), SCREEN_MS);
        ctl.at = 0;
        return true;
    }
    if (ctl.target >= T_BALANCE) {
        WAIT(ctl.at, ctl_goto());
        if (ctl.error[0]) { ctl.at = 0; return true; }
    } else if (ctl.target == T_VOLUME) {
        WAIT_MS(ctl.at, ctl.t, !in_menu(), MENU_END_MS);
        if (in_menu()) return fail("The amp is still in a menu", "");
    } else if (amp.screen != SCREEN_OF[ctl.target]) {
        WAIT_MS(ctl.at, ctl.t, !ir_sending(), SCREEN_MS);
        ir_send(ctl.target == T_BASS ? 3 : 4);
        WAIT_MS(ctl.at, ctl.t, amp.screen == SCREEN_OF[ctl.target], SCREEN_MS);
        WAIT_MS(ctl.at, ctl.t, false, SETTLE_MS);
    }
    if (ctl.target >= T_LOUDNESS) {
        if (value_of(ctl.target) != ctl.arg) {
            WAIT_MS(ctl.at, ctl.t, !ir_sending(), SCREEN_MS);
            ir_send(ctl.arg ? 1 : 2);
            WAIT_MS(ctl.at, ctl.t, value_of(ctl.target) == ctl.arg, SCREEN_MS);
            if (value_of(ctl.target) != ctl.arg) return fail("The amp didn't change ", TARGETS[ctl.target]);
        }
    } else {
        ctl.old = value_of(ctl.target);
        ctl.old_side = amp.side;
        for (ctl.tries = 0; ctl.tries < 2; ctl.tries++) {
            WAIT_MS(ctl.at, ctl.t, !ir_sending(), SCREEN_MS);
            ir_send(ctl.arg);
#define MOVED (value_of(ctl.target) != ctl.old || (ctl.target == T_BALANCE && amp.side != ctl.old_side))
            WAIT_MS(ctl.at, ctl.t, MOVED, SCREEN_MS);
            if (MOVED) break;
        }
    }
    END(ctl.at);
}
// NULL: started. Otherwise why not
static const char *ctl_start(const char *target, const char *dir, const char *on, const char *name) {
    if (ctl.running) return "Still working on the last change";
    int t = -1, arg = -1;
    if (target && !strcmp(target, "key")) { t = T_KEY; arg = key_find(name); if (arg < 0) return "Unknown key"; }
    for (int i = 0; target && i < 6; i++) if (!strcmp(target, TARGETS[i])) t = i;
    if (t >= 0 && t <= T_BALANCE) arg = !dir ? -1 : !strcmp(dir, "up") ? 1 : !strcmp(dir, "down") ? 2 : -1;
    if (t == T_LOUDNESS || t == T_SPEAKERS) arg = !on ? -1 : !strcmp(on, "1") ? 1 : !strcmp(on, "0") ? 0 : -1;
    if (t < 0 || arg < 0) return "Unknown control";
    if (t != T_KEY && amp.power != P_ON) return "The amp isn't on";
    memset(&ctl, 0, sizeof ctl);
    ctl.target = t; ctl.arg = arg; ctl.running = true;
    return NULL;
}

// client.py and wake.py: the sources that wait for the amp
typedef struct { struct tcp_pcb *pcb; char say[120]; uint32_t ip, at; int8_t input; bool used, busy, on; } Held;
static Held held[N_INPUTS];
static struct { int at, last, tries, key; uint32_t t; bool running; } wk;
static void ask_end(Held *h) {
    if (h->pcb) { tcp_arg(h->pcb, NULL); tcp_recv(h->pcb, NULL); tcp_err(h->pcb, NULL); if (tcp_close(h->pcb) != ERR_OK) tcp_abort(h->pcb); h->pcb = NULL; }
    h->busy = false;
}
static void ask_err(void *arg, err_t e) { Held *h = arg; if (h) { h->pcb = NULL; h->busy = false; } }
static err_t ask_recv(void *arg, struct tcp_pcb *pcb, struct pbuf *p, err_t e) {
    if (p) { tcp_recved(pcb, p->tot_len); pbuf_free(p); }
    if (arg) ask_end(arg);                              // the answer changes nothing: a source that refuses just plays
    return ERR_OK;
}
static err_t ask_open(void *arg, struct tcp_pcb *pcb, err_t e) {
    Held *h = arg;
    return tcp_write(pcb, h->say, (u16_t)strlen(h->say), 0) == ERR_OK ? tcp_output(pcb) : ERR_OK;
}
static void ask(Held *h, bool on) {
    ask_end(h);
    ip_addr_t to = IPADDR4_INIT(h->ip);
    snprintf(h->say, sizeof h->say, "POST /control?target=hold&on=%d&by=%s HTTP/1.0\r\nContent-Length: 0\r\n\r\n", on, my_name);
    if (!(h->pcb = tcp_new())) return;
    h->busy = true; h->at = now_ms();
    tcp_arg(h->pcb, h); tcp_err(h->pcb, ask_err); tcp_recv(h->pcb, ask_recv);
    if (tcp_connect(h->pcb, &to, 80, ask_open) != ERR_OK) ask_end(h);
}
static void wake_heard(const char *name, uint32_t ip) {
    int i = 0;
    while (i < N_INPUTS && (!names.links[i][0] || strcmp(names.links[i], name))) i++;
    if (!names.wake_power || i == N_INPUTS || held[i].used || (!wk.running && amp.power != P_STANDBY)) return;
    held[i] = (Held){.ip = ip, .input = (int8_t)i, .used = true};
    wk.last = i;
    ask(&held[i], true);
    if (!wk.running) { memset(&wk.at, 0, sizeof wk.at); wk.running = true; }
}
static bool wake_key(int key) { return ctl_start("key", NULL, NULL, KEYS[key]) == NULL; }
static bool wake_step(void) {
    START(wk.at)
    WAIT_MS(wk.at, wk.t, !held[wk.last].busy, 6000);
    if (amp.power != P_STANDBY) goto out;
    WAIT_MS(wk.at, wk.t, wake_key(0), 1500);
    if (!ctl.running) goto out;
    WAIT_MS(wk.at, wk.t, amp.power == P_ON, 5000);
    if (amp.power != P_ON) goto out;
    if (names.wake_input && amp.input != held[wk.last].input) {
        WAIT_MS(wk.at, wk.t, false, 1500);
        for (wk.tries = 0; wk.tries < 3 && amp.power == P_ON && amp.input != held[wk.last].input; wk.tries++) {
            WAIT_MS(wk.at, wk.t, wake_key(5 + held[wk.last].input), 1500);
            WAIT_MS(wk.at, wk.t, amp.input == held[wk.last].input, 2500);
        }
    }
out:
    for (int i = 0; i < N_INPUTS; i++) if (held[i].used) { ask(&held[i], false); held[i].used = false; }
    END(wk.at);
}

// ---- the web server (web.py)
enum { CONNS = 6, REQ_MAX = 1536, OUT_MAX = 6144, LISTENERS = 3 };
typedef enum { C_FREE, C_HEAD, C_BODY, C_CONTROL, C_SEND, C_CSV, C_EVENTS } Step;
typedef struct {
    struct tcp_pcb *pcb;
    Step step;
    uint32_t at, ip, order, sent_version, csv_k, csv_end, unacked;
    int part, tz, body_at, body_n;
    bool head_sent;
    size_t in, out_n, out_sent;
    char req[REQ_MAX + 1], out[OUT_MAX];
} Conn;
static Conn conns[CONNS];
static uint32_t served, order;

static void conn_end(Conn *c, bool now) {
    struct tcp_pcb *p = c->pcb;
    c->pcb = NULL;
    c->step = C_FREE;
    if (!p) return;
    tcp_arg(p, NULL); tcp_recv(p, NULL); tcp_sent(p, NULL); tcp_err(p, NULL);
    if (now || tcp_close(p) != ERR_OK) tcp_abort(p);
}
static void pump(Conn *c) {                             // hands lwIP what it takes now; what is left goes on tcp_sent
    while (c->pcb && c->out_sent < c->out_n) {
        size_t n = c->out_n - c->out_sent, room = tcp_sndbuf(c->pcb);
        if (n > room) n = room;
        if (!n || tcp_write(c->pcb, c->out + c->out_sent, (u16_t)n, TCP_WRITE_FLAG_COPY) != ERR_OK) break;
        c->out_sent += n;
        c->unacked += n;
    }
    if (c->pcb) tcp_output(c->pcb);
}
static Buf fill(Conn *c) { c->out_n = c->out_sent = 0; return (Buf){c->out, 0, OUT_MAX, false}; }
static void answer(Conn *c, const char *status, const char *type, int length) {
    c->out_n = (size_t)snprintf(c->out, OUT_MAX, "HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %d\r\nCache-Control: no-store\r\n"
        "Access-Control-Allow-Origin: *\r\nConnection: close\r\n\r\n", status, type, length);
    c->out_sent = 0;
    c->part = -1;
    c->step = C_SEND;
}
static char body[OUT_MAX - 256];                        // an answer being made: one at a time, then copied after its head
static Buf made(void) { body[0] = 0; return (Buf){body, 0, sizeof body, false}; }
static void reply(Conn *c, const char *status, Buf *b) {
    if (b->cut) { *b = made(); put(b, "{\"error\": \"the answer is too long\"}"); status = "500 Internal Server Error"; }
    answer(c, status, "application/json", (int)b->n);
    memcpy(c->out + c->out_n, body, b->n);
    c->out_n += b->n;
}
static void refuse(Conn *c, const char *status, const char *why, const char *id) {
    Buf b = made();
    put(&b, "{\"error\": ");
    put_json(&b, why);
    if (id && *id) { put(&b, ", \"id\": "); put_json(&b, id); }
    put(&b, "}");
    reply(c, status, &b);
}
#define BAD "400 Bad Request"
static void unquote(char *s) {
    char *o = s;
    for (; *s; s++) {
        char hex[3] = {s[0] == '%' ? s[1] : 0, s[0] == '%' && s[1] ? s[2] : 0, 0}, *end;
        long v = strtol(hex, &end, 16);
        if (hex[0] && hex[1] && end == hex + 2) { *o++ = (char)v; s += 2; } else *o++ = *s == '+' ? ' ' : *s;
    }
    *o = 0;
}
static const char *query(char *q, const char *key, char *out, size_t max) {
    size_t n = strlen(key);
    for (char *p = q; p && *p; p = strchr(p, '&') ? strchr(p, '&') + 1 : NULL)
        if (!strncmp(p, key, n) && p[n] == '=') { size_t k = strcspn(p + n + 1, "&"); if (k >= max) k = max - 1; memcpy(out, p + n + 1, k); out[k] = 0; unquote(out); return out; }
    return NULL;
}
static uint32_t boot_reset;
static int16_t chip_tenths = INT16_MIN;
static void ir_json(Buf *b) {
    put(b, "{\"commands\": [");
    for (int i = 0; i < N_KEYS; i++) put(b, "%s\"%s\"", i ? ", " : "", KEYS[i]);
    put(b, "], \"sending\": %s, \"sent\": %lu, \"line\": %d, \"knob\": %d, \"knob_edges\": %lu, \"wakes\": %lu}", ir_sending() ? "true" : "false",
        (unsigned long)ir_sent, gpio_get(IR_PIN), gpio_get(KNOB_PIN), (unsigned long)knob_edges, (unsigned long)wakes);
}
static void status_json(Buf *b) {
    uint32_t now = now_ms();
    char ip[20] = "null", age[12] = "null", chip[12] = "null", sage[12] = "null", iage[12] = "null";
    ip4_addr_t a = {source.ip};
    if (source.ip) snprintf(ip, sizeof ip, "\"%s\"", ip4addr_ntoa(&a));
    if (vu.have_frame) snprintf(age, sizeof age, "%ld", (long)since(vu.last_frame));
    if (info.have) snprintf(iage, sizeof iage, "%ld", (long)since(info.last));
    if (source.heard) snprintf(sage, sizeof sage, "%ld", (long)since(source.heard_at));
    if (chip_tenths != INT16_MIN) snprintf(chip, sizeof chip, "%d.%d", chip_tenths / 10, abs(chip_tenths % 10));
    put(b, "{\"proxy\": {\"reads\": %lu, \"writes\": %lu, \"busy_high\": %lu}, \"vu\": {\"on\": %s, \"auto\": true, \"layout\": \"%s\", \"floor\": %d, \"top\": %d, "
        "\"frames\": %lu, \"last_frame_ms\": %s, \"music\": %s, \"showing\": %s, \"error\": null}, ", (unsigned long)bus.reads, (unsigned long)bus.writes,
        (unsigned long)busy_high, vu.on ? "true" : "false", LAYOUTS[vu.layout], (int)rintf(vu.floor), (int)rintf(vu.top), (unsigned long)vu.frames, age,
        vu.programme ? "true" : "false", vu_active(&vu, now) ? "true" : "false");
    put(b, "\"info\": {\"on\": true, \"packets\": %lu, \"last_packet_ms\": %s, \"playing\": %s, \"stream\": ", (unsigned long)info.packets, iage, info.playing ? "true" : "false");
    if (info.f[0][0]) put_json(b, info.f[0]); else put(b, "null");
    put(b, "}, \"source\": {\"ip\": %s, \"last_packet_ms\": %s, \"found\": %lu}, \"chip\": {\"reading_c\": %s, \"error\": null}}", ip, sage, (unsigned long)source.found, chip);
}
static void wifi_json(Buf *b) {
    put(b, "{\"state\": \"%s\", \"ip\": \"%s\", \"ssid\": ", online() ? "connected" : "connecting", ip4addr_ntoa(netif_ip4_addr(&cyw43_state.netif[CYW43_ITF_STA])));
    put_json(b, WIFI_SSID);
    put(b, ", \"setup\": {\"open\": false}, \"health\": {\"uptime_s\": %lu, \"reset\": \"%s\", \"watchdog\": true}}", (unsigned long)(now_ms() / 1000), boot_reset ? "watchdog" : "power_on");
}
static void names_apply(void) {
    settings_save();
    if (amp_names(&amp, &names, now_ms())) changes++;
    vu_configure(&vu, names.vu_on, names.layout);
    vu_asked = info_asked = 0;
}
static bool draw_now;

static void route(Conn *c) {
    char *method = c->req, *path = strchr(method, ' '), *q, a[24], d[8], o[4], k[24], error[200], id[40];
    c->req[strcspn(c->req, "\r\n")] = 0;
    if (path) *path++ = 0;
    if (!path || *path != '/') { refuse(c, BAD, "bad request line", NULL); return; }
    path[strcspn(path, " ")] = 0;
    if ((q = strchr(path, '?'))) *q++ = 0;
    served++;
    bool get = !strcmp(method, "GET"), post = !strcmp(method, "POST");
    Buf b = made();
#define AT(p) (!strcmp(path, p))
    if (AT("/state")) amp_json(&amp, &b);
    else if (AT("/events")) {
        Conn *oldest = NULL;
        int n = 0;
        for (int i = 0; i < CONNS; i++) if (conns[i].step == C_EVENTS && conns[i].ip == c->ip) conn_end(&conns[i], false);
        for (int i = 0; i < CONNS; i++) if (conns[i].step == C_EVENTS) { n++; if (!oldest || conns[i].order < oldest->order) oldest = &conns[i]; }
        if (n >= LISTENERS) conn_end(oldest, false);
        c->step = C_EVENTS; c->sent_version = changes - 1; c->head_sent = false; c->at = now_ms() - 1000;
        c->out_n = c->out_sent = 0;
        return;
    }
    else if (AT("/device")) device_json(&names, my_name, VERSION, &b);
    else if (AT("/settings/fields")) fields_json(&names, &b);
    else if (AT("/settings")) {
        if (!strcmp(method, "PATCH")) {
            if (!settings_patch(&names, c->req + c->body_at, (size_t)c->body_n, error, sizeof error, id, sizeof id)) { refuse(c, BAD, error, id); return; }
            names_apply();
            draw_now = true;
        }
        settings_json(&names, &b);
    }
    else if (AT("/status")) status_json(&b);
    else if (AT("/bus.json")) log_json(&blog, now_ms(), &b);
    else if (AT("/bus/clear") && post) { log_clear(&blog, &bus, now_ms()); log_json(&blog, now_ms(), &b); }
    else if (AT("/bus.csv")) {
        c->tz = query(q, "tz", a, sizeof a) ? atoi(a) : 0;
        c->csv_end = blog.n;
        c->csv_k = blog.n > LOG_SIZE ? blog.n - LOG_SIZE : 0;
        c->out_n = (size_t)snprintf(c->out, OUT_MAX, "HTTP/1.1 200 OK\r\nContent-Type: text/csv; charset=utf-8\r\nContent-Disposition: attachment; "
            "filename=\"sp103-bus.csv\"\r\nConnection: close\r\n\r\ntime,ms,rs,rw,byte,meaning\n");
        c->out_sent = 0;
        c->step = C_CSV;
        return;
    }
    else if (AT("/ir") && get) ir_json(&b);
    else if (AT("/ir/send") && post) {
        int key = key_find(query(q, "cmd", a, sizeof a));
        if (ir_sending()) { refuse(c, BAD, "busy", NULL); return; }
        if (key < 0) { refuse(c, BAD, "unknown command", NULL); return; }
        ir_send(key);
        ir_json(&b);
    }
    else if (AT("/panel") && (get || post)) {
        put(&b, "{\"scan\": ");
        widths_json(measure(SCAN_PIN, 200), &b);
        if (post) { put(&b, ", \"read_during_press\": "); widths_json(panel_press(true), &b); }
        put(&b, "}");
    }
    else if (AT("/control") && post) {
        const char *why = ctl_start(query(q, "target", a, sizeof a), query(q, "dir", d, sizeof d), query(q, "on", o, sizeof o), query(q, "name", k, sizeof k));
        if (why) { refuse(c, BAD, why, NULL); return; }
        c->step = C_CONTROL;
        return;
    }
    else if (AT("/wifi") && get) wifi_json(&b);
    else if (AT("/") || AT("/config")) {
        int n = 0;
        for (size_t i = 0; i < count_of(PAGE); i++) n += (int)strlen(PAGE[i]) + (i ? (int)strlen(my_name) : 0);
        answer(c, "200 OK", "text/html; charset=utf-8", n);
        c->part = 0;
        return;
    }
    else { refuse(c, "404 Not Found", "not found", NULL); return; }
    reply(c, "200 OK", &b);
}

static void on_error(void *arg, err_t e) { Conn *c = arg; if (c) { c->pcb = NULL; c->step = C_FREE; } }
static err_t on_sent(void *arg, struct tcp_pcb *pcb, u16_t n) { Conn *c = arg; if (c) { c->unacked -= n; c->at = now_ms(); } return ERR_OK; }
static err_t on_data(void *arg, struct tcp_pcb *pcb, struct pbuf *p, err_t e) {
    Conn *c = arg;
    if (!p) { if (c) conn_end(c, false); return ERR_OK; }
    tcp_recved(pcb, p->tot_len);
    if (c && c->step <= C_BODY) {
        c->in += pbuf_copy_partial(p, c->req + c->in, (u16_t)(REQ_MAX - c->in), 0);
        c->req[c->in] = 0;
        c->at = now_ms();
    }
    pbuf_free(p);
    return ERR_OK;
}
static err_t on_accept(void *arg, struct tcp_pcb *pcb, err_t e) {
    if (e != ERR_OK || !pcb) return ERR_VAL;
    Conn *c = NULL;
    for (int i = 0; i < CONNS && !c; i++) if (conns[i].step == C_FREE) c = &conns[i];
    if (!c) { tcp_abort(pcb); return ERR_ABRT; }
    c->pcb = pcb; c->step = C_HEAD; c->at = now_ms(); c->ip = ip4_addr_get_u32(&pcb->remote_ip); c->order = ++order;
    c->in = c->out_n = c->out_sent = c->unacked = 0;
    tcp_nagle_disable(pcb);
    tcp_arg(pcb, c); tcp_recv(pcb, on_data); tcp_sent(pcb, on_sent); tcp_err(pcb, on_error);
    return ERR_OK;
}
static void web_start(void) {
    struct tcp_pcb *p = tcp_new_ip_type(IPADDR_TYPE_V4);
    tcp_bind(p, IP_ANY_TYPE, 80);
    p = tcp_listen_with_backlog(p, 4);
    tcp_accept(p, on_accept);
}
static void conn_step(Conn *c) {
    if (c->step == C_HEAD) {
        char *end = memmem(c->req, c->in, "\r\n\r\n", 4);
        if (!c->in || !end) { if (since(c->at) > 5000 || c->in >= REQ_MAX) conn_end(c, true); return; }
        c->body_at = (int)(end + 4 - c->req);
        c->body_n = 0;
        for (char *h = c->req; h < end; h++) if (*h == '\n' && !strncasecmp(h + 1, "content-length:", 15)) c->body_n = atoi(h + 16);
        if (c->body_n < 0 || c->body_n > REQ_MAX - c->body_at) { refuse(c, BAD, c->body_n < 0 ? "bad Content-Length" : "request too large", NULL); }
        else c->step = C_BODY;
    }
    if (c->step == C_BODY) {
        if ((int)c->in < c->body_at + c->body_n) { if (since(c->at) > 15000) conn_end(c, true); return; }
        route(c);
    }
    if (c->step == C_EVENTS) {
        if (since((uint32_t)c->csv_k) < 250) return;                        // a turn each EVENT_GAP_S
        c->csv_k = now_ms();
        if (c->unacked) { if (since(c->at) >= 5000) conn_end(c, true); return; }
        bool state = c->sent_version != changes && since(c->csv_end) >= 500, ping = c->sent_version == changes && since(c->at) >= 1000;
        if (!state && !ping) return;
        Buf b = fill(c);
        if (state) {
            if (!c->head_sent) put(&b, "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-cache\r\nAccess-Control-Allow-Origin: *\r\n\r\n");
            put(&b, "data: ");
            amp_json(&amp, &b);
            put(&b, "\n\n");
            c->head_sent = true;
            c->sent_version = changes;
            c->csv_end = now_ms();
        } else put(&b, ": ping\n\n");
        c->out_n = b.n;
        c->at = now_ms();
        pump(c);
        return;
    }
    if (c->step != C_SEND && c->step != C_CSV) return;
    if (c->out_sent == c->out_n) {                      // more to make?
        if (c->step == C_CSV) { c->out_n = log_csv(&blog, &c->csv_k, c->csv_end, c->tz, c->out, OUT_MAX); c->out_sent = 0; }
        else if (c->part >= 0 && c->part < (int)count_of(PAGE)) {           // the page stays in the flash, but for a copy on its way
            static size_t from[CONNS];
            size_t *f = &from[c - conns], n = strlen(PAGE[c->part]) - *f, lead = 0;
            if (c->part && !*f) lead = (size_t)sprintf(c->out, "%s", my_name);
            if (n > OUT_MAX - lead) n = OUT_MAX - lead;
            memcpy(c->out + lead, PAGE[c->part] + *f, n);
            *f += n;
            if (!PAGE[c->part][*f]) { c->part++; *f = 0; }
            c->out_n = lead + n; c->out_sent = 0;
        } else c->out_n = c->out_sent = 0;
        if (!c->out_n) { if (!c->unacked || since(c->at) > 1000) conn_end(c, false); return; }
    }
    pump(c);
    if (c->pcb && c->unacked && since(c->at) > 5000) conn_end(c, true);
}

// ---- the loop (proxy.py)
static void draw(bool full) {
    uint8_t in[2][COLS], out[2][COLS], glyphs[64];
    bus_lines(&bus, in);
    const char *label = info_label(&info, now_ms());
    rewrite((const uint8_t (*)[COLS])in, &names, label, out);
    memcpy(glyphs, bus.lcd.cgram, 64);
    if (label && label[0] == 7 && out[1][0] == 7) memcpy(glyphs + 56, BT_GLYPH, 8);
    show((const uint8_t (*)[COLS])out, glyphs, full);
    if (bus.lcd.on != shown_on) { shown_on = bus.lcd.on; lcd_cmd(shown_on ? 0x0C : 0x08); }
}
static void draw_vu(bool full) {
    uint8_t out[2][COLS];
    vu_lines(&vu, out);
    show((const uint8_t (*)[COLS])out, vu_glyphs(vu.layout), full);
}
static void listen(void) {
    static uint32_t quiet_us, amp_until, picked, clears_seen;
    static bool own, key;
    uint32_t ms = now_ms(), n = 0, wr = (dma_hw->ch[ring_dma].write_addr - (uint32_t)ring) / 4 % RING_WORDS;
    for (; ring_at != wr; ring_at = (ring_at + 1) % RING_WORDS, n++) {
        uint32_t w = ring[ring_at];
        if (w & RW) { if (!(w & D7)) answered = true; else busy_high += answered; }
        bus_feed(&bus, w);
        log_add(&blog, ms, w);
    }
    log_poll(&blog, ms, n);
    if (n) quiet_us = time_us_32();
    bool quiet = time_us_32() - quiet_us > 2000;
    if (!n && bus.pending && quiet) {
        uint8_t l[2][COLS];
        bus.pending = false;
        bus_lines(&bus, l);
        amp_until = ms + 3000;
        own = false;
        draw(false);
        bool cleared = bus.clears != clears_seen;
        clears_seen = bus.clears;
        if (amp_update(&amp, (const uint8_t (*)[COLS])l, &names, now_ms(), cleared)) changes++;
        log_screen(&blog, ms, amp.screen != S_UNKNOWN);
    } else if (!n && quiet && since(last_full) > 30000) { if (own) draw_vu(true); else draw(true); }
    if (draw_now) { draw_now = own = false; draw(false); }
    bool frame = new_frame, news = new_info;
    new_frame = new_info = false;
    if ((int32_t)(ms - amp_until) < 0 || !bus.lcd.on) { key = false; picked = ms - 100; }
    else if (frame || news || since(picked) >= 100) { picked = ms; key = vu_active(&vu, ms) && amp.power != P_STANDBY; }
    if (key && !bus.pending) { if (frame || !own) { own = true; draw_vu(false); } }
    else if (own && !key) { own = false; draw(false); }
    else if (news && !own && !bus.pending) draw(false);
}
static void knob(void) {
    static bool last, begun;
    static uint32_t moved, woke, polled;
    static bool ever_moved, ever_woke;
    if (!begun) { last = gpio_get(KNOB_PIN); begun = true; }
    if (since(polled) < 5) return;
    polled = now_ms();
    if (gpio_get(KNOB_PIN) == last) return;
    last = !last;
    knob_edges++;
    bool turning = ever_moved && since(moved) < 1000;
    moved = now_ms(); ever_moved = true;
    if (turning && amp.power == P_STANDBY && !ir_sending() && (!ever_woke || since(woke) >= 5000)) { woke = moved; ever_woke = true; wakes++; ir_send(0); }
}
static void chip(void) {
    static uint32_t at;
    static bool read;
    if (read && since(at) < 5000) return;
    at = now_ms();
    read = true;
    uint32_t total = 0;
    for (int i = 0; i < 16; i++) total += adc_read();
    float c = 27 - ((float)total / 16 * 3.3f / 4095 - 0.706f) / 0.001721f;
    chip_tenths = (int16_t)lrintf(c * 10);
    if ((amp.temperature == INT32_MIN || fabsf(c - (float)amp.temperature) >= 1) && amp_temperature(&amp, (int)lrintf(c))) changes++;
}
static void network(void) {
    static uint32_t tried;
    static bool was, begun;
    bool up = online();
    if (up && !was) printf("Wi-Fi ok: http://%s/device\n", ip4addr_ntoa(netif_ip4_addr(&cyw43_state.netif[CYW43_ITF_STA])));
    was = up;
    if (up || (begun && since(tried) < 30000)) return;
    tried = now_ms();
    begun = true;
    if (WIFI_SSID[0]) cyw43_arch_wifi_connect_async(WIFI_SSID, WIFI_KEY[0] ? WIFI_KEY : NULL, WIFI_KEY[0] ? CYW43_AUTH_WPA2_AES_PSK : CYW43_AUTH_OPEN);
}

int main(void) {
    bus_init(&bus);
    amp_init(&amp);
    vu_init(&vu);
    log_clear(&blog, &bus, 0);
    pins_start();                                       // first of all: the controller waits for the Pico's "free"
    boot_reset = watchdog_enable_caused_reboot();
    uint32_t ready = time_us_32();
    stdio_init_all();
    settings_load();
    vu_configure(&vu, names.vu_on, names.layout);
    adc_init(); adc_set_temp_sensor_enabled(true); adc_select_input(NUM_ADC_CHANNELS - 1);
    pico_unique_board_id_t uid;
    pico_get_unique_board_id(&uid);
    snprintf(my_name, sizeof my_name, "SP103-%02X%02X", uid.id[6], uid.id[7]);
    if (cyw43_arch_init_with_country(CYW43_COUNTRY('I', 'E', 0))) printf("Wi-Fi chip: no answer\n");
    else {
        cyw43_arch_enable_sta_mode();
        cyw43_wifi_pm(&cyw43_state, CYW43_PERFORMANCE_PM);
        netif_set_hostname(&cyw43_state.netif[CYW43_ITF_STA], "sp103");
        udp_start();
        web_start();
        sntp_setoperatingmode(SNTP_OPMODE_POLL);
        sntp_setservername(0, "pool.ntp.org");
        sntp_init();
    }
    printf("the amp's lines answered %lu us after the start\n", (unsigned long)ready);
    watchdog_enable(8000, true);
    for (;;) {
        cyw43_arch_poll();
        network();
        feeds_ask();
        listen();
        knob();
        chip();
        if (ctl.running && ctl_step()) {
            ctl.running = false;
            for (int i = 0; i < CONNS; i++) if (conns[i].step == C_CONTROL) {
                if (ctl.error[0]) refuse(&conns[i], BAD, ctl.error, NULL);
                else { Buf b = made(); amp_json(&amp, &b); reply(&conns[i], "200 OK", &b); }
            }
        }
        for (int i = 0; i < N_INPUTS; i++) if (held[i].busy && since(held[i].at) > 6000) ask_end(&held[i]);
        if (wk.running && wake_step()) wk.running = false;
        for (int i = 0; i < CONNS; i++) if (conns[i].step) conn_step(&conns[i]);
        watchdog_update();
    }
}
