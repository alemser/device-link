# The SP103 bridge in C, for the Pico 2 W. See README.md.
cmake_minimum_required(VERSION 3.13)
set(PICO_BOARD pico2_w)
include($ENV{PICO_SDK_PATH}/external/pico_sdk_import.cmake)
project(sp103_c C CXX ASM)
set(CMAKE_C_STANDARD 11)
pico_sdk_init()
add_executable(sp103_c pico.c core.c)
pico_generate_pio_header(sp103_c ${CMAKE_CURRENT_LIST_DIR}/pins.pio)
target_include_directories(sp103_c PRIVATE ${CMAKE_CURRENT_LIST_DIR} ${CMAKE_CURRENT_BINARY_DIR})
target_compile_options(sp103_c PRIVATE -Wall -Wextra -Wno-unused-parameter)
# The network, from the environment and never from a file here: this repository is public.
target_compile_definitions(sp103_c PRIVATE WIFI_SSID=\"$ENV{WIFI_SSID}\" WIFI_KEY=\"$ENV{WIFI_KEY}\")
target_link_libraries(sp103_c pico_stdlib pico_unique_id pico_cyw43_arch_lwip_poll pico_lwip_sntp hardware_pio hardware_dma
    hardware_adc hardware_flash hardware_watchdog hardware_sync)
pico_enable_stdio_usb(sp103_c 1)
pico_add_extra_outputs(sp103_c)
