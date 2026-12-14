// lwipstat: how much of lwIP's memory is in use, for /wifi's health.
//
//   import lwipstat
//   heap, pcbs, segs = lwipstat.read()      # each (avail, used, max, err)
//
// heap: bytes of MEM_SIZE. pcbs: TCP connections. segs: queued TCP segments.
// max is the high-water mark since power-on; err counts allocations that failed.

#include "py/runtime.h"
#include "lwip/stats.h"
#include "lwip/memp.h"

static mp_obj_t lwipstat_row(const struct stats_mem *m) {
    mp_obj_t items[4] = {
        mp_obj_new_int_from_uint(m->avail),
        mp_obj_new_int_from_uint(m->used),
        mp_obj_new_int_from_uint(m->max),
        mp_obj_new_int_from_uint(m->err),
    };
    return mp_obj_new_tuple(4, items);
}

static mp_obj_t lwipstat_read(void) {
    mp_obj_t rows[3] = {
        lwipstat_row(&lwip_stats.mem),
        lwipstat_row(lwip_stats.memp[MEMP_TCP_PCB]),
        lwipstat_row(lwip_stats.memp[MEMP_TCP_SEG]),
    };
    return mp_obj_new_tuple(3, rows);
}
static MP_DEFINE_CONST_FUN_OBJ_0(lwipstat_read_obj, lwipstat_read);

static const mp_rom_map_elem_t lwipstat_globals_table[] = {
    { MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_lwipstat) },
    { MP_ROM_QSTR(MP_QSTR_read), MP_ROM_PTR(&lwipstat_read_obj) },
};
static MP_DEFINE_CONST_DICT(lwipstat_globals, lwipstat_globals_table);

const mp_obj_module_t lwipstat_module = {
    .base = { &mp_type_module },
    .globals = (mp_obj_dict_t *)&lwipstat_globals,
};

MP_REGISTER_MODULE(MP_QSTR_lwipstat, lwipstat_module);
