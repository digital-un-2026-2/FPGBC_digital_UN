BUILD_DIR ?= ../../build/FPGBC_unal_platform

include $(BUILD_DIR)/software/include/generated/variables.mak
include $(SOC_DIRECTORY)/software/common.mak

GFX_DIR       := ../../soc/FPGBC_pantalla/sw
LINK_DIR      := ../../soc/FPGBC_red/firmware
JUEGO_DIR     := ../FPGBC_juego
PONG_SRC      := $(JUEGO_DIR)/Juegos/Pong/src
PONG_INC      := $(JUEGO_DIR)/Juegos/Pong/include
PONG_ASSETS   := $(JUEGO_DIR)/Juegos/Pong/assets
HAL_SCENE_DIR := $(JUEGO_DIR)/RISCV-FEMTO/firmware/consola_cart_boot/pong
PONG_PORT     := linked-game

INCLUDES += -I.. -I$(GFX_DIR) -I$(PONG_PORT) -I$(PONG_INC) -I$(LINK_DIR)
CFLAGS += -DHAL_LINK32

# La API de salas/roles de Pong se conserva; los bytes van por la UART asíncrona.
OBJECTS = crt0.o main.o game.o link.o tiles.o hal_scene_link32.o uart_link.o gfx.o

COMMA = ,
REGULAR_LIBS = $(filter-out $(ALWAYS_LINK_LIBS),$(LIBS))
ALWAYS_LINK_LIBFLAGS = $(if $(ALWAYS_LINK_LIBS),-Wl$(COMMA)--whole-archive $(ALWAYS_LINK_LIBS:lib%=-l%) -Wl$(COMMA)--no-whole-archive)

all: pong.bin
	$(PYTHON) -m litex.soc.software.memusage pong.elf $(BUILD_DIR)/software/include/generated/regions.ld $(TRIPLE)

%.bin: %.elf %.lst
	$(OBJCOPY) -O binary $< $@
	chmod -x $@

vpath %.a $(PACKAGES:%=../%)

pong.lst: pong.elf
	$(OBJDUMP) -d -S $< > $@

pong.elf: $(OBJECTS)
	$(CC) $(LDFLAGS) -T linker.ld -N -o $@ \
		$(OBJECTS) \
		$(PACKAGES:%=-L$(BUILD_DIR)/software/%) \
		-Wl,--start-group \
		$(REGULAR_LIBS:lib%=-l%) \
		$(ALWAYS_LINK_LIBFLAGS) \
		-Wl,--end-group \
		-Wl,--gc-sections \
		-Wl,-Map,$@.map
	chmod -x $@

# Imagen autónoma: FemtoRV arranca en ROM 0x0 y copia .data a SRAM.
rom: pong_rom.bin

pong_rom.bin: pong_rom.elf
	$(OBJCOPY) -O binary $< $@
	chmod -x $@

pong_rom.elf: $(OBJECTS) linker_rom.ld
	$(CC) $(LDFLAGS) -T linker_rom.ld -N -o $@ \
		$(OBJECTS) \
		$(PACKAGES:%=-L$(BUILD_DIR)/software/%) \
		-Wl,--start-group \
		$(REGULAR_LIBS:lib%=-l%) \
		$(ALWAYS_LINK_LIBFLAGS) \
		-Wl,--end-group \
		-Wl,--gc-sections \
		-Wl,-Map,$@.map
	chmod -x $@

-include $(OBJECTS:.o=.d)

# PONG_SRC primero para que main.c sea el de Pong y no el de la BIOS
VPATH = $(PONG_PORT):$(PONG_SRC):$(PONG_ASSETS):$(HAL_SCENE_DIR):$(CPU_DIRECTORY):$(GFX_DIR):$(LINK_DIR)

%.o: %.c
	$(compile)

%.o: %.S
	$(assemble)

clean:
	$(RM) $(OBJECTS) $(OBJECTS:.o=.d) pong.elf pong.elf.map pong.lst pong.bin pong_rom.elf pong_rom.elf.map pong_rom.bin

.PHONY: all clean rom
