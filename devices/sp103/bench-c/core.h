// The SP103 bridge's logic in C, for the comparison with the MicroPython program (README.md). No hardware here: the
// same decisions as firmware/*.py, named after the module each comes from.
#pragma once
#include <stdarg.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef CORE_DOUBLE              // the comparison with the computer's Python, whose floats are doubles
typedef double real;
#else
typedef float real;             // as on the Pico
#endif

enum { N_INPUTS = 6, COLS = 16, LOG_SIZE = 8192, TEXT_MAX = 16, LINK_MAX = 32 };
enum { E_BIT = 1, RS = 2, RW = 4, DATA_SHIFT = 3, D7 = 1 << 10 };
extern const char *const INPUTS[N_INPUTS], *const INPUT_IDS[N_INPUTS];

// Text built in a fixed buffer. cut: it did not fit.
typedef struct { char *p; size_t n, max; bool cut; } Buf;
void put(Buf *b, const char *fmt, ...) __attribute__((format(printf, 2, 3)));
void put_json(Buf *b, const char *utf8);            // quoted and escaped

// hd44780.py
typedef struct { uint8_t ddram[128], cgram[64], addr, cgaddr; int8_t inc; int shift; bool on, cgram_mode; } Lcd;
typedef struct { Lcd lcd; bool pending; uint32_t writes, reads, clears; } Bus;
void bus_init(Bus *b);
void bus_feed(Bus *b, uint32_t word);
void bus_lines(const Bus *b, uint8_t out[2][COLS]);
void describe_word(uint32_t word, char *out, size_t max);

// names.py
typedef struct {
    char inputs[N_INPUTS][TEXT_MAX + 1], boot[2][TEXT_MAX + 1], about[2][TEXT_MAX + 1], links[N_INPUTS][LINK_MAX + 1];
    bool vu_on, wake_power, wake_input;
    uint8_t layout;
} Names;
void names_default(Names *c);
void rewrite(const uint8_t in[2][COLS], const Names *c, const char *stream, uint8_t out[2][COLS]);

// amp_state.py
enum { P_NONE, P_ON, P_STANDBY };
enum { S_NONE, S_UNKNOWN, S_NORMAL, S_VOLUME, S_BASS, S_TREBLE, S_BALANCE, S_LOUDNESS, S_SPEAKERS, S_BOOT, S_ABOUT, S_STANDBY };
enum { NOT_SET = INT16_MIN };
typedef struct {
    uint8_t power, screen;
    int8_t input, loudness, speakers;               // -1: not known
    int16_t volume, bass, treble, balance;          // volume and balance in hundredths of a dB
    char side;                                      // 'L', 'R' or 0
    char name[TEXT_MAX + 1], firmware[TEXT_MAX + 1];
    uint8_t lcd[2][COLS];
    bool lcd_seen, updated;
    int temperature;                                // INT32_MIN: not known
    uint32_t updated_at, version;
} Amp;
void amp_init(Amp *a);
bool amp_update(Amp *a, const uint8_t l[2][COLS], const Names *c, uint32_t now, bool cleared);
bool amp_names(Amp *a, const Names *c, uint32_t now);
bool amp_temperature(Amp *a, int celsius);
void amp_json(const Amp *a, Buf *b);

// source.py
typedef struct { uint32_t ip, heard_at, found; bool heard; } Source;
uint32_t source_target(Source *s, uint32_t now);                // 0: everyone
bool source_heard(Source *s, uint32_t ip, uint32_t now);

// vu.py
enum { V_BARS, V_DECK, V_SCALE, V_KX393, V_HISTORY, N_LAYOUTS };
extern const char *const LAYOUTS[N_LAYOUTS], *const LAYOUT_NAMES[N_LAYOUTS];
typedef struct { real level, peak; uint32_t hold_until, clip_until; bool clip; } Meter;
typedef struct {
    bool on, programme, have_frame, have_column;
    uint8_t layout, history[COLS], ruler[COLS];
    uint16_t ticks;                                 // bit c: a tick in cell c
    real floor, top;
    Meter l, r;
    uint32_t last_frame, frames, column_at;
} Vu;
void vu_init(Vu *v);
void vu_configure(Vu *v, bool on, uint8_t layout);
bool vu_packet(Vu *v, const uint8_t *data, size_t n, uint32_t now);     // a frame, already known to be the source's
bool vu_active(const Vu *v, uint32_t now);
void vu_lines(const Vu *v, uint8_t out[2][COLS]);
const uint8_t *vu_glyphs(uint8_t layout);           // 64 bytes

// info.py and screens.py
typedef struct { char f[5][24]; bool have, playing; uint32_t last, packets, seq; } Info;
bool info_packet(Info *i, const uint8_t *data, size_t n, uint32_t now);
const char *info_label(const Info *i, uint32_t now);                    // the stream's name on the display, or NULL
extern const uint8_t BT_GLYPH[8];

// buslog.py
typedef struct {
    const Bus *bus;
    uint16_t words[LOG_SIZE];
    uint32_t ticks[LOG_SIZE];
    uint32_t n, since, screens, unknown, last_screen, max_gap, max_batch, last_poll, base[3], clock_ms, clock_s;
    bool polled, clock;
} BusLog;
void log_clear(BusLog *g, const Bus *bus, uint32_t now);
void log_poll(BusLog *g, uint32_t now, uint32_t count);
void log_add(BusLog *g, uint32_t now, uint32_t word);
void log_screen(BusLog *g, uint32_t now, bool known);
void log_json(const BusLog *g, uint32_t now, Buf *b);
size_t log_csv(const BusLog *g, uint32_t *k, uint32_t end, int tz_min, char *out, size_t max);  // 0: done

// ir_codes.py
enum { N_KEYS = 11, IR_WORDS = 92 };
extern const char *const KEYS[N_KEYS];
int key_find(const char *name);
int ir_frame(int key, uint32_t out[IR_WORDS]);      // returns the whole send in ms

// settings.py, device.py
bool settings_patch(Names *c, const char *body, size_t n, char *error, size_t max, char *id, size_t id_max);
void settings_json(const Names *c, Buf *b);
void fields_json(const Names *c, Buf *b);
void device_json(const Names *c, const char *name, const char *version, Buf *b);

// wifi.py: discovery. sender's name and seq of an announcement of "playing"; false for anything else
bool announce_read(const char *data, size_t n, char *name, size_t max, uint32_t *seq);
