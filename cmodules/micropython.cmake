# 用户 C 模块入口：编译时通过 USER_C_MODULES=<这个文件> 引入。
# 每新增一个 C 模块，就在这里 include 一次它的 micropython.cmake。
include(${CMAKE_CURRENT_LIST_DIR}/myboard/micropython.cmake)

# 示例：使用 ESP-IDF 自带组件的 C 模块（片上温度传感器）。
# 不需要的话删掉这一行即可。
include(${CMAKE_CURRENT_LIST_DIR}/tsens/micropython.cmake)
