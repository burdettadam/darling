# SPDX-License-Identifier: GPL-3.0-or-later
ARM := ../external/astcenc/Source
BUILD ?= build
CFLAGS ?= -O2 -g
CPPFLAGS += -Iinclude -I$(ARM)
ARM_OBJ := $(patsubst $(ARM)/%.cpp,$(BUILD)/%.o,$(wildcard $(ARM)/astcenc_*.cpp))
TESTS := astc_decode astc_file astc_image fuzz vectors
.PHONY: all test test-san clean
all: $(BUILD)/libdtc.a

$(BUILD):
	mkdir -p $@

$(BUILD)/%.o: $(ARM)/%.cpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CFLAGS) -MMD -std=c++14 -ffp-contract=off -pthread -c $< -o $@

$(BUILD)/astc_arm.o: src/astc_arm.cpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CFLAGS) -MMD -std=c++14 -pthread -c $< -o $@

$(BUILD)/astc_file.o: src/astc_file.c | $(BUILD)
	$(CC) $(CPPFLAGS) $(CFLAGS) -MMD -std=c99 -c $< -o $@

$(BUILD)/libdtc.a: $(BUILD)/astc_file.o $(BUILD)/astc_arm.o $(ARM_OBJ)
	rm -f $@
	$(AR) rcs $@ $^

$(BUILD)/test_%: tests/test_%.c $(wildcard tests/*.h) $(BUILD)/libdtc.a
	$(CC) $(CPPFLAGS) $(CFLAGS) -std=c99 -c $< -o $@.o
	$(CXX) $(CFLAGS) -pthread $@.o $(BUILD)/libdtc.a -o $@

test: $(addprefix $(BUILD)/test_,$(TESTS))
	@set -e; for t in $^; do echo "== $$t"; ./$$t; done

test-san:
	$(MAKE) BUILD=build-san CFLAGS='-O1 -g -fsanitize=address,undefined -fno-sanitize-recover=undefined -fno-omit-frame-pointer' test

clean:
	rm -rf build build-san

-include $(wildcard $(BUILD)/*.d)
