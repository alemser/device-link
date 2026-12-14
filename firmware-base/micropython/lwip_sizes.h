// DeviceLink's network memory, appended to the board's mpconfigboard.h by build.sh.
//
// Official MicroPython gives lwIP 8000 bytes in all and lets one connection queue 6400 of them, so a single
// listener that stops acknowledging starves every other connection. Here no connection can hold more than
// TCP_SND_BUF, and MEM_SIZE covers all of them full at once:
//   12 connections x (2400 data + 12 segments x ~80 of headers) = ~40 kB < 48 kB.

#undef MICROPY_HW_BOARD_NAME
#define MICROPY_HW_BOARD_NAME           "Raspberry Pi Pico 2 W (DeviceLink net1)"

#define MEM_SIZE                        (48000)
#define TCP_MSS                         (800)
#define TCP_WND                         (8 * TCP_MSS)       // receiving (OTA uploads): as the official build
#define TCP_SND_BUF                     (3 * TCP_MSS)
#define TCP_SND_QUEUELEN                (12)
#define MEMP_NUM_TCP_PCB                (12)
#define MEMP_NUM_TCP_SEG                (160)

// Counters for the lwipstat module: the heap and the two TCP pools, nothing else.
#define LWIP_STATS                      1
#define LWIP_STATS_DISPLAY              0
#define MEM_STATS                       1
#define MEMP_STATS                      1
#define LINK_STATS                      0
#define ETHARP_STATS                    0
#define IP_STATS                        0
#define IPFRAG_STATS                    0
#define ICMP_STATS                      0
#define IGMP_STATS                      0
#define UDP_STATS                       0
#define TCP_STATS                       0
#define SYS_STATS                       0
#define IP6_STATS                       0
#define ICMP6_STATS                     0
#define IP6_FRAG_STATS                  0
#define MLD6_STATS                      0
#define ND6_STATS                       0
