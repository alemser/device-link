CSP_DIR := $(USERMOD_DIR)
SRC_USERMOD += $(CSP_DIR)/csp.c
CFLAGS_USERMOD += -I$(CSP_DIR)/../.. -Wno-error
