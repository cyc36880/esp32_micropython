/*
 * myboard —— 示例用户 C 模块
 *
 * 编译方式：由 ../../../cmodules/micropython.cmake 通过 USER_C_MODULES 引入，
 * 不需要把任何文件放进 micropython 源码树。
 *
 * Python 侧用法：
 *     import myboard
 *     myboard.hello("world")
 *     myboard.info()
 *     myboard.ticks_ms()
 *     c = myboard.Counter(5)
 *     c.incr()
 *     print(c)
 */

#include <string.h>

#include "py/obj.h"
#include "py/runtime.h"
#include "py/mphal.h"

#ifndef MICROPY_HW_BOARD_NAME
#define MICROPY_HW_BOARD_NAME "unknown"
#endif
#ifndef MICROPY_HW_MCU_NAME
#define MICROPY_HW_MCU_NAME "unknown"
#endif

// ---------------------------------------------------------------------------
// myboard.hello(name) -> str
// ---------------------------------------------------------------------------
static mp_obj_t myboard_hello(mp_obj_t name_in) {
    const char *name = mp_obj_str_get_str(name_in);
    mp_printf(&mp_plat_print, "Hello, %s! (from C module)\n", name);
    return mp_obj_new_str(name, strlen(name));
}
static MP_DEFINE_CONST_FUN_OBJ_1(myboard_hello_obj, myboard_hello);

// ---------------------------------------------------------------------------
// myboard.info() -> dict
// ---------------------------------------------------------------------------
static mp_obj_t myboard_info(void) {
    mp_obj_t dict = mp_obj_new_dict(3);
    mp_obj_dict_store(dict, MP_OBJ_NEW_QSTR(MP_QSTR_board),
        mp_obj_new_str(MICROPY_HW_BOARD_NAME, strlen(MICROPY_HW_BOARD_NAME)));
    mp_obj_dict_store(dict, MP_OBJ_NEW_QSTR(MP_QSTR_mcu),
        mp_obj_new_str(MICROPY_HW_MCU_NAME, strlen(MICROPY_HW_MCU_NAME)));
    mp_obj_dict_store(dict, MP_OBJ_NEW_QSTR(MP_QSTR_version),
        mp_obj_new_str(MICROPY_VERSION_STRING, strlen(MICROPY_VERSION_STRING)));
    return dict;
}
static MP_DEFINE_CONST_FUN_OBJ_0(myboard_info_obj, myboard_info);

// ---------------------------------------------------------------------------
// myboard.ticks_ms() -> int
// ---------------------------------------------------------------------------
static mp_obj_t myboard_ticks_ms(void) {
    return mp_obj_new_int_from_uint(mp_hal_ticks_ms());
}
static MP_DEFINE_CONST_FUN_OBJ_0(myboard_ticks_ms_obj, myboard_ticks_ms);

// ---------------------------------------------------------------------------
// myboard.Counter：演示如何在 C 里定义类型（class）
// ---------------------------------------------------------------------------
typedef struct _myboard_counter_obj_t {
    mp_obj_base_t base;
    mp_int_t value;
} myboard_counter_obj_t;

static void counter_print(const mp_print_t *print, mp_obj_t self_in, mp_print_kind_t kind) {
    myboard_counter_obj_t *self = MP_OBJ_TO_PTR(self_in);
    mp_printf(print, "Counter(%d)", (int)self->value);
}

static mp_obj_t counter_make_new(const mp_obj_type_t *type, size_t n_args, size_t n_kw, const mp_obj_t *args) {
    mp_arg_check_num(n_args, n_kw, 0, 1, false);
    myboard_counter_obj_t *self = mp_obj_malloc(myboard_counter_obj_t, type);
    self->value = (n_args > 0) ? mp_obj_get_int(args[0]) : 0;
    return MP_OBJ_FROM_PTR(self);
}

static mp_obj_t counter_incr(mp_obj_t self_in) {
    myboard_counter_obj_t *self = MP_OBJ_TO_PTR(self_in);
    self->value += 1;
    return mp_obj_new_int(self->value);
}
static MP_DEFINE_CONST_FUN_OBJ_1(counter_incr_obj, counter_incr);

static mp_obj_t counter_get(mp_obj_t self_in) {
    myboard_counter_obj_t *self = MP_OBJ_TO_PTR(self_in);
    return mp_obj_new_int(self->value);
}
static MP_DEFINE_CONST_FUN_OBJ_1(counter_get_obj, counter_get);

static mp_obj_t counter_reset(mp_obj_t self_in) {
    myboard_counter_obj_t *self = MP_OBJ_TO_PTR(self_in);
    self->value = 0;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(counter_reset_obj, counter_reset);

static const mp_rom_map_elem_t counter_locals_table[] = {
    { MP_ROM_QSTR(MP_QSTR_incr),  MP_ROM_PTR(&counter_incr_obj) },
    { MP_ROM_QSTR(MP_QSTR_get),   MP_ROM_PTR(&counter_get_obj) },
    { MP_ROM_QSTR(MP_QSTR_reset), MP_ROM_PTR(&counter_reset_obj) },
};
static MP_DEFINE_CONST_DICT(counter_locals_dict, counter_locals_table);

static MP_DEFINE_CONST_OBJ_TYPE(
    myboard_type_Counter,
    MP_QSTR_Counter,
    MP_TYPE_FLAG_NONE,
    make_new, counter_make_new,
    print, counter_print,
    locals_dict, &counter_locals_dict
    );

// ---------------------------------------------------------------------------
// 模块表
// ---------------------------------------------------------------------------
static const mp_rom_map_elem_t myboard_module_globals_table[] = {
    { MP_ROM_QSTR(MP_QSTR___name__),  MP_ROM_QSTR(MP_QSTR_myboard) },
    { MP_ROM_QSTR(MP_QSTR_hello),     MP_ROM_PTR(&myboard_hello_obj) },
    { MP_ROM_QSTR(MP_QSTR_info),      MP_ROM_PTR(&myboard_info_obj) },
    { MP_ROM_QSTR(MP_QSTR_ticks_ms),  MP_ROM_PTR(&myboard_ticks_ms_obj) },
    { MP_ROM_QSTR(MP_QSTR_Counter),   MP_ROM_PTR(&myboard_type_Counter) },
};
static MP_DEFINE_CONST_DICT(myboard_module_globals, myboard_module_globals_table);

const mp_obj_module_t myboard_module = {
    .base = { &mp_type_module },
    .globals = (mp_obj_dict_t *)&myboard_module_globals,
};

// 注册成 Python 里可 import 的 myboard
MP_REGISTER_MODULE(MP_QSTR_myboard, myboard_module);
