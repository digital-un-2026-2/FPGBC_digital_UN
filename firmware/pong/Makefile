BUILD_DIR ?= ../../build/FPGBC_unal_platform

include $(BUILD_DIR)/software/include/generated/variables.mak
include $(SOC_DIRECTORY)/software/common.mak

GFX_DIR       := ../../soc/FPGBC_pantalla/sw
AUDIO_DIR     := ../../soc/FPGBC_sonido/CPU-PERIFERICO/sw
JUEGO_DIR     := ../FPGBC_juego
PONG_SRC      := $(JUEGO_DIR)/Juegos/Pong/src
PONG_INC      := $(JUEGO_DIR)/Juegos/Pong/include
PONG_ASSETS   := $(JUEGO_DIR)/Juegos/Pong/assets
HAL_SCENE_DIR := $(JUEGO_DIR)/RISCV-FEMTO/firmware/consola_cart_boot/pong

INCLUDES += -I.. -I$(GFX_DIR) -I$(AUDIO_DIR) -I$(PONG_INC)
CFLAGS   += -DUSE_SOUND

OBJECTS = crt0.o main.o game.o link.o tiles.o sound.o hal_scene.o hal_audio.o gfx.o audio.o

COMMA = ,
REGULAR_LIBS = $(filter-out $(ALWAYS_LINK_LIBS),$(LIBS))
ALWAYS_LINK_LIBFLAGS = $(if $(ALWAYS_LINK_LIBS),-Wl$(COMMA)--whole-archive $(ALWAYS_LINK_LIBS:lib%=-l%) -Wl$(COMMA)--no-whole-archive)

all: pong.bin pong.fbi
	$(PYTHON) -m litex.soc.software.memusage pong.elf $(BUILD_DIR)/software/include/generated/regions.ld $(TRIPLE)

%.bin: %.elf %.lst
	$(OBJCOPY) -O binary $< $@
	chmod -x $@

%.fbi: %.bin
	$(PYTHON) -m litex.soc.software.crcfbigen $< -o $@ -f -l
	chmod -x $@

vpath %.a $(PACKAGES:%=../%)

pong.lst: pong.elf
	$(OBJDUMP) -d -S $< > $@

pong.elf: $(OBJECTS)
	$(CC) $(LDFLAGS) -T linker.ld -N -Wl,--wrap=hal_tone -Wl,--wrap=sound_update -o $@ \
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
VPATH = $(PONG_SRC):$(PONG_ASSETS):$(HAL_SCENE_DIR):$(CPU_DIRECTORY):$(GFX_DIR):$(AUDIO_DIR)

%.o: %.c
	$(compile)

%.o: %.S
	$(assemble)

clean:
	$(RM) $(OBJECTS) $(OBJECTS:.o=.d) pong.elf pong.elf.map pong.lst pong.bin pong.fbi

.PHONY: all clean
