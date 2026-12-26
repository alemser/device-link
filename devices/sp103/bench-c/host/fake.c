// The other side of fake.h: sockets on 127.0.0.1, and an amplifier that answers the remote and its Function key by
// writing its display. Ports: PORT for HTTP, PORT + 1 for everything the bridge would send by UDP, PORT + 2 for its
// discovery. A connection of the bridge's own (a source to hold) goes to PORT + 3.
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
#include "../core.h"
#include "fake.h"

static int port;
pio_hw_t fake_pio[2];
static dma_hw_t dma;
dma_hw_t *dma_hw = &dma;
uint8_t fake_flash[PICO_FLASH_SIZE_BYTES];
cyw43_t cyw43_state = {{{{0x0100007F}, {0x000000FF}}}};

absolute_time_t get_absolute_time(void) {
    static struct timespec t0;
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    if (!t0.tv_sec) t0 = t;
    return (uint64_t)(t.tv_sec - t0.tv_sec) * 1000000 + (uint64_t)((t.tv_nsec - t0.tv_nsec) / 1000) + 100000;
}
void sleep_ms(uint32_t ms) { usleep(ms * 1000); }

// ---- the bridge's own display, read back from its pins
static bool rs_line, half_done, four_bits;
static uint8_t upper, nib;
void gpio_put_masked(uint32_t mask, uint32_t v) { nib = (uint8_t)(v >> 18 & 15); }
static Bus glass_bus;
void gpio_put(uint pin, bool v) {
    if (pin == 16) rs_line = v;
    if (pin != 17 || v) return;                 // on E's fall
    if (!four_bits) { four_bits = nib == 2; half_done = false; return; }
    if (!half_done && !rs_line && nib == 3) { four_bits = false; return; }      // the 8-bit reset sequence begins
    if (!half_done) { upper = nib; half_done = true; return; }
    half_done = false;
    bus_feed(&glass_bus, (uint32_t)(rs_line ? RS : 0) | (uint32_t)(upper << 4 | nib) << DATA_SHIFT);
}

// ---- the amplifier
static uint32_t *ring;
static uint32_t ring_at;
static struct { bool on, loud, speakers; int volume, input, bass, treble, balance, menu; uint64_t menu_until; } a = {.volume = -23, .input = 3, .speakers = true};
static void word(uint32_t w) { ring[ring_at] = w; ring_at = (ring_at + 1) % 4096; dma.ch[0].write_addr = (uint32_t)(uintptr_t)(ring + ring_at); }
static void byte(uint8_t b, bool data) { word(D7 | RW); word(RW); word((uint32_t)b << DATA_SHIFT | (data ? RS : 0)); }
static void line(int r, const char *s, size_t n) { byte(r ? 0xC0 : 0x80, false); for (size_t i = 0; i < 16; i++) byte(i < n ? (uint8_t)s[i] : ' ', true); }
static void screen(void) {
    char l[2][24] = {"", ""};
    if (!a.on) { line(0, "", 0); line(1, "", 0); return; }
    if (a.menu == 0) { snprintf(l[0], 24, "Volume %.2f dB", a.volume * 1.25); strcpy(l[1], INPUTS[a.input]); }
    if (a.menu == 1 || a.menu == 2) {
        int v = a.menu == 1 ? a.bass : a.treble;
        snprintf(l[0], 24, "%s %d dB", a.menu == 1 ? "Bass  " : "Treble", v);
        memcpy(l[1], "       <>       ", 16);
        for (int i = 0; i < abs(v) / 2; i++) l[1][v < 0 ? 6 - i : 9 + i] = 0;
    }
    if (a.menu == 3) { strcpy(l[0], "Balance <level>"); memcpy(l[1], "       <>       ", 16); }
    if (a.menu > 3) { strcpy(l[0], a.menu == 4 ? "    Loudness" : "    Speakers"); strcpy(l[1], (a.menu == 4 ? a.loud : a.speakers) ? "   <ON>  OFF" : "    ON  <OFF>"); }
    line(0, l[0], strlen(l[0]));
    line(1, l[1], a.menu >= 1 && a.menu <= 3 ? 16 : strlen(l[1]));      // a bar has characters 0
}
static void menu(int m) { a.menu = m; a.menu_until = get_absolute_time() + 2000000; screen(); }
static void pressed(int key) {
    printf("AMP %s\n", KEYS[key]);
    if (key == 0) { a.on = !a.on; if (a.on) byte(1, false); menu(0); return; }
    if (!a.on) return;
    if (key == 1 || key == 2) {
        int d = key == 1 ? 1 : -1;
        if (a.menu == 0) a.volume += d;
        if (a.menu == 1) a.bass += 2 * d;
        if (a.menu == 2) a.treble += 2 * d;
        if (a.menu == 4) a.loud = d > 0;
        if (a.menu == 5) a.speakers = d > 0;
        menu(a.menu);
    } else if (key == 3 || key == 4) menu(key - 2);
    else { a.input = key - 5; menu(0); }
}
static bool holding;
void pio_sm_set_enabled(PIO p, uint sm, bool on) {
    if (p != pio1 || sm != 2) return;
    if (on && !holding) { printf("AMP function\n"); if (a.on) menu(a.menu < 3 ? 3 : a.menu == 5 ? 0 : a.menu + 1); }
    holding = on;
}
int dma_claim_unused_channel(bool required) { static int n; return n++; }
void dma_channel_configure(uint ch, const int *c, volatile void *to, const volatile void *from, uint32_t n, bool go) {
    if (from == &pio0->rxf[0]) { ring = (uint32_t *)to; dma.ch[ch].write_addr = (uint32_t)(uintptr_t)ring; return; }
    for (int k = 0; k < N_KEYS; k++) { uint32_t w[IR_WORDS]; ir_frame(k, w); if (!memcmp(w, (const void *)from, sizeof w)) pressed(k); }
}
void flash_range_erase(uint32_t at, size_t n) { memset(fake_flash + at, 0xFF, n); }
void flash_range_program(uint32_t at, const uint8_t *d, size_t n) { for (size_t i = 0; i < n; i++) fake_flash[at + i] &= d[i]; }

// ---- lwIP
static struct tcp_pcb pcbs[16];
struct udp_pcb { int fd; udp_fn f; void *arg; } udps[3];
static int n_udp;
static void nonblock(int fd) { fcntl(fd, F_SETFL, O_NONBLOCK); }
static struct sockaddr_in local(int p) { struct sockaddr_in s = {.sin_family = AF_INET, .sin_port = htons((uint16_t)p)}; s.sin_addr.s_addr = htonl(INADDR_LOOPBACK); return s; }
char *ip4addr_ntoa(const ip4_addr_t *x) { return inet_ntoa((struct in_addr){x->addr}); }
struct pbuf *pbuf_alloc(int l, u16_t n, int t) { struct pbuf *p = calloc(1, sizeof *p); p->tot_len = n; return p; }
void pbuf_free(struct pbuf *p) { free(p); }
void pbuf_take(struct pbuf *p, const void *d, u16_t n) { memcpy(p->d, d, n); }
u16_t pbuf_copy_partial(const struct pbuf *p, void *to, u16_t n, u16_t at) { n = n < p->tot_len - at ? n : (u16_t)(p->tot_len - at); memcpy(to, p->d + at, n); return n; }
static struct tcp_pcb *with(int fd) {
    for (int i = 0; i < 16; i++) if (!pcbs[i].used) { pcbs[i] = (struct tcp_pcb){.fd = fd, .used = true, .remote_ip = {0x0100007F}}; return &pcbs[i]; }
    return NULL;
}
struct tcp_pcb *tcp_new(void) { int fd = socket(AF_INET, SOCK_STREAM, 0); nonblock(fd); return with(fd); }
err_t tcp_bind(struct tcp_pcb *p, const ip_addr_t *x, u16_t n) {
    struct sockaddr_in s = local(port);
    int yes = 1;
    setsockopt(p->fd, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
    if (bind(p->fd, (struct sockaddr *)&s, sizeof s)) { perror("bind"); exit(1); }
    return ERR_OK;
}
struct tcp_pcb *tcp_listen_(struct tcp_pcb *p) { listen(p->fd, 8); p->listening = true; return p; }
err_t tcp_write(struct tcp_pcb *p, const void *d, u16_t n, u8_t flags) {
    if (write(p->fd, d, n) != n) return ERR_MEM;
    p->unsent += n;                             // told as sent at the next poll, as an ACK would
    return ERR_OK;
}
err_t tcp_close(struct tcp_pcb *p) { close(p->fd); p->used = false; return ERR_OK; }
void tcp_abort(struct tcp_pcb *p) { if (p->used) tcp_close(p); }
err_t tcp_connect(struct tcp_pcb *p, const ip_addr_t *x, u16_t n, conn_fn f) {
    struct sockaddr_in s = local(port + 3);
    connect(p->fd, (struct sockaddr *)&s, sizeof s);
    p->conn = f;
    p->connecting = true;
    return ERR_OK;
}
struct udp_pcb *udp_new(void) { struct udp_pcb *u = &udps[n_udp++]; u->fd = socket(AF_INET, SOCK_DGRAM, 0); nonblock(u->fd); return u; }
err_t udp_bind(struct udp_pcb *p, const ip_addr_t *x, u16_t n) { struct sockaddr_in s = local(n ? port + 2 : 0); return bind(p->fd, (struct sockaddr *)&s, sizeof s) ? ERR_VAL : ERR_OK; }
void udp_recv(struct udp_pcb *p, udp_fn f, void *arg) { p->f = f; p->arg = arg; }
err_t udp_sendto(struct udp_pcb *p, struct pbuf *b, const ip_addr_t *x, u16_t n) {
    struct sockaddr_in s = local(n == 7091 ? port + 1 : n);     // 7091: a broadcast; otherwise the asker's own port
    sendto(p->fd, b->d, b->tot_len, 0, (struct sockaddr *)&s, sizeof s);
    return ERR_OK;
}
void cyw43_arch_poll(void) {
    static uint8_t shown_[2][COLS];
    uint8_t now[2][COLS];
    if (a.menu && get_absolute_time() > a.menu_until) menu(0);
    bus_lines(&glass_bus, now);
    if (glass_bus.pending) { glass_bus.pending = false; if (memcmp(now, shown_, sizeof now)) { memcpy(shown_, now, sizeof now); printf("LCD "); for (int i = 0; i < 32; i++) printf("%02x", now[i / 16][i % 16]); printf("\n"); } }
    for (int i = 0; i < 16; i++) {
        struct tcp_pcb *p = &pcbs[i];
        if (!p->used) continue;
        if (p->listening) {
            int fd = accept(p->fd, NULL, NULL);
            if (fd >= 0) { nonblock(fd); int yes = 1; setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &yes, sizeof yes); struct tcp_pcb *n = with(fd); if (n) p->conn(NULL, n, ERR_OK); }
            continue;
        }
        struct pbuf *b = pbuf_alloc(0, 0, 0);
        ssize_t n = recv(p->fd, b->d, 1400, 0);
        int why = n < 0 ? errno : 0;            // the callbacks below change errno
        if (p->connecting) {
            struct sockaddr_in peer;
            socklen_t len = sizeof peer;
            if ((n >= 0 || why == EAGAIN || why == ENOTCONN) && getpeername(p->fd, (struct sockaddr *)&peer, &len)) { free(b); continue; }
            p->connecting = false;
            if (n < 0 && why != EAGAIN) { free(b); p->used = false; close(p->fd); if (p->err) p->err(p->arg, ERR_ABRT); continue; }
            p->conn(p->arg, p, ERR_OK);
        }
        if (n > 0) { b->tot_len = (u16_t)n; if (p->recv) p->recv(p->arg, p, b, ERR_OK); }
        else { free(b); if (n == 0 && p->recv) { p->recv(p->arg, p, NULL, ERR_OK); continue; } if (n < 0 && why != EAGAIN) { p->used = false; close(p->fd); if (p->err) p->err(p->arg, ERR_ABRT); continue; } }
        if (p->used && p->unsent) { u16_t k = p->unsent; p->unsent = 0; if (p->sent) p->sent(p->arg, p, k); }
    }
    for (int i = 0; i < n_udp; i++) {
        struct sockaddr_in s;
        socklen_t len = sizeof s;
        struct pbuf *b = pbuf_alloc(0, 0, 0);
        ssize_t n = recvfrom(udps[i].fd, b->d, 1400, 0, (struct sockaddr *)&s, &len);
        if (n <= 0) { free(b); continue; }
        b->tot_len = (u16_t)n;
        ip_addr_t from = {s.sin_addr.s_addr};
        udps[i].f(udps[i].arg, &udps[i], b, &from, ntohs(s.sin_port));
    }
    usleep(200);
}
int bridge(void);
int main(int argc, char **argv) {
    port = atoi(argv[1]);
    signal(SIGPIPE, SIG_IGN);
    setvbuf(stdout, NULL, _IOLBF, 0);
    memset(fake_flash, 0xFF, sizeof fake_flash);
    bus_init(&glass_bus);
    return bridge();
}
