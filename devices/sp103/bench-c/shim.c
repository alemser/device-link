// Sizes and small doors into core.c for test_parity.py and the benchmark's module.
#include "core.h"
size_t size_bus(void) { return sizeof(Bus); }
size_t size_amp(void) { return sizeof(Amp); }
size_t size_names(void) { return sizeof(Names); }
size_t size_vu(void) { return sizeof(Vu); }
size_t size_info(void) { return sizeof(Info); }
size_t size_log(void) { return sizeof(BusLog); }
bool bus_take(Bus *b, uint8_t out[2][COLS]) { bool p = b->pending; b->pending = false; bus_lines(b, out); return p; }
uint32_t bus_count(const Bus *b, int what) { return what == 0 ? b->writes : what == 1 ? b->reads : b->clears; }
bool amp_known(const Amp *a) { return a->screen != S_UNKNOWN; }
void log_clock(BusLog *g, uint32_t s, uint32_t ms) { g->clock = true; g->clock_s = s; g->clock_ms = ms; }
uint32_t log_count(const BusLog *g) { return g->n; }
size_t text(int what, const void *a, uint32_t now, char *out, size_t max) {
    Buf b = {out, 0, max, false};
    out[0] = 0;
    if (what == 0) amp_json(a, &b);
    if (what == 1) log_json(a, now, &b);
    if (what == 2) settings_json(a, &b);
    if (what == 3) fields_json(a, &b);
    if (what == 4) device_json(a, "SP103-TEST", "c0ffee00", &b);
    return b.cut ? 0 : b.n;
}
