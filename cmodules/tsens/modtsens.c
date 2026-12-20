/*
 * tsens —— 示例：在用户 C 模块里使用 ESP-IDF 自带的驱动组件
 *
 * 这里用的是 IDF 组件 `esp_driver_tsens`（片上温度传感器），
 * 它不在 micropython/ports/esp32/esp32_common.cmake 的 IDF_COMPONENTS 列表里，
 * 所以必须在 cmodules/tsens/micropython.cmake 里显式链接它。
 *
 * Python 用法：
 *     import tsens
 *     t = tsens.TempSensor()      # 默认量程 -10 ~ 80 ℃
 *     print(t.read())             # 摄氏度
 *     t.deinit()
 */

#include "py/obj.h"
#include "py/runtime.h"

#include "driver/temperature_sensor.h"
#include "esp_err.h"

typedef struct _tsens_obj_t {
    mp_obj_base_t base;
    temperature_sensor_handle_t handle;
} tsens_obj_t;

static void tsens_check(esp_err_t err) {
    if (err != ESP_OK) {
        mp_raise_OSError(err);
    }
}

// TempSensor(range_min=-10, range_max=80)
static mp_obj_t tsens_make_new(const mp_obj_type_t *type, size_t n_args, size_t n_kw, const mp_obj_t *args) {
    mp_arg_check_num(n_args, n_kw, 0, 2, false);

    int range_min = -10;
    int range_max = 80;
    if (n_args > 0) {
        range_min = mp_obj_get_int(args[0]);
    }
    if (n_args > 1) {
        range_max = mp_obj_get_int(args[1]);
    }

    tsens_obj_t *self = mp_obj_malloc(tsens_obj_t, type);
    self->handle = NULL;

    temperature_sensor_config_t cfg = TEMPERATURE_SENSOR_CONFIG_DEFAULT(range_min, range_max);
    tsens_check(temperature_sensor_install(&cfg, &self->handle));
    tsens_check(temperature_sensor_enable(self->handle));

    return MP_OBJ_FROM_PTR(self);
}

// read() -> float
static mp_obj_t tsens_read(mp_obj_t self_in) {
    tsens_obj_t *self = MP_OBJ_TO_PTR(self_in);
    float celsius = 0.0f;
    tsens_check(temperature_sensor_get_celsius(self->handle, &celsius));
    return mp_obj_new_float(celsius);
}
static MP_DEFINE_CONST_FUN_OBJ_1(tsens_read_obj, tsens_read);

// deinit()
static mp_obj_t tsens_deinit(mp_obj_t self_in) {
    tsens_obj_t *self = MP_OBJ_TO_PTR(self_in);
    if (self->handle != NULL) {
        temperature_sensor_disable(self->handle);
        temperature_sensor_uninstall(self->handle);
        self->handle = NULL;
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(tsens_deinit_obj, tsens_deinit);

static const mp_rom_map_elem_t tsens_locals_table[] = {
    { MP_ROM_QSTR(MP_QSTR_read),   MP_ROM_PTR(&tsens_read_obj) },
    { MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&tsens_deinit_obj) },
};
static MP_DEFINE_CONST_DICT(tsens_locals_dict, tsens_locals_table);

static MP_DEFINE_CONST_OBJ_TYPE(
    tsens_type_TempSensor,
    MP_QSTR_TempSensor,
    MP_TYPE_FLAG_NONE,
    make_new, tsens_make_new,
    locals_dict, &tsens_locals_dict
    );

static const mp_rom_map_elem_t tsens_module_globals_table[] = {
    { MP_ROM_QSTR(MP_QSTR___name__),   MP_ROM_QSTR(MP_QSTR_tsens) },
    { MP_ROM_QSTR(MP_QSTR_TempSensor), MP_ROM_PTR(&tsens_type_TempSensor) },
};
static MP_DEFINE_CONST_DICT(tsens_module_globals, tsens_module_globals_table);

const mp_obj_module_t tsens_module = {
    .base = { &mp_type_module },
    .globals = (mp_obj_dict_t *)&tsens_module_globals,
};

MP_REGISTER_MODULE(MP_QSTR_tsens, tsens_module);
