#include "core.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <tgmath.h>

const char *const INPUTS[N_INPUTS] = {"PHONO", "TUNER", "TAPE/AUX", "CD", "DVD", "DAB"};
const char *const INPUT_IDS[N_INPUTS] = {"phono", "tuner", "tape_aux", "cd", "dvd", "dab"};
enum { STREAMING = 5 };         // DAB: the input wired to streaming

static int32_t since(uint32_t now, uint32_t at) { return (int32_t)(now - at); }

// ---- text
void put(Buf *b, const char *fmt, ...) {
    va_list a;
    va_start(a, fmt);
    int n = vsnprintf(b->p + b->n, b->max - b->n, fmt, a);
    va_end(a);
    if (n < 0 || b->n + (size_t)n >= b->max) { b->cut = true; b->n = b->max - 1; b->p[b->n] = 0; }
    else b->n += (size_t)n;
}

static void put_n(Buf *b, const char *s, size_t n) {
    if (b->n + n >= b->max) { b->cut = true; return; }
    memcpy(b->p + b->n, s, n);
    b->n += n;
    b->p[b->n] = 0;
}

void put_json(Buf *b, const char *s) {
    put_n(b, "\"", 1);
    for (; *s; s++) {
        uint8_t c = (uint8_t)*s;
        if (c == '"' || c == '\\') { put_n(b, "\\", 1); put_n(b, s, 1); }
        else if (c < 0x20) put(b, "\\u%04x", c);
        else put_n(b, s, 1);
    }
    put_n(b, "\"", 1);
}

static void put_hundredths(Buf *b, int v) {      // -2875 -> -28.75, as json.dumps writes the float
    int a = abs(v);
    if (a % 10) put(b, "%s%d.%02d", v < 0 ? "-" : "", a / 100, a % 100);
    else put(b, "%s%d.%d", v < 0 ? "-" : "", a / 100, a % 100 / 10);
}

// ---- hd44780.py
void bus_init(Bus *b) {
    memset(b, 0, sizeof *b);
    memset(b->lcd.ddram, ' ', sizeof b->lcd.ddram);
    b->lcd.inc = 1;
    b->lcd.on = true;
}

static void lcd_command(Lcd *l, uint8_t b) {
    if (b & 0x80) { l->addr = b & 0x7F; l->cgram_mode = false; }
    else if (b & 0x40) { l->cgram_mode = true; l->cgaddr = b & 0x3F; }
    else if (b & 0x20) { }                          // function set: the amp always uses 8 bits
    else if (b & 0x10) { if (b & 0x08) l->shift += b & 0x04 ? -1 : 1; }
    else if (b & 0x08) l->on = b & 0x04;
    else if (b & 0x04) l->inc = b & 0x02 ? 1 : -1;
    else if (b & 0x02) { l->addr = 0; l->shift = 0; l->cgram_mode = false; }
    else if (b & 0x01) {
        memset(l->ddram, ' ', sizeof l->ddram);
        l->addr = 0; l->shift = 0; l->inc = 1; l->cgram_mode = false;
    }
}

static void lcd_data(Lcd *l, uint8_t b) {
    if (l->cgram_mode) {
        l->cgram[l->cgaddr] = b & 0x1F;
        l->cgaddr = (l->cgaddr + 1) & 0x3F;
        return;
    }
    l->ddram[l->addr] = b;
    int a = l->addr + l->inc;                       // the HD44780 jumps from 0x27 to 0x40 and from 0x67 to 0x00
    if (a == 0x28) a = 0x40;
    else if (a == 0x68) a = 0;
    else if (a == 0x3F) a = 0x27;
    else if (a == -1) a = 0x67;
    l->addr = a & 0x7F;
}

void bus_feed(Bus *b, uint32_t word) {
    if (word & RW) { b->reads++; return; }
    uint8_t v = word >> DATA_SHIFT;
    if (word & RS) lcd_data(&b->lcd, v);
    else { b->clears += v == 1; lcd_command(&b->lcd, v); }
    b->writes++;
    b->pending = true;
}

void bus_lines(const Bus *b, uint8_t out[2][COLS]) {
    int s = b->lcd.shift % 40;
    if (s < 0) s += 40;
    for (int r = 0; r < 2; r++)
        for (int c = 0; c < COLS; c++) out[r][c] = b->lcd.ddram[(r ? 0x40 : 0) + (c + s) % 40];
}

void describe_word(uint32_t w, char *out, size_t max) {
    unsigned v = (w >> DATA_SHIFT) & 0xFF;
#define SAY(...) do { snprintf(out, max, __VA_ARGS__); return; } while (0)
    if (w & RW) SAY("%s", w & RS ? "read data" : "read busy flag");
    if (w & RS) {
        if (v == '\'') SAY("write \"'\"");
        if (v == '\\') SAY("write '\\\\'");
        if (v >= 0x20 && v < 0x7F) SAY("write '%c'", v);
        SAY("write 0x%02X", v);
    }
    if (v & 0x80) {
        unsigned a = v & 0x7F;
        if (a % 0x40 < 40) SAY("set DDRAM address 0x%02X (line %u, col %u)", a, a / 0x40 + 1, a % 0x40 + 1);
        SAY("set DDRAM address 0x%02X", a);
    }
    if (v & 0x40) SAY("set CGRAM address 0x%02X (char %u, row %u)", v & 0x3F, (v >> 3) & 7, v & 7);
    if (v & 0x20) SAY("function set (%d bits, %d lines)", v & 0x10 ? 8 : 4, v & 0x08 ? 2 : 1);
    if (v & 0x10) SAY("shift %s %s", v & 0x08 ? "display" : "cursor", v & 0x04 ? "right" : "left");
    if (v & 0x08) SAY("display %s, cursor %s, blink %s", v & 4 ? "on" : "off", v & 2 ? "on" : "off", v & 1 ? "on" : "off");
    if (v & 0x04) SAY("entry mode (%s%s)", v & 0x02 ? "increment" : "decrement", v & 0x01 ? ", shift" : "");
    if (v & 0x02) SAY("return home");
    if (v & 0x01) SAY("clear display");
    SAY("command 0x00");
#undef SAY
}

// ---- a display line, trimmed
typedef struct { const uint8_t *p; int n; } Span;
static Span rtrim(Span s) { while (s.n && s.p[s.n - 1] == ' ') s.n--; return s; }
static Span trim(Span s) { s = rtrim(s); while (s.n && *s.p == ' ') { s.p++; s.n--; } return s; }
static bool is(Span s, const char *t) { return s.n == (int)strlen(t) && !memcmp(s.p, t, (size_t)s.n); }
static bool begins(Span s, const char *t) { int n = (int)strlen(t); return s.n >= n && !memcmp(s.p, t, (size_t)n); }
static Span whole(const uint8_t *l) { return (Span){l, COLS}; }
static Span from(Span s, int n) { return (Span){s.p + n, s.n - n}; }

// ---- names.py
void names_default(Names *c) { memset(c, 0, sizeof *c); }

static void pad(uint8_t out[COLS], const char *text, bool center) {
    int n = (int)strlen(text);
    memset(out, ' ', COLS);
    memcpy(out + (center ? (COLS - n) / 2 : 0), text, (size_t)n);
}

static bool is_boot(const uint8_t l[2][COLS]) { return is(trim(whole(l[0])), "ACOUSTIC") && is(trim(whole(l[1])), "SOLUTIONS"); }
static bool is_about(const uint8_t l[2][COLS]) { return is(trim(whole(l[0])), "Amplifier SP103") && begins(trim(whole(l[1])), "SW version "); }
static int input_of(Span s) { for (int i = 0; i < N_INPUTS; i++) if (is(s, INPUTS[i])) return i; return -1; }

void rewrite(const uint8_t in[2][COLS], const Names *c, const char *stream, uint8_t out[2][COLS]) {
    memcpy(out, in, 2 * COLS);
    if (begins(whole(in[0]), "Volume ")) {
        int i = input_of(rtrim(whole(in[1])));
        if (i == STREAMING && stream) pad(out[1], stream, false);
        else if (i >= 0 && c->inputs[i][0]) pad(out[1], c->inputs[i], false);
        return;
    }
    const char (*t)[TEXT_MAX + 1] = is_boot(in) ? c->boot : is_about(in) ? c->about : NULL;
    for (int r = 0; t && r < 2; r++) if (t[r][0]) pad(out[r], t[r], true);
}

// ---- amp_state.py
static const char *const SCREENS[] = {NULL, "unknown", "normal", "volume", "bass", "treble", "balance", "loudness", "speakers", "boot", "about", "standby"};

void amp_init(Amp *a) {
    memset(a, 0, sizeof *a);
    a->input = a->loudness = a->speakers = -1;
    a->volume = a->bass = a->treble = a->balance = NOT_SET;
    a->temperature = INT32_MIN;
}

// "-28.75 dB" -> -2875; NOT_SET if it does not read so
static int decibels(Span s) {
    s = rtrim(s);
    if (s.n < 3 || memcmp(s.p + s.n - 3, " dB", 3)) return NOT_SET;
    s.n -= 3;
    s = trim(s);
    bool minus = s.n && *s.p == '-';
    if (minus || (s.n && *s.p == '+')) s = from(s, 1);
    int v = 0, places = -1, digits = 0;
    for (; s.n; s = from(s, 1)) {
        if (*s.p == '.' && places < 0) { places = 0; continue; }
        if (*s.p < '0' || *s.p > '9' || places == 2 || digits > 4) return NOT_SET;
        v = v * 10 + *s.p - '0';
        digits++;
        if (places >= 0) places++;
    }
    if (!digits) return NOT_SET;
    for (places = places < 0 ? 0 : places; places < 2; places++) v *= 10;
    return v > 30000 ? NOT_SET : minus ? -v : v;
}

static bool is_step(int v, int lo, int hi) { return v != NOT_SET && v >= lo && v <= hi && v % 125 == 0; }

static bool bar(const uint8_t *l, int *left, int *right) {
    if (l[7] != '<' || l[8] != '>') return false;
    int nl = 0, nr = 0, boxes = 0;
    for (int c = 0; c < COLS; c++) {
        if (c == 7 || c == 8) continue;
        if (l[c] != 0 && l[c] != ' ') return false;
        boxes += l[c] == 0;
    }
    while (nl < 7 && l[6 - nl] == 0) nl++;
    while (nr < 7 && l[9 + nr] == 0) nr++;
    *left = nl; *right = nr;
    return boxes == nl + nr;
}

static int choice(const uint8_t *l) {               // 1 ON, 0 OFF, -1 neither
    int a = -1, b = -1;
    for (int c = 0; c < COLS; c++) {
        if (l[c] == '<') { if (a >= 0) return -1; a = c; }
        if (l[c] == '>') { if (b >= 0) return -1; b = c; }
    }
    if (a < 0 || b < a) return -1;
    Span chosen = trim((Span){l + a + 1, b - a - 1}), before = trim((Span){l, a}), after = trim((Span){l + b + 1, COLS - b - 1});
    if (before.n && after.n) return -1;
    Span rest = before.n ? before : after;
    if (is(chosen, "ON") && is(rest, "OFF")) return 1;
    if (is(chosen, "OFF") && is(rest, "ON")) return 0;
    return -1;
}

// What a complete screen shows, written over `v`: only the fields that screen has
static int parse(const uint8_t l[2][COLS], Amp *v) {
    Span l1 = whole(l[0]), l2 = whole(l[1]);
    int nl, nr;
    if (begins(l1, "Volume ")) {
        int db = decibels(from(l1, 7));
        if (!is_step(db, -7875, 0)) return S_UNKNOWN;
        Span name = rtrim(l2);
        int i = input_of(name);
        for (int c = 0; i < 0 && c < name.n; c++) if (name.p[c]) return S_UNKNOWN;
        v->volume = (int16_t)db;
        if (i < 0) return S_VOLUME;
        v->input = (int8_t)i;
        return S_NORMAL;
    }
    for (int t = 0; t < 2; t++) {
        const char *word = t ? "Treble" : "Bass";
        int n = (int)strlen(word);
        if (!begins(l1, word) || l1.p[n] != ' ') continue;
        int db = decibels(from(l1, n));
        if (db == NOT_SET || db % 100 || abs(db) > 1400 || !bar(l[1], &nl, &nr)) return S_UNKNOWN;
        db /= 100;
        if (nl != (db < 0 ? -db / 2 : 0) || nr != (db > 0 ? db / 2 : 0)) return S_UNKNOWN;
        *(t ? &v->treble : &v->bass) = (int16_t)db;
        return t ? S_TREBLE : S_BASS;
    }
    if (begins(l1, "Balance")) {
        if (!bar(l[1], &nl, &nr)) return S_UNKNOWN;
        if (is(rtrim(l1), "Balance <level>")) {
            if (nl || nr) return S_UNKNOWN;
            v->balance = 0; v->side = 0;
            return S_BALANCE;
        }
        int db = decibels(from(l1, 7));
        if (!is_step(db, -7875, -125) || (nl && nr) || nl + nr != -db / 500) return S_UNKNOWN;
        v->balance = (int16_t)db;
        v->side = nl ? 'L' : nr ? 'R' : 0;
        return S_BALANCE;
    }
    bool loud = is(trim(l1), "Loudness");
    if (loud || is(trim(l1), "Speakers")) {
        int on = choice(l[1]);
        if (on < 0) return S_UNKNOWN;
        *(loud ? &v->loudness : &v->speakers) = (int8_t)on;
        return loud ? S_LOUDNESS : S_SPEAKERS;
    }
    if (is_boot(l)) return S_BOOT;
    if (is_about(l)) {
        Span s = from(trim(l2), 11);
        memset(v->firmware, 0, sizeof v->firmware);
        memcpy(v->firmware, s.p, (size_t)s.n);
        return S_ABOUT;
    }
    return S_UNKNOWN;
}

static bool rename_input(Amp *a, const Names *c) {
    if (a->input < 0) return false;
    const char *name = c->inputs[a->input][0] ? c->inputs[a->input] : INPUTS[a->input];
    if (!strcmp(name, a->name)) return false;
    strcpy(a->name, name);
    return true;
}

bool amp_update(Amp *a, const uint8_t l[2][COLS], const Names *c, uint32_t now, bool cleared) {
    Amp v = *a;
    v.screen = (uint8_t)parse(l, &v);
    if (!cleared && !trim(whole(l[0])).n && !trim(whole(l[1])).n) v.screen = S_STANDBY;
    v.power = v.screen == S_STANDBY ? P_STANDBY : v.screen != S_UNKNOWN ? P_ON : a->power;
    if (a->power == P_STANDBY && v.power == P_ON && v.screen != S_SPEAKERS) v.speakers = 1;    // measured 2026-11-06
    memcpy(v.lcd, l, sizeof v.lcd);
    v.lcd_seen = true;
    bool changed = v.input != a->input;             // two inputs may carry one name: the id still changed
    changed |= rename_input(&v, c);
    changed |= memcmp(v.lcd, a->lcd, sizeof v.lcd) || !a->lcd_seen || v.screen != a->screen || v.power != a->power
        || v.volume != a->volume || v.bass != a->bass || v.treble != a->treble || v.balance != a->balance
        || v.side != a->side || v.loudness != a->loudness || v.speakers != a->speakers || strcmp(v.firmware, a->firmware);
    *a = v;
    if (changed) { a->version++; a->updated_at = now; a->updated = true; }
    return changed;
}

bool amp_names(Amp *a, const Names *c, uint32_t now) {
    if (!rename_input(a, c)) return false;
    a->version++; a->updated_at = now; a->updated = true;
    return true;
}

bool amp_temperature(Amp *a, int celsius) {
    if (celsius == a->temperature) return false;
    a->temperature = celsius;
    a->version++;
    return true;
}

static void put_lcd(Buf *b, const uint8_t l[2][COLS], bool seen) {
    put(b, "[");
    for (int r = 0; r < 2; r++) {
        char text[3 * COLS + 1];
        int n = 0;
        for (int c = 0; seen && c < COLS; c++) {
            uint8_t v = l[r][c];
            const char *s = v == 0 ? "\u25a0" : "\u00b7";
            if (v >= ' ' && v <= '~') text[n++] = (char)v;
            else { size_t k = strlen(s); memcpy(text + n, s, k); n += (int)k; }
        }
        text[n] = 0;
        put(b, "%s", r ? ", " : "");
        put_json(b, text);
    }
    put(b, "]");
}

static const char *tri(int v) { return v < 0 ? "null" : v ? "true" : "false"; }

void amp_json(const Amp *a, Buf *b) {
    put(b, "{\"power\": %s, \"volume_db\": ", a->power == P_ON ? "\"on\"" : a->power ? "\"standby\"" : "null");
    if (a->volume == NOT_SET) put(b, "null"); else put_hundredths(b, a->volume);
    if (a->input < 0) put(b, ", \"input\": null, \"input_id\": null, \"input_name\": null");
    else { put(b, ", \"input\": \"%s\", \"input_id\": \"%s\", \"input_name\": ", INPUTS[a->input], INPUT_IDS[a->input]); put_json(b, a->name); }
    for (int t = 0; t < 2; t++) {
        int v = t ? a->treble : a->bass;
        put(b, ", \"%s_db\": ", t ? "treble" : "bass");
        if (v == NOT_SET) put(b, "null"); else put(b, "%d", v);
    }
    put(b, ", \"balance\": ");
    if (a->balance == NOT_SET) put(b, "null");
    else {
        if (a->side) put(b, "{\"side\": \"%c\", \"db\": ", a->side); else put(b, "{\"side\": null, \"db\": ");
        put_hundredths(b, a->balance);
        put(b, "}");
    }
    put(b, ", \"loudness\": %s, \"speakers\": %s, \"screen\": ", tri(a->loudness), tri(a->speakers));
    if (a->screen) put(b, "\"%s\"", SCREENS[a->screen]); else put(b, "null");
    put(b, ", \"firmware\": ");
    if (a->firmware[0]) put_json(b, a->firmware); else put(b, "null");
    put(b, ", \"lcd\": ");
    put_lcd(b, a->lcd, a->lcd_seen);
    if (a->updated) put(b, ", \"updated_at\": %lu", (unsigned long)a->updated_at); else put(b, ", \"updated_at\": null");
    if (a->temperature == INT32_MIN) put(b, ", \"temperature_c\": null"); else put(b, ", \"temperature_c\": %d.0", a->temperature);
    put(b, ", \"version\": %lu}", (unsigned long)a->version);
}

// ---- source.py
uint32_t source_target(Source *s, uint32_t now) {
    if (s->ip && since(now, s->heard_at) >= 15000) s->ip = 0;
    return s->ip;
}

bool source_heard(Source *s, uint32_t ip, uint32_t now) {
    if (!s->ip) { s->ip = ip; s->found++; }
    if (ip != s->ip) return false;
    s->heard_at = now;
    s->heard = true;
    return true;
}

// ---- vu.py: the constants are explained there
static const real FALL_S = (real)0.5, PEAK_FALL_S = 1, SPAN = 20, HEADROOM = 5, TOP_LOW = -40, TOP_HIGH = 0, CLIP_DB = -1, SILENT = -100;
const char *const LAYOUTS[N_LAYOUTS] = {"bars", "deck", "scale", "kx393", "history"};
const char *const LAYOUT_NAMES[N_LAYOUTS] = {"Thin bars", "Cassette deck", "Printed scale", "Yamaha KX-393", "Level history"};
const uint8_t BT_GLYPH[8] = {0x04, 0x06, 0x15, 0x0E, 0x0E, 0x15, 0x06, 0x04};
#define MID(b) 0, b, b, b, b, b, b, 0
#define ALL(b) b, b, b, b, b, b, b, b
#define TICK_ROW 0, 0, 0, 0, 0, 0, 0, 4
#define HALF(l, r) l, l, l, 0, r, r, r, 0
#define NONE8 ALL(0)
static const uint8_t GLYPHS[N_LAYOUTS][64] = {
    {MID(0x10), MID(0x18), MID(0x1C), MID(0x1E), MID(0x1F), ALL(0x04), TICK_ROW, ALL(0x1F)},
    {MID(0x18), MID(0x1B), MID(0x03), ALL(0x18), ALL(0x1B), ALL(0x03), TICK_ROW, NONE8},
    {HALF(0, 0x18), HALF(0, 0x1B), HALF(0x18, 0), HALF(0x18, 0x18), HALF(0x18, 0x1B), HALF(0x1B, 0), HALF(0x1B, 0x18), HALF(0x1B, 0x1B)},
    {0, 30, 30, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 30, 30, 0, 0, 30, 30, 0, 0, 30, 30, 0,
     30, 30, 30, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 30, 30, 30, 30, 30, 30, 0, 0, 30, 30, 30, NONE8, NONE8},
    {0, 0, 0, 0, 0, 0, 31, 31, 0, 0, 0, 31, 31, 0, 31, 31, 31, 31, 0, 31, 31, 0, 31, 31, NONE8, NONE8, NONE8, NONE8, NONE8},
};
static const int8_t KX_DB[COLS] = {-30, -25, -20, -17, -14, -12, -10, -8, -6, -4, -2, 0, 2, 4, 6, 8};

const uint8_t *vu_glyphs(uint8_t layout) { return GLYPHS[layout]; }

static int px(const Vu *v, real db, int steps) {
    real x = (db - v->floor) * steps / (v->top - v->floor);
    int n = (int)rint(x);
    return n < 0 ? 0 : n > steps ? steps : n;
}

void vu_init(Vu *v) {
    memset(v, 0, sizeof *v);
    v->l.level = v->l.peak = v->r.level = v->r.peak = SILENT;
    vu_configure(v, false, V_BARS);
}

void vu_configure(Vu *v, bool on, uint8_t layout) {
    v->on = on;
    v->layout = layout;
    memset(v->history, 0, sizeof v->history);
    v->have_column = false;
    v->top = TOP_LOW;
    v->floor = v->top - SPAN;
    static const int8_t TICKS[] = {-30, -20, -10, -6, -3};
    int per = layout == V_DECK ? 2 : 5;
    v->ticks = 0;
    for (size_t i = 0; i < sizeof TICKS; i++) {
        int p = v->top + TICKS[i] > v->floor ? px(v, v->top + TICKS[i], 15 * per) : 0;
        if (p > 0) v->ticks |= (uint16_t)(1u << ((p - 1) / per));
    }
    static const struct { int8_t d; const char *t; } MARKS[] = {{0, "0"}, {-20, "20"}, {-10, "10"}, {-30, "30"}, {-6, "6"}, {-3, "3"}};
    uint8_t ruler[COLS + 2];
    memset(ruler, ' ', sizeof ruler);
    for (size_t i = 0; i < sizeof MARKS / sizeof *MARKS; i++) {
        if (MARKS[i].d < -SPAN) continue;
        int n = (int)strlen(MARKS[i].t), c = (int)((MARKS[i].d + SPAN) * 15 / SPAN + (real)0.5);
        c = 1 + (c > COLS - n ? COLS - n : c);
        bool free_ = true;
        for (int k = c - 1; k <= c + n; k++) free_ &= ruler[k] == ' ';
        if (free_) memcpy(ruler + c, MARKS[i].t, (size_t)n);
    }
    memcpy(v->ruler, ruler + 1, COLS);
    if (!on) v->have_frame = false;
}

static real decibel(float rms) {
    if (!(rms > 1e-5f)) return SILENT;
    return 20 * log10((real)rms);
}

static void meter_feed(Meter *m, real db, real dt_s, uint32_t now) {
    real low = m->level - SPAN / FALL_S * dt_s;
    m->level = db >= m->level ? db : db > low ? db : low;
    if (m->level >= m->peak) { m->peak = m->level; m->hold_until = now + 1000; }
    else if (since(now, m->hold_until) > 0) {
        low = m->peak - SPAN / PEAK_FALL_S * dt_s;
        m->peak = m->level > low ? m->level : low;
    }
    if (db > CLIP_DB) m->clip_until = now + 1000;
    m->clip = since(m->clip_until, now) > 0;
}

bool vu_packet(Vu *v, const uint8_t *d, size_t n, uint32_t now) {
    if (n != 12 || memcmp(d, "VU\x01", 3)) return false;
    float left, right;
    memcpy(&left, d + 4, 4);
    memcpy(&right, d + 8, 4);
    int dt = v->have_frame ? since(now, v->last_frame) : 46;
    dt = dt < 10 && v->have_frame ? 10 : dt > 200 ? 200 : dt;
    real dt_s = (real)dt / 1000, l = decibel(left), r = decibel(right), loud = l > r ? l : r;
    v->programme = d[3] & 1;
    if (v->programme) {
        real want = loud + HEADROOM, low = v->top - dt_s;   // it falls 1 dB a second
        real top = want > v->top ? want : want > low ? want : low;
        v->top = top < TOP_LOW ? TOP_LOW : top > TOP_HIGH ? TOP_HIGH : top;
        v->floor = v->top - SPAN;
    }
    meter_feed(&v->l, l, dt_s, now);
    meter_feed(&v->r, r, dt_s, now);
    if (v->layout == V_HISTORY) {
        int lit = loud > CLIP_DB ? 6 : px(v, loud, 6);
        if (!v->have_column || since(now, v->column_at) >= 200) {
            v->have_column = true;
            v->column_at = now;
            memmove(v->history, v->history + 1, COLS - 1);
            v->history[15] = (uint8_t)lit;
        } else if (lit > v->history[15]) v->history[15] = (uint8_t)lit;
    }
    v->last_frame = now;
    v->have_frame = true;
    v->frames++;
    return true;
}

bool vu_active(const Vu *v, uint32_t now) { return v->on && v->programme && v->have_frame && since(now, v->last_frame) < 1000; }

static void row_bars(const Vu *v, const Meter *m, char label, uint8_t *out) {
    int lv = px(v, m->level, 75), pk = px(v, m->peak, 75), cell = pk > lv ? (pk - 1) / 5 : -1;
    *out++ = (uint8_t)label;
    for (int c = 0; c < 15; c++) {
        int f = lv - 5 * c;
        out[c] = c == 14 && m->clip ? 7 : f >= 5 ? 4 : f > 0 ? (uint8_t)(f - 1) : c == cell ? 5 : v->ticks >> c & 1 ? 6 : ' ';
    }
}

static void row_deck(const Vu *v, const Meter *m, char label, uint8_t *out) {
    int lv = px(v, m->level, 30), pk = px(v, m->peak, 30);
    if (pk <= lv) pk = 0;
    *out++ = (uint8_t)label;
    for (int c = 0; c < 15; c++) {
        bool clip = c == 14 && m->clip, a = lv >= 2 * c + 1 || pk == 2 * c + 1 || clip, b = lv >= 2 * c + 2 || pk == 2 * c + 2 || clip;
        out[c] = a || b ? (uint8_t)((c >= 12 ? 3 : 0) + (a && b ? 1 : a ? 0 : 2)) : v->ticks >> c & 1 ? 6 : ' ';
    }
}

static int half(int lv, int pk, int c) {
    int s = lv - 2 * c;
    s = s < 0 ? 0 : s > 2 ? 2 : s;
    if (s || pk <= lv || (pk - 1) / 2 != c) return s;
    return pk % 2 ? 1 : 2;
}

static uint16_t kx_lit(const Vu *v, const Meter *m) {
    real zero = v->top - 10;
    int lv = 0, pk = 0;
    for (int i = 0; i < COLS; i++) { lv += m->level >= zero + KX_DB[i]; pk += m->peak >= zero + KX_DB[i]; }
    uint32_t lit = (1u << lv) - 1;
    if (pk > lv) lit |= 1u << (pk - 1);
    if (m->clip) lit |= 1u << 15;
    return (uint16_t)lit;
}

void vu_lines(const Vu *v, uint8_t out[2][COLS]) {
    if (v->layout == V_HISTORY) {
        for (int c = 0; c < COLS; c++) {
            int n = v->history[c];
            out[0][c] = n > 3 ? (uint8_t)(n - 4) : ' ';
            out[1][c] = n ? (uint8_t)((n < 3 ? n : 3) - 1) : ' ';
        }
    } else if (v->layout == V_SCALE) {
        int l = px(v, v->l.level, 32), r = px(v, v->r.level, 32), pl = px(v, v->l.peak, 32), pr = px(v, v->r.peak, 32);
        for (int c = 0; c < COLS; c++) {
            int a = half(l, pl, c), b = half(r, pr, c);
            out[0][c] = a || b ? (uint8_t)(3 * a + b - 1) : ' ';
        }
        memcpy(out[1], v->ruler, COLS);
        if (v->l.clip || v->r.clip) out[1][15] = 255;
    } else if (v->layout == V_KX393) {
        uint16_t l = kx_lit(v, &v->l), r = kx_lit(v, &v->r);
        for (int c = 0; c < COLS; c++) {
            bool a = l >> c & 1, b = r >> c & 1;
            out[0][c] = a || b ? (uint8_t)((KX_DB[c] > 0 ? 3 : 0) + (a && b ? 2 : b ? 1 : 0)) : ' ';
        }
        memcpy(out[1], "30 17 10 4 0 4 8", COLS);
    } else {
        void (*row)(const Vu *, const Meter *, char, uint8_t *) = v->layout == V_DECK ? row_deck : row_bars;
        row(v, &v->l, 'L', out[0]);
        row(v, &v->r, 'R', out[1]);
    }
}

// ---- info.py, screens.py
bool info_packet(Info *i, const uint8_t *d, size_t n, uint32_t now) {
    if (n < 4 || memcmp(d, "NP\x01", 3)) return false;
    for (size_t k = 4; k < n; k++) if (d[k] > 126) return false;
    char f[5][24] = {{0}};
    int field = 0;
    size_t len = 0;
    for (size_t k = 4; k < n; k++) {
        if (d[k] == 0x1F) { field++; len = 0; continue; }
        if (field >= 11 && field < 16 && len < 23) f[field - 11][len++] = (char)d[k];     // "stream" is the 12th
    }
    if (memcmp(f, i->f, sizeof f)) { i->seq++; memcpy(i->f, f, sizeof f); }
    i->playing = d[3] & 1;
    i->last = now;
    i->have = true;
    i->packets++;
    return true;
}

const char *info_label(const Info *i, uint32_t now) {
    if (!i->have || since(now, i->last) >= 15000) return NULL;
    return !strcmp(i->f[0], "airplay") ? "AirPlay" : !strcmp(i->f[0], "bluetooth") ? "\x07 Bluetooth" : NULL;
}

// ---- buslog.py
void log_clear(BusLog *g, const Bus *bus, uint32_t now) {
    g->bus = bus;
    g->n = g->screens = g->unknown = g->last_screen = g->max_gap = g->max_batch = 0;
    g->since = now;
    g->polled = false;
    g->base[0] = bus->writes; g->base[1] = bus->reads; g->base[2] = bus->clears;
}

void log_poll(BusLog *g, uint32_t now, uint32_t count) {
    if (g->polled && now - g->last_poll > g->max_gap) g->max_gap = now - g->last_poll;
    g->last_poll = now;
    g->polled = true;
    if (count > g->max_batch) g->max_batch = count;
}

void log_add(BusLog *g, uint32_t now, uint32_t word) {
    uint32_t i = g->n++ % LOG_SIZE;
    g->words[i] = (uint16_t)word;
    g->ticks[i] = now;
}

void log_screen(BusLog *g, uint32_t now, bool known) { g->screens++; g->unknown += !known; g->last_screen = now; }

static void wall(const BusLog *g, uint32_t t, int tz_min, char out[32]) {
    out[0] = 0;
    if (!g->clock) return;
    int64_t ms = (int64_t)g->clock_s * 1000 + since(t, g->clock_ms) + (int64_t)tz_min * 60000, s = ms / 1000;
    int64_t days = s / 86400, z = days + 719468, era = z / 146097, doe = z - era * 146097;
    int64_t yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365, doy = doe - (365 * yoe + yoe / 4 - yoe / 100), mp = (5 * doy + 2) / 153;
    int day = (int)(doy - (153 * mp + 2) / 5 + 1), month = (int)(mp < 10 ? mp + 3 : mp - 9), sec = (int)(s % 86400);
    snprintf(out, 32, "%04d-%02d-%02d %02d:%02d:%02d.%03d", (int)(yoe + era * 400 + (month <= 2)) % 10000, month % 100, day % 100,
             sec / 3600, sec / 60 % 60, sec % 60, (int)(ms % 1000));
}

void log_json(const BusLog *g, uint32_t now, Buf *b) {
    uint32_t kept = g->n < LOG_SIZE ? g->n : LOG_SIZE;
    char t[32];
    wall(g, now, 0, t);
#define U(x) (unsigned long)(x)
    put(b, "{\"since_s\": %lu, \"words\": %lu, \"writes\": %lu, \"reads\": %lu, \"power_ons\": %lu, \"screens\": %lu, \"unknown_screens\": %lu, ",
        U((now - g->since) / 1000), U(g->n), U(g->bus->writes - g->base[0]), U(g->bus->reads - g->base[1]), U(g->bus->clears - g->base[2]), U(g->screens), U(g->unknown));
    if (g->last_screen) put(b, "\"last_screen_s\": %lu, ", U((now - g->last_screen) / 1000)); else put(b, "\"last_screen_s\": null, ");
    put(b, "\"max_gap_ms\": %lu, \"max_batch\": %lu, \"maybe_lost\": %s, \"log_words\": %lu, \"log_size\": %d, \"log_span_s\": %lu, \"clock\": ",
        U(g->max_gap), U(g->max_batch), g->max_batch >= 3000 ? "true" : "false", U(kept), LOG_SIZE,
        U(kept ? (now - g->ticks[(g->n - kept) % LOG_SIZE]) / 1000 : 0));
#undef U
    if (t[0]) put_json(b, t); else put(b, "null");
    uint8_t l[2][COLS];
    bus_lines(g->bus, l);
    put(b, ", \"lcd\": ");
    put_lcd(b, l, true);
    put(b, "}");
}

size_t log_csv(const BusLog *g, uint32_t *k, uint32_t end, int tz_min, char *out, size_t max) {
    size_t n = 0;
    while (*k < end) {
        if (g->n > LOG_SIZE && *k < g->n - LOG_SIZE) *k = g->n - LOG_SIZE;      // overwritten meanwhile
        if (*k >= end || max - n < 128) break;
        uint32_t w = g->words[*k % LOG_SIZE], t = g->ticks[*k % LOG_SIZE];
        char time_[32], what[64], quoted[80];
        wall(g, t, tz_min, time_);
        describe_word(w, what, sizeof what);
        size_t q = 0;
        for (const char *s = what; *s && q < sizeof quoted - 2; s++) { if (*s == '"') quoted[q++] = '"'; quoted[q++] = *s; }
        quoted[q] = 0;
        n += (size_t)snprintf(out + n, max - n, "%s,%lu,%d,%d,%02X,\"%s\"\n", time_, (unsigned long)t, (w & RS) > 0, (w & RW) > 0,
                              (unsigned)(w >> DATA_SHIFT) & 0xFF, quoted);
        ++*k;
    }
    return n;
}

// ---- ir_codes.py
const char *const KEYS[N_KEYS] = {"power_toggle", "volume_up", "volume_down", "bass", "treble", "select_phono", "select_tuner",
    "select_tape_aux", "select_cd", "select_dvd", "select_dab"};
static const uint8_t CODES[N_KEYS] = {0x77, 0x7F, 0x7B, 0x6F, 0x73, 0x63, 0x57, 0x5B, 0x67, 0x6B, 0x5F};

int key_find(const char *name) { for (int i = 0; name && i < N_KEYS; i++) if (!strcmp(KEYS[i], name)) return i; return -1; }

int ir_frame(int key, uint32_t out[IR_WORDS]) {
    const uint8_t bytes[5] = {0x20, 0xE1, 0xDB, CODES[key], (uint8_t)~CODES[key]};
    uint32_t *w = out, us = 0;
    *w++ = 9030; *w++ = 4470;
    for (int i = 0; i < 40; i++) { *w++ = 600; *w++ = bytes[i / 8] >> (i % 8) & 1 ? 1665 : 545; }
    static const uint16_t END[] = {600, 1665, 600, 1665, 600, 22750, 9030, 4470, 600, 1000};
    for (int i = 0; i < 10; i++) *w++ = END[i];
    for (int i = 0; i < IR_WORDS; i++) us += out[i];
    return (int)(us / 1000 + 10);
}

// ---- JSON coming in: one flat object, or the fields of one
typedef struct { const char *p, *end; } In;
static void blank(In *i) { while (i->p < i->end && strchr(" \t\r\n", *i->p) && *i->p) i->p++; }
static bool take(In *i, char c) { blank(i); if (i->p < i->end && *i->p == c) { i->p++; return true; } return false; }

static int hex4(In *i) {
    int v = 0;
    if (i->end - i->p < 4) return -1;
    for (int k = 0; k < 4; k++) {
        char c = *i->p++;
        int d = c >= '0' && c <= '9' ? c - '0' : (c | 32) >= 'a' && (c | 32) <= 'f' ? (c | 32) - 'a' + 10 : -1;
        if (d < 0) return -1;
        v = v * 16 + d;
    }
    return v;
}

// A string into out (cut at max, *cut told). False: not a string
static bool string(In *i, char *out, size_t max) {
    size_t n = 0;
    if (!take(i, '"')) return false;
    while (i->p < i->end && *i->p != '"') {
        char u[4];
        int k = 1;
        u[0] = *i->p++;
        if (u[0] == '\\') {
            if (i->p >= i->end) return false;
            char c = *i->p++;
            const char *at = strchr("bfnrt", c);
            if (c == 'u') {
                int v = hex4(i);
                if (v < 0) return false;
                if (v < 0x80) u[0] = (char)v;
                else if (v < 0x800) { u[0] = (char)(0xC0 | v >> 6); u[1] = (char)(0x80 | (v & 63)); k = 2; }
                else { u[0] = (char)(0xE0 | v >> 12); u[1] = (char)(0x80 | (v >> 6 & 63)); u[2] = (char)(0x80 | (v & 63)); k = 3; }
            } else u[0] = at ? "\b\f\n\r\t"[at - "bfnrt"] : c;
        }
        if (n + (size_t)k < max) { memcpy(out + n, u, (size_t)k); n += (size_t)k; }
    }
    if (i->p >= i->end) return false;
    i->p++;
    out[n] = 0;
    return true;
}

enum { J_BAD, J_STRING, J_TRUE, J_FALSE, J_OTHER };
static int value(In *i, char *out, size_t max) {
    blank(i);
    if (i->p >= i->end) return J_BAD;
    if (*i->p == '"') return string(i, out, max) ? J_STRING : J_BAD;
    if (*i->p == '{' || *i->p == '[') {
        int depth = 0;
        char skip[4];
        do {
            blank(i);
            if (i->p >= i->end) return J_BAD;
            if (*i->p == '"') { if (!string(i, skip, sizeof skip)) return J_BAD; continue; }
            if (*i->p == '{' || *i->p == '[') depth++;
            if (*i->p == '}' || *i->p == ']') depth--;
            i->p++;
        } while (depth);
        return J_OTHER;
    }
    const char *s = i->p;
    while (i->p < i->end && !strchr(",}] \t\r\n", *i->p)) i->p++;
    size_t n = (size_t)(i->p - s);
    if (n == 4 && !memcmp(s, "true", 4)) return J_TRUE;
    if (n == 5 && !memcmp(s, "false", 5)) return J_FALSE;
    if (n == 4 && !memcmp(s, "null", 4)) return J_OTHER;
    return n && strchr("-0123456789", *s) ? J_OTHER : J_BAD;
}

bool announce_read(const char *d, size_t n, char *name, size_t max, uint32_t *seq) {
    static const char MARK[] = "DEVICELINK!";
    if (n < sizeof MARK - 1 || memcmp(d, MARK, sizeof MARK - 1)) return false;
    In i = {d + sizeof MARK - 1, d + n};
    char key[16], text[48];
    bool playing = false, named = false;
    if (!take(&i, '{')) return false;
    do {
        if (!string(&i, key, sizeof key) || !take(&i, ':')) return false;
        blank(&i);
        const char *at = i.p;
        int t = value(&i, text, sizeof text);
        if (t == J_BAD) return false;
        if (!strcmp(key, "name") && t == J_STRING) { snprintf(name, max, "%s", text); named = true; }
        if (!strcmp(key, "event") && t == J_STRING) playing = !strcmp(text, "playing");
        if (!strcmp(key, "seq") && t == J_OTHER) *seq = (uint32_t)strtoul(at, NULL, 10);
    } while (take(&i, ','));
    return playing && named;
}

// ---- settings.py
enum { F_TEXT, F_LINK, F_BOOL, F_LAYOUT };
typedef struct { char id[24], label[48], placeholder[20]; const char *group, *hint; uint8_t type; void *at; } Field;
enum { N_FIELDS = 2 * N_INPUTS + 8 };
static const char LINKED[] = "Linked devices";

static void field(Names *c, int n, Field *f) {
    static const char *const LINES[4] = {"ACOUSTIC", "SOLUTIONS", "Amplifier SP103", "SW version 1.0"};
    memset(f, 0, sizeof *f);
#define SET(where, ...) snprintf(f->where, sizeof f->where, __VA_ARGS__)
    if (n < N_INPUTS) {
        SET(id, "inputs.%s", INPUTS[n]); SET(label, "%s", INPUTS[n]); SET(placeholder, "%s", INPUTS[n]);
        f->group = "Input names"; f->at = c->inputs[n];
        if (!n) f->hint = "Empty = the amp's own name. Up to 16 characters, no accents";
    } else if ((n -= N_INPUTS) < 4) {
        SET(id, "%s.%d", n < 2 ? "boot" : "about", n % 2); SET(label, "Line %d", n % 2 + 1); SET(placeholder, "%s", LINES[n]);
        f->group = n < 2 ? "Boot screen" : "About screen"; f->at = n < 2 ? c->boot[n] : c->about[n - 2];
    } else if ((n -= 4) < 2) {
        SET(id, "vu.%s", n ? "layout" : "on"); SET(label, "%s", n ? "Layout" : "VU meter while music plays");
        f->group = "VU meter"; f->type = n ? F_LAYOUT : F_BOOL; f->at = n ? (void *)&c->layout : (void *)&c->vu_on;
    } else if ((n -= 2) < N_INPUTS) {
        SET(id, "links.%s", INPUT_IDS[n]); SET(label, "%s", c->inputs[n][0] ? c->inputs[n] : INPUTS[n]);
        f->group = LINKED; f->type = F_LINK; f->at = c->links[n];
        if (!n) f->hint = "The DeviceLink device that plays into each input, by its network name, like CDS300-D85E. The SP103 app picks it from the devices it finds";
    } else {
        n -= N_INPUTS;
        SET(id, "on_play.%s", n ? "input" : "power"); SET(label, "%s", n ? "Switch to its input" : "Turn the amp on when a linked device plays");
        f->group = LINKED; f->type = F_BOOL; f->at = n ? &c->wake_input : &c->wake_power;
        f->hint = n ? "When the amp turns on for it. An amp already on is never switched by itself" : "From standby";
    }
#undef SET
}

static int chars(const char *s) { int n = 0; for (; *s; s++) n += (*s & 0xC0) != 0x80; return n; }

static bool text_ok(const Field *f, char *t, char *error, size_t max) {
    size_t n = strlen(t), lead = strspn(t, " \t\r\n");
    while (n > lead && strchr(" \t\r\n", t[n - 1])) t[--n] = 0;
    memmove(t, t + lead, n - lead + 1);
    if (f->type == F_LINK) {
        if (chars(t) > LINK_MAX) { snprintf(error, max, "a link is a device's name, at most %d characters", LINK_MAX); return false; }
        for (const char *c = t; *c; c++)
            if (!((*c >= '0' && *c <= '9') || ((*c | 32) >= 'a' && (*c | 32) <= 'z') || strchr("-_.", *c))) {
                snprintf(error, max, "a link is a device's name: letters, digits, - _ .");
                return false;
            }
        return true;
    }
    if (chars(t) > TEXT_MAX) { snprintf(error, max, "'%s' has %d characters; the display fits %d", t, chars(t), TEXT_MAX); return false; }
    for (const char *c = t; *c; c++)
        if (*c < ' ' || *c > '}' || *c == '\\') {
            int k = 1;
            while ((c[k] & 0xC0) == 0x80) k++;
            snprintf(error, max, "'%s': the display has no '%.*s' character (no accents)", t, k, c);
            return false;
        }
    return true;
}

bool settings_patch(Names *c, const char *body, size_t n, char *error, size_t max, char *id, size_t id_max) {
    Names new = *c;
    In i = {body, body + n};
    int changes = 0;
    char key[24], text[128], refused[160] = "";
    id[0] = 0;
    blank(&i);
    if (i.p < i.end && *i.p != '{') {
        snprintf(error, max, "%s", value(&i, text, sizeof text) == J_BAD ? "syntax error in JSON" : "the settings must be a JSON object");
        return false;
    }
    bool ok = take(&i, '{');
    if (ok && !take(&i, '}')) {
        do {
            if (!(ok = string(&i, key, sizeof key) && take(&i, ':'))) break;
            int t = value(&i, text, sizeof text);
            if (!(ok = t != J_BAD)) break;
            Field f;
            int k = 0;
            while (k < N_FIELDS && (field(&new, k, &f), strcmp(f.id, key))) k++;
            snprintf(id, id_max, "%s", key);
            if (k == N_FIELDS) { snprintf(error, max, "unknown setting: %s", key); return false; }
            changes++;
            if (f.type == F_BOOL) {
                if (t != J_TRUE && t != J_FALSE) { snprintf(error, max, "%s: must be true or false", f.label); return false; }
                *(bool *)f.at = t == J_TRUE;
            } else if (f.type == F_LAYOUT) {
                int v = 0;
                while (v < N_LAYOUTS && (t != J_STRING || strcmp(LAYOUTS[v], text))) v++;
                if (v == N_LAYOUTS) { snprintf(error, max, "Layout: must be one of bars, deck, scale, kx393, history"); return false; }
                *(uint8_t *)f.at = (uint8_t)v;
            } else {
                if (t != J_STRING) { snprintf(error, max, "%s: must be text", f.label); return false; }
                if (text_ok(&f, text, refused[0] ? text + sizeof text - 1 : refused, refused[0] ? 1 : sizeof refused))
                    strcpy(f.at, k < N_INPUTS && !strcmp(text, INPUTS[k]) ? "" : text);
            }
        } while (take(&i, ','));
        ok = ok && take(&i, '}');
    }
    blank(&i);
    if (!ok || i.p != i.end) { id[0] = 0; snprintf(error, max, "syntax error in JSON"); return false; }
    if (refused[0]) {                               // like names.validate(): after every id was known
        if (changes != 1) id[0] = 0;
        snprintf(error, max, "%s", refused);
        return false;
    }
    id[0] = 0;
    *c = new;
    return true;
}

void settings_json(const Names *c, Buf *b) {
    Names copy = *c;
    for (int k = 0; k < N_FIELDS; k++) {
        Field f;
        field(&copy, k, &f);
        put(b, "%s\"%s\": ", k ? ", " : "{", f.id);
        if (f.type == F_BOOL) put(b, "%s", *(bool *)f.at ? "true" : "false");
        else put_json(b, f.type == F_LAYOUT ? LAYOUTS[*(uint8_t *)f.at] : (char *)f.at);
    }
    for (int what = 0; what < 2; what++) {
        put(b, ", \"%s\": {", what ? "links" : "inputs");
        bool first = true;
        for (int i = 0; i < N_INPUTS; i++) {
            const char *t = what ? c->links[i] : c->inputs[i];
            if (!*t) continue;
            put(b, "%s\"%s\": ", first ? "" : ", ", INPUT_IDS[i]);
            put_json(b, t);
            first = false;
        }
        put(b, "}");
    }
    put(b, ", \"on_play\": {\"power\": %s, \"input\": %s}}", c->wake_power ? "true" : "false", c->wake_input ? "true" : "false");
}

void fields_json(const Names *c, Buf *b) {
    static const char *const TYPES[] = {"text", "text", "bool", "enum"};
    Names copy = *c;
    for (int k = 0; k < N_FIELDS; k++) {
        Field f;
        field(&copy, k, &f);
        put(b, "%s{\"id\": \"%s\", \"type\": \"%s\", \"label\": ", k ? ", " : "[", f.id, TYPES[f.type]);
        put_json(b, f.label);
        put(b, ", \"group\": \"%s\"", f.group);
        if (f.type == F_TEXT) put(b, ", \"max\": %d, \"charset\": \"lcd\", \"placeholder\": \"%s\"", TEXT_MAX, f.placeholder);
        if (f.type == F_LINK) put(b, ", \"max\": %d", LINK_MAX);
        if (f.type == F_LAYOUT) {
            for (int what = 0; what < 2; what++)
                for (int i = 0; i < N_LAYOUTS; i++)
                    put(b, "%s\"%s\"%s", i ? ", " : what ? ", \"labels\": [" : ", \"values\": [", (what ? LAYOUT_NAMES : LAYOUTS)[i], i == N_LAYOUTS - 1 ? "]" : "");
            put(b, ", \"when\": {\"vu.on\": true}");
        }
        if (f.hint) { put(b, ", \"hint\": "); put_json(b, f.hint); }
        put(b, "}");
    }
    put(b, "]");
}

// ---- device.py
void device_json(const Names *c, const char *name, const char *version, Buf *b) {
    put(b, "{\"api\": 2, \"kind\": \"amplifier\", \"model\": \"Acoustic Solutions SP103\", \"name\": \"%s\", \"bridge_version\": \"%s\", "
        "\"firmware\": \"alemser/device-link/sp103\", \"features\": [\"control\", \"update\", \"wifi_setup\"], \"auto_standby\": false, \"state\": ["
        "{\"id\": \"power\", \"type\": \"enum\", \"values\": [\"on\", \"standby\"]}, "
        "{\"id\": \"lcd\", \"type\": \"lines\", \"label\": \"Display\", \"columns\": 16, \"glass\": \"#A9C94A\", \"ink\": \"#1B2410\"}, ", name, version);
    static const struct { const char *id, *type, *label, *unit; } STATE[] = {
        {"volume_db", "number", "Volume", "dB"}, {"input_name", "text", "Input", NULL}, {"bass_db", "number", "Bass", "dB"},
        {"treble_db", "number", "Treble", "dB"}, {"balance.db", "number", "Balance", "dB"}, {"loudness", "bool", "Loudness", NULL},
        {"speakers", "bool", "Speakers", NULL}, {"temperature_c", "number", "Bridge chip", "\u00b0C"}};
    for (size_t i = 0; i < sizeof STATE / sizeof *STATE; i++) {
        put(b, "%s{\"id\": \"%s\", \"type\": \"%s\", \"label\": \"%s\"", i ? ", " : "", STATE[i].id, STATE[i].type, STATE[i].label);
        put(b, STATE[i].unit ? ", \"unit\": \"%s\"}" : "}", STATE[i].unit);
    }
    put(b, "], \"controls\": [{\"group\": \"power\", \"keys\": [\"power_toggle\"]}, {\"group\": \"volume\", \"steps\": [{\"target\": \"volume\", "
        "\"state\": \"volume_db\", \"label\": \"Volume\"}]}, {\"group\": \"input\", \"select\": {\"state\": \"input_id\", \"options\": [");
    for (int i = 0; i < N_INPUTS; i++) {
        put(b, "%s{\"id\": \"%s\", \"name\": ", i ? ", " : "", INPUT_IDS[i]);
        put_json(b, c->inputs[i][0] ? c->inputs[i] : INPUTS[i]);
        put(b, ", \"key\": \"select_%s\"}", INPUT_IDS[i]);
    }
    put(b, "]}}, {\"group\": \"tone\", \"steps\": [{\"target\": \"bass\", \"state\": \"bass_db\", \"label\": \"Bass\"}, "
        "{\"target\": \"treble\", \"state\": \"treble_db\", \"label\": \"Treble\"}, {\"target\": \"balance\", \"state\": \"balance.db\", \"label\": \"Balance\"}]}, "
        "{\"group\": \"modes\", \"switches\": [{\"target\": \"loudness\", \"state\": \"loudness\", \"label\": \"Loudness\"}, "
        "{\"target\": \"speakers\", \"state\": \"speakers\", \"label\": \"Speakers\"}]}]}");
}
