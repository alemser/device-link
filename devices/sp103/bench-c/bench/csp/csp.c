// The C core as a MicroPython module, only to time both on the same processor and clock (bench.py). Each call runs one
// piece of work `times` times over, so that the call itself weighs nothing.
#pragma GCC optimize("O2")
#include "../../core.c"
#include "../../shim.c"
#include "py/runtime.h"

static Bus bus;
static Amp amp;
static Names names;
static Vu vu;
static BusLog blog;
static char out[8192];

static mp_obj_t setup(mp_obj_t patch) {
    char error[200], id[40];
    size_t n;
    const char *body = mp_obj_str_get_data(patch, &n);
    bus_init(&bus); amp_init(&amp); vu_init(&vu); names_default(&names);
    log_clear(&blog, &bus, 0);
    return mp_obj_new_bool(settings_patch(&names, body, n, error, sizeof error, id, sizeof id));
}
static MP_DEFINE_CONST_FUN_OBJ_1(setup_obj, setup);

static mp_obj_t run(mp_obj_t what_in, mp_obj_t data_in, mp_obj_t times_in) {
    int what = mp_obj_get_int(what_in), times = mp_obj_get_int(times_in);
    mp_buffer_info_t d;
    mp_get_buffer_raise(data_in, &d, MP_BUFFER_READ);
    uint8_t l[2][COLS], drawn[2][COLS];
    char error[200], id[40];
    size_t size = 0;
    for (int t = 0; t < times; t++) {
        uint32_t now = 1000 + 46 * (uint32_t)t;
        if (what == 0) for (size_t i = 0; i < d.len / 2; i++) { uint32_t w = ((uint16_t *)d.buf)[i]; bus_feed(&bus, w); log_add(&blog, now, w); }
        if (what == 1) { bus_take(&bus, l); rewrite((const uint8_t (*)[COLS])l, &names, NULL, drawn); amp_update(&amp, (const uint8_t (*)[COLS])l, &names, now, false); }
        if (what == 2) size = text(0, &amp, now, out, sizeof out);
        if (what == 3) { vu_packet(&vu, (uint8_t *)d.buf + 12 * ((size_t)t % (d.len / 12)), 12, now); vu_lines(&vu, drawn); }
        if (what == 4) size = text(4, &names, now, out, sizeof out);
        if (what == 5) settings_patch(&names, d.buf, d.len, error, sizeof error, id, sizeof id);
        if (what == 6) { uint32_t k = blog.n - 100; size = log_csv(&blog, &k, blog.n, 0, out, sizeof out); }
        if (what == 8) { uint32_t n = 500000; __asm volatile ("1: subs %0, #1\n bne 1b" : "+r" (n) : : "cc"); }     // a million instructions
        if (what == 7) vu_configure(&vu, true, *(uint8_t *)d.buf);
    }
    return MP_OBJ_NEW_SMALL_INT(size);
}
static MP_DEFINE_CONST_FUN_OBJ_3(run_obj, run);

static const mp_rom_map_elem_t globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_csp)},
    {MP_ROM_QSTR(MP_QSTR_setup), MP_ROM_PTR(&setup_obj)},
    {MP_ROM_QSTR(MP_QSTR_run), MP_ROM_PTR(&run_obj)},
};
static MP_DEFINE_CONST_DICT(globals, globals_table);
const mp_obj_module_t csp_module = {.base = {&mp_type_module}, .globals = (mp_obj_dict_t *)&globals};
MP_REGISTER_MODULE(MP_QSTR_csp, csp_module);
