#
# This file is part of LiteX-Boards.
# Tang Nano 20k
# Copyright (c) 2023 Icenowy Zheng <uwu@icenowy.me>
# SPDX-License-Identifier: BSD-2-Clause
#
# Adaptado para FPGBC unal
#

from migen import *

from litex.build.generic_platform import *
from litex.build.gowin.platform import GowinPlatform
from litex.build.gowin.programmer import GowinProgrammer
from litex.build.openfpgaloader import OpenFPGALoader


# IOs ----------------------------------------------------------------------------------------------

_io = [
    # Clk / Rst.
    ("clk40",  0, Pins("11"), IOStandard("LVCMOS33")),

    # GB Link.
    ("GB_Link", 0,
        Subsignal("serial_out", Pins("27")),
        Subsignal("serial_in", Pins("28")),
        Subsignal("clk",Pins("30")),
        Subsignal("clk_oe",Pins("29")),
        IOStandard("LVCMOS33")
    ),

    # SPIFlash.
    ("spiflash", 0,
        Subsignal("cs_n", Pins("94")),
        Subsignal("clk",  Pins("93")),
        Subsignal("miso", Pins("96")),
        Subsignal("mosi", Pins("95")),
        IOStandard("LVCMOS33")
    ),
    
    # EEPROM I2C
    ("eeprom_i2c", 0,
        Subsignal("scl", Pins("24")),
        Subsignal("sda", Pins("23")),
        IOStandard("LVCMOS33")
    ),    

    # Buttons.
    ("game_buttons_n",0,
        Subsignal("a", Pins("51")),
        Subsignal("b", Pins("50")),
        Subsignal("start", Pins("97")),
        Subsignal("select", Pins("98")),
        Subsignal("right", Pins("99")),
        Subsignal("up", Pins("101")),
        Subsignal("down", Pins("100")),
        Subsignal("left", Pins("102")),
        IOStandard("LVCMOS33"),
        Misc("PULL_MODE=UP")
    ),

    ("volume_buttons_n",0,
        Subsignal("up", Pins("119")),
        #Subsignal("push", Pins("120")),
        Subsignal("down",Pins("121")),
        IOStandard("LVCMOS25"),
        Misc("PULL_MODE=UP")
    ),
    #Only for debug
    ("global_rst_n", 0, Pins("120"), IOStandard("LVCMOS25"), Misc("PULL_MODE=UP")),

    #MIPI LDC TODO
        # Cartridge (MBC5: Flash 8 MB + FRAM 128 KB)
        ("cartridge", 0,
            Subsignal("clk",      Pins("60")),
            Subsignal("wr_n",     Pins("61")),
            Subsignal("rd_n",     Pins("62")),
            Subsignal("cs_n",     Pins("63")),
            Subsignal("cmd_oe",   Pins("48")),
            Subsignal("data_dir", Pins("59")),
            Subsignal("addr",     Pins("64 65 66 67 68 69 70 71 72 76 78 79 80 82 83 84")),
            Subsignal("data",     Pins("45 44 43 42 41 40 39 38")),
            IOStandard("LVCMOS33")
        ),

    # Audio PWM + Amplificador TC8002D (FPGBC_sonido)
    ("audio", 0,
        Subsignal("audio_l", Pins("56")),
        Subsignal("audio_r", Pins("57")),
        Subsignal("amp_sd",  Pins("58"), Misc("PULL_MODE=NONE")),
        IOStandard("LVCMOS33")
    ),

    # PSRAM Interna
    # https://github.com/litex-hub/litex-boards/blob/master/litex_boards/platforms/sipeed_tang_nano_9k.py
    # Sin ubicación: nextpnr los restringe a los IOB internos del SiP por nombre
    # (sip_cst GW2AR-18C/eLQFP144P en vendor/apycula-0.32+psram)
    ("O_psram_ck",      0, Pins(2)),
    ("O_psram_ck_n",    0, Pins(2)),
    ("O_psram_cs_n",    0, Pins(2)),
    ("O_psram_reset_n", 0, Pins(2)),
    ("IO_psram_dq",     0, Pins(16)),
    ("IO_psram_rwds",   0, Pins(2)),


    # IOL29B (BANK6): perfil de salida recuperado de original-a.bin.
    ("panel_ctrl_out", 0, Pins("26"), IOStandard("LVCMOS33"),
     Misc("DRIVE=8"), Misc("SLEW_RATE=SLOW"), Misc("PULL_MODE=UP")),
    # BANK5: LVCMOS33 candidato; el CSV identifica los pines, no mide VCCIO5.
    ("backlight_en", 0, Pins("46"), IOStandard("LVCMOS33"), Misc("PULL_MODE=NONE")),
    ("backlight_pwm", 0, Pins("47"), IOStandard("LVCMOS33"), Misc("PULL_MODE=NONE")),
]

_dsi_hs_pins = {"p": "117 115 113", "n": "116 114 112"}
_dsi_lp_pins = {"p": "122 124 126", "n": "123 125 128"}

def _dsi_pins():
    # Cada rama LP llega al conductor por 100 ohmios; HS llega directamente.
    # PULL_MODE=NONE solo rige tras configuración. Ver docs/hardware.md.
    for mode, pins, standard, extras in (
        ("LP", _dsi_lp_pins, "LVCMOS12", (Misc("DRIVE=8"), Misc("SLEW_RATE=FAST"))),
        ("HS", _dsi_hs_pins, "LVDS25", ()),
    ):
        for side, numbers in pins.items():
            for lane, pin in zip(("D0", "D1", "CLK"), numbers.split()):
                yield (f"{mode}_{lane}_{side.upper()}", pin,
                       (IOStandard(standard), Misc("PULL_MODE=NONE"), *extras))


def _dsi_resources():
    # Un recurso por pin para el target de referencia (nombres de puerto fijos)
    # y el mismo conjunto agrupado para el PHY LiteX (VideoGowinMIPIDSIPHY).
    pins = list(_dsi_pins())
    for name, pin, constraints in pins:
        yield (name, 0, Pins(pin), *constraints)
    yield ("mipi_dsi", 0, *[Subsignal(name.lower(), Pins(pin), *constraints)
                            for name, pin, constraints in pins])
    yield ("backlight", 0, Subsignal("en", Pins("46")), Subsignal("pwm", Pins("47")),
           IOStandard("LVCMOS33"), Misc("PULL_MODE=NONE"))



# Platform -----------------------------------------------------------------------------------------

class Platform(GowinPlatform):
    default_clk_name   = "clk40"
    default_clk_period = 1e9/40e6 # 25ns

    def __init__(self, toolchain="apicula"):

        GowinPlatform.__init__(
            self, 
            "GW2AR-LV18EQ144PC8/I7", 
            [*_io, *_dsi_resources()], 
            toolchain=toolchain, 
            devicename="GW2AR-18C"
            )
        #self.toolchain.options["use_mspi_as_gpio"]  = 1
        #self.toolchain.options["use_sspi_as_gpio"]  = 1
        #self.toolchain.options["use_ready_as_gpio"] = 1
        #self.toolchain.options["use_done_as_gpio"]  = 1
        #self.toolchain.options["rw_check_on_ram"]   = 1

    def create_programmer(self, kit="openfpgaloader"):
        #if kit == "gowin":
        #    return GowinProgrammer(self.devicename)
        if kit == "openfpgaloader":
            programmer = OpenFPGALoader(cable="ft232RL")
            programmer.cmd += ["--pins","TXD:CTS:RTS:RXD"]
            #                           TDI:TDO:TCK:TMS
            return programmer
        else:
            raise ValueError(f"Unsupported programmer kit: {kit}")

    def do_finalize(self, fragment):
        GowinPlatform.do_finalize(self, fragment)
        self.add_period_constraint(self.lookup_request(self.default_clk_name, loose=True), self.default_clk_period)
