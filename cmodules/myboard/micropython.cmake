# myboard 用户 C 模块的构建描述

add_library(usermod_myboard INTERFACE)

target_sources(usermod_myboard INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/modmyboard.c
)

target_include_directories(usermod_myboard INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}
)

target_link_libraries(usermod INTERFACE usermod_myboard)
