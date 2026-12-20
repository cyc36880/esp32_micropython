# tsens：演示“如何在用户 C 模块里使用 ESP-IDF 自带的组件”
#
# esp_driver_tsens 在 IDF 5.4 才拆分成独立组件；IDF 5.2 里温度传感器驱动
# 还在 driver 组件中，所以这里按 IDF 版本选择要链接的组件。

add_library(usermod_tsens INTERFACE)

target_sources(usermod_tsens INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/modtsens.c
)

target_include_directories(usermod_tsens INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}
)

if(EXISTS ${IDF_PATH}/components/esp_driver_tsens)
    idf_component_get_property(tsens_lib esp_driver_tsens COMPONENT_LIB)
else()
    idf_component_get_property(tsens_lib driver COMPONENT_LIB)
endif()
target_link_libraries(usermod_tsens INTERFACE ${tsens_lib})

target_link_libraries(usermod INTERFACE usermod_tsens)
