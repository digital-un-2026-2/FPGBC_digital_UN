#!/usr/bin/env python3

#
# This file is part of LiteX-Boards.
# Tang Nano 20k
# Copyright (c) 2022 Icenowy Zheng <icenowy@aosc.io>
# Copyright (c) 2022 Florent Kermarrec <florent@enjoy-digital.fr>
# SPDX-License-Identifier: BSD-2-Clause
# Tang Nano 9k
# Copyright (c) 2022 Icenowy Zheng <icenowy@aosc.io>
# SPDX-License-Identifier: BSD-2-Clause
#
# Adaptado para FPGBC unal
#

import os
import argparse
import importlib.util
import shutil
import sys
from pathlib import Path

from migen import *
from migen.genlib.resetsync import AsyncResetSynchronizer
from litex.gen import *

from litex.soc.cores.clock.gowin_gw2a import GW2APLL
from litex.soc.integration.soc import *
from litex.soc.integration.soc import SoCRegion
from litex.soc.integration.builder import *
from litex.soc.cores.gpio import GPIOIn

from litex.soc.cores.ram.gowin_hyperram import GowinHyperRAM

import FPGBC_unal_platform
from femtorv32_intermissum import FemtoRVIntermissumIRQ  # Loads local version
from FPGBC_pantalla.gateware.cores.hyperram import SiPPSRAM
from FPGBC_pantalla.gateware.cores.video_mipi import (
    VideoGowinMIPIDSIPHY,
    mipi_dsi_timings,
)
from FPGBC_pantalla.gateware.cores.video_scene import VideoSceneMIPIDSIPHY
from boot_splash import VideoSceneBootSplash, stage_boot_splash_roms
from FPGBC_cartucho.FPGBC_cartridge_wb.litex.cart_ctrl_wb_litex import CartridgeWB
from FPGBC_eeprom.gateware.i2c_litex import I2CEEPROMController
from FPGBC_red.gateware.cores.link32_litex import Link32Host


def _load_audio_apu():
    audio_apu_path = (
        Path(__file__).resolve().parent
        / "FPGBC_sonido"
        / "CPU-PERIFERICO"
        / "gateware"
        / "cores"
        / "audio_apu.py"
    )
    prev_dont_write_bytecode = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location(
            "fpgbc_sonido_audio_apu", audio_apu_path
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = prev_dont_write_bytecode
    return module.AudioAPU


AudioAPU = _load_audio_apu()


# CRG ----------------------------------------------------------------------------------------------


class _CRG(LiteXModule):
    def __init__(
        self,
        platform,
        sys_clk_freq,
        with_video,
        with_hyperram,
        hyperram_clk_ratio="2:1",
    ):
        self.rst = Signal()  # Litex resuelve por detras
        self.cd_sys = ClockDomain()
        self.cd_por = ClockDomain()
        # Clk
        clk40 = platform.request("clk40")
        # Boton push de volumen, unicamente para debug
        rst_n = platform.request("global_rst_n")

        # Power on reset
        por_count = Signal(16, reset=2**16 - 1)
        por_done = Signal()
        self.comb += self.cd_por.clk.eq(clk40)
        self.comb += por_done.eq(por_count == 0)
        self.sync.por += If(~por_done, por_count.eq(por_count - 1))

        reset = Signal()
        self.comb += reset.eq(~por_done | ~rst_n | self.rst)

        # PLL
        self.sys_pll = sys_pll = GW2APLL(
            devicename=platform.devicename, device=platform.device
        )
        self.comb += sys_pll.reset.eq(reset)
        sys_pll.register_clkin(clk40, 40e6)
        sys_pll.create_clkout(self.cd_sys, sys_clk_freq)
        # HyperRAM Clock.
        # El PHY de HyperRAM corre en sys4x con clk_ratio="4:1" y en sys2x con "2:1".
        if with_hyperram:
            if hyperram_clk_ratio == "4:1":
                self.cd_sys4x = ClockDomain()
                sys_pll.create_clkout(self.cd_sys4x, 4 * sys_clk_freq)
            elif hyperram_clk_ratio == "2:1":
                self.cd_sys2x = ClockDomain()
                sys_pll.create_clkout(self.cd_sys2x, 2 * sys_clk_freq)
            else:
                raise ValueError(
                    f"Unsupported HyperRAM clock ratio: {hyperram_clk_ratio}"
                )
        if with_video:
            self.video_pll = video_pll = GW2APLL(
                devicename=platform.devicename, device=platform.device
            )
            self.comb += video_pll.reset.eq(reset)
            video_pll.register_clkin(clk40, 40e6)
            self.cd_mipi_hs = ClockDomain(name="mipi_hs")
            video_pll.create_clkout(self.cd_mipi_hs, 220e6, with_reset=False)
            self.cd_mipi_byte = ClockDomain(name="mipi_byte")
            video_pll.create_clkout(self.cd_mipi_byte, 55e6, with_reset=False)
            self.specials += AsyncResetSynchronizer(
                self.cd_mipi_byte, ~video_pll.locked | reset
            )


# BaseSoC ------------------------------------------------------------------------------------------


class BaseSoC(SoCCore):
    def __init__(
        self,
        toolchain="apicula",
        sys_clk_freq=40e6,
        with_spi_flash=False,
        with_game_buttons=False,
        with_cartridge=False,
        with_audio=False,
        with_volume_buttons=False,
        with_eeprom_i2c=False,
        with_link=False,
        with_boot_splash=True,
        video="",
        rom_dir=None,
        scene_roms=None,
        **kwargs,
    ):

        platform = FPGBC_unal_platform.Platform(toolchain=toolchain)
        # CRG --------------------------------------------------------------------------------------
        # PSRAM integrada: se usa como main_ram cuando no hay RAM integrada
        # (--integrated-main-ram-size 0), igual que en sipeed_tang_nano_9k.
        with_hyperram = not kwargs.get("integrated_main_ram_size", 0)
        hyperram_clk_ratio = "2:1"

        self.crg = _CRG(
            platform, sys_clk_freq, video != "", with_hyperram, hyperram_clk_ratio
        )

        # SoCCore ----------------------------------------------------------------------------------
        class GB_Link_UART_Pads:
            pass

        gb_link_uart_pads = GB_Link_UART_Pads()
        gb_link_pads = platform.request("GB_Link")
        if with_link:
            # Pines 27/28 los usa Link32Host (UART Verilog a 38400); la UART de LiteX
            # queda en señales internas para conservar CSR_UART_BASE y permitir flashboot.
            gb_link_uart_pads.tx = Signal()
            gb_link_uart_pads.rx = Constant(1)
        else:
            gb_link_uart_pads.tx = gb_link_pads.serial_out
            gb_link_uart_pads.rx = gb_link_pads.serial_in

        SoCCore.__init__(
            self,
            platform,
            sys_clk_freq,
            ident="LiteX SoC on FPGBC",
            uart_pads=gb_link_uart_pads,
            **kwargs,
        )

        # Puerto Link 1 VS 1 (UART 8N1 38400 en Verilog, FPGBC_red) --------------------------------
        if with_link:
            self.link32 = Link32Host(platform, gb_link_pads, sys_clk_freq)

        # SPI Flash: 25Q16JVSIQ ----------------------------------------------------------------------
        if with_spi_flash:
            from litespi.modules import W25Q16JV as SpiFlashModule
            from litespi.opcodes import SpiNorFlashOpCodes as Codes

            self.add_spi_flash(mode="1x", module=SpiFlashModule(Codes.READ_1_1_1))

        # HyperRAM/PSRAM ---------------------------------------------------------------------------------
        # https://github.com/litex-hub/litex-boards/blob/master/litex_boards/targets/sipeed_tang_nano_9k.py
        if with_hyperram:

            class HyperRAMPads:
                pass

            hyperram_pads = HyperRAMPads()
            hyperram_pads.clk = platform.request("O_psram_ck")
            hyperram_pads.clk_n = platform.request("O_psram_ck_n")
            hyperram_pads.cs_n = platform.request("O_psram_cs_n")
            hyperram_pads.rst_n = platform.request("O_psram_reset_n")
            hyperram_pads.dq = platform.request("IO_psram_dq")
            hyperram_pads.rwds = platform.request("IO_psram_rwds")
            self.hyperram = SiPPSRAM(
                hyperram_pads, sys_clk_freq=sys_clk_freq, clk_ratio=hyperram_clk_ratio
            )
            # Por que se usa ese clk ratio? Por velocidad, se puede acceder a los datos de la ram antes de que el procesador los necesite
            self.bus.add_slave(
                "main_ram",
                slave=self.hyperram.bus,
                region=SoCRegion(
                    origin=self.mem_map["main_ram"], size=4 * MEGABYTE, mode="rwx"
                ),
            )

        # La ram correcta es PSRAM https://github.com/YosysHQ/apicula/issues/332
        # que considerando instrucciones y datos de 32 bits se considera un _tamaño_ de $\frac{64e6}{8} \frac{1}{2} = 4MB$,
        # ^ puede que esto sea mentira y solo se esta usando uno de los canales que tiene la PSRAM, tiene 2

        # MIPI DSI ----------------------------------------------------------------------------------
        FB_OFFSET = 0x003C0000  # Misma reserva que el diagnóstico validado.
        video_timings = "360x360@63Hz"
        if video == "scene":
            self.video_scene = VideoSceneMIPIDSIPHY(
                platform,
                platform.request("mipi_dsi"),
                rom_dir=rom_dir,
                lock=self.crg.video_pll.locked,
                panel_ctrl=platform.request("panel_ctrl_out"),
                backlight=platform.request("backlight"),
            )
            if scene_roms is not None and rom_dir is not None:
                for name in (
                    "hud_font.hex",
                    "sprite_pattern.hex",
                    "sprite_fixed_pattern.hex",
                    "sprite_cannon.hex",
                    "background_rgb.hex",
                ):
                    src = Path(scene_roms) / name
                    if src.exists():
                        shutil.copyfile(src, Path(rom_dir) / name)
            elif with_boot_splash:
                if rom_dir is not None:
                    stage_boot_splash_roms(rom_dir)
                self.video_boot_splash = VideoSceneBootSplash(
                    self.video_scene,
                    sys_clk_freq=sys_clk_freq,
                )
        elif video and with_hyperram:
            name, timings = mipi_dsi_timings(video_timings)
            hres = timings["h_active"]
            self.video_phy = VideoGowinMIPIDSIPHY(
                platform,
                platform.request("mipi_dsi"),
                sys_clock_domain="sys",
                lock=self.crg.video_pll.locked,
                hres=hres,
                scale=720 // hres,
                panel_ctrl=platform.request("panel_ctrl_out"),
                backlight=platform.request("backlight"),
            )
            self.video_phy.add_csr()
        if video == "framebuffer":
            self.add_video_framebuffer(
                phy=self.video_phy,
                timings=(name, timings),
                clock_domain="mipi_byte",
                format="rgb565",
                fifo_depth=2048,
                region_name="main_ram",
                base=self.mem_map["main_ram"] + FB_OFFSET,
            )
            # if fb_autostart:
            # Sin host/firmware: arrancar el DMA con la base por defecto.
            #    self.video_framebuffer.dma._enable.storage.reset = Constant(1)
        elif video == "terminal":
            self.add_video_terminal(
                phy=self.video_phy, timings=(name, timings), clock_domain="mipi_byte"
            )
        elif video == "colorbars":
            self.add_video_colorbars(
                phy=self.video_phy, timings=(name, timings), clock_domain="mipi_byte"
            )

        # EEPROM I2C (ST24C04) ---------------------------------------------------------------------
        if with_eeprom_i2c:
            eeprom_pads = platform.request("eeprom_i2c")
            self.eeprom_i2c = I2CEEPROMController(
                platform=platform,
                pads=eeprom_pads,
                clk_freq=int(sys_clk_freq),
            )
            self.bus.add_slave(
                name="eeprom_i2c",
                slave=self.eeprom_i2c.bus,
                region=SoCRegion(
                    origin=0x80450000, size=0x00001000, mode="rw", cached=False
                ),
            )

        # Buttons ----------------------------------------------------------------------------------
        if with_game_buttons:
            self.game_buttons = GPIOIn(
                pads=platform.request("game_buttons_n"), with_irq=self.irq.enabled
            )
            if self.irq.enabled:
                self.irq.add("game_buttons", use_loc_if_exists=True)

        # Cartridge (Flash 8 MB + FRAM 128 KB) -----------------------------------------------------
        # `cart_flash` | `0x20000000` | 8 MiB (`0x00800000`) | Solo lectura (`r`, cacheable)
        # `cart_fram` | `0x90000000` | 128 KiB (`0x00020000`) | Lectura/escritura (`rw`, sin caché)
        if with_cartridge:
            cart_pads = platform.request("cartridge")
            self.cartridge = CartridgeWB(platform, cart_pads)
            self.cartridge.add_to_soc(self)
            self.add_constant("FLASH_BOOT_ADDRESS",     0x2000_0000)
            self.add_constant("FLASH_BOOT_REGION_BASE", 0x2000_0000)
            self.add_constant("FLASH_BOOT_REGION_SIZE", 0x0080_0000)

        # Audio (PWM + amplificador TC8002D) -------------------------------------------------------
        if with_audio:
            audio_pads = platform.request("audio")
            self.audio = AudioAPU(platform, audio_pads)

        # Botones de volumen (pines 119 = up, 121 = down, activos en bajo) -------------------------
        if with_volume_buttons:
            self.volume_buttons = GPIOIn(
                pads=platform.request("volume_buttons_n"), with_irq=self.irq.enabled
            )
            if self.irq.enabled:
                self.irq.add("volume_buttons", use_loc_if_exists=True)


# Build --------------------------------------------------------------------------------------------


def main():
    from litex.build.parser import LiteXArgumentParser

    parser = LiteXArgumentParser(
        platform=FPGBC_unal_platform.Platform, description="LiteX SoC on Tang Nano 20K."
    )
    parser.add_target_argument("--flash", action="store_true", help="Flash bitstream.")
    # parser.add_target_argument("--prog-kit",       default="openfpgaloader", help="Programmer select from Gowin/openFPGALoader.")
    parser.add_target_argument(
        "--sys-clk-freq", default=40e6, type=float, help="System clock frequency."
    )
    # parser.add_target_argument("--with-spi-flash", action="store_true",      help="Enable memory-mapped SPI flash.")
    # parser.add_argument("--with-gb-link-uart",action="store_true",default=True,help="UART via GB Link Port")
    parser.add_target_argument(
        "--with-game-buttons", action="store_true", help="Habilitar botones de juego"
    )
    parser.add_target_argument(
        "--eeprom-i2c",
        "--with-eeprom-i2c",
        dest="with_eeprom_i2c",
        action=argparse.BooleanOptionalAction,
        help="Habilitar controlador EEPROM I2C (ST24C04)",
    )
    parser.add_target_argument(
        "--cartridge",
        dest="with_cartridge",
        action=argparse.BooleanOptionalAction,
        help="Habilitar controlador de cartucho (Flash + FRAM)",
    )
    parser.add_target_argument(
        "--audio",
        dest="with_audio",
        action=argparse.BooleanOptionalAction,
        help="Habilitar periférico de audio PWM (AudioAPU / TC8002D)",
    )
    parser.add_target_argument(
        "--volume-buttons",
        dest="with_volume_buttons",
        action=argparse.BooleanOptionalAction,
        help="Habilitar botones físicos de volumen (up/down)",
    )
    parser.add_target_argument(
        "--link",
        dest="with_link",
        action=argparse.BooleanOptionalAction,
        help="Habilitar UART Verilog en el puerto GB Link (Link32Host, desactiva litex_term por Link)",
    )
    parser.add_target_argument(
        "--scene-roms",
        default=None,
        help="Carpeta con ROMs .hex personalizadas para --video scene",
    )
    parser.add_target_argument(
        "--boot-splash",
        dest="with_boot_splash",
        action=argparse.BooleanOptionalAction,
        help="Habilitar pantalla animada FPGBC_UNAL de arranque en --video scene",
    )
    parser.add_argument(
        "--video",
        choices=("framebuffer", "colorbars", "terminal", "scene"),
        default="colorbars",
    )
    parser.set_defaults(
        cpu_type="femtorv",
        cpu_variant="intermissum",  # Soporte para interrupciones, no tiene soporte por parte de LiteX
        toolchain="apicula",
        integrated_main_ram_size=0x4000,  # 16KiB ~16KB
        with_game_buttons=True,
        with_eeprom_i2c=True,
        with_cartridge=True,
        with_audio=True,
        with_volume_buttons=True,
        with_link=False,
        with_boot_splash=True,
    )
    args = parser.parse_args()
    output_dir = Path(
        parser.builder_argdict.get("output_dir") or "build/FPGBC_unal_platform"
    )
    soc = BaseSoC(
        toolchain=args.toolchain,
        sys_clk_freq=args.sys_clk_freq,
        # with_spi_flash       = args.with_spi_flash,
        with_game_buttons=args.with_game_buttons,
        with_volume_buttons=args.with_volume_buttons,
        with_eeprom_i2c=args.with_eeprom_i2c,
        video=args.video,
        rom_dir=output_dir / "gateware",
        scene_roms=args.scene_roms,
        with_cartridge=args.with_cartridge,
        with_audio=args.with_audio,
        with_link=args.with_link,
        with_boot_splash=args.with_boot_splash,
        **parser.soc_argdict,
    )

    builder = Builder(soc, **parser.builder_argdict)
    builder.add_software_package(
        name="lib_unal",
        src_dir=os.path.abspath(
            os.path.join(os.path.dirname(__file__), "../firmware/lib_unal")
        ),
    )
    builder.add_software_library(name="lib_unal")
    if args.build:
        builder.build(**parser.toolchain_argdict)

    if args.load:
        prog = soc.platform.create_programmer()
        prog.load_bitstream(builder.get_bitstream_filename(mode="sram"))

    if args.flash:
        prog = soc.platform.create_programmer()
        prog.flash(
            0, builder.get_bitstream_filename(mode="flash", ext=".fs"), external=True
        )


if __name__ == "__main__":
    main()
