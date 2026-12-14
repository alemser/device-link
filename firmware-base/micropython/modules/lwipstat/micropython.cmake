add_library(usermod_lwipstat INTERFACE)

target_sources(usermod_lwipstat INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/lwipstat.c
)

target_include_directories(usermod_lwipstat INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}
)

target_link_libraries(usermod INTERFACE usermod_lwipstat)
