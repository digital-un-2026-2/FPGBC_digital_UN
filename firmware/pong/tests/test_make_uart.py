"""Comprueba que el Pong enlaza el controlador UART del submódulo de red."""
import os
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[3]
PONG = ROOT / "firmware" / "pong"


class PongUartBuildTest(unittest.TestCase):
    def test_rom_build_uses_red_uart_driver(self):
        build_dir = Path(os.environ.get("PONG_BUILD_DIR", ROOT / "build" / "FPGBC_unal_platform"))
        self.assertTrue((build_dir / "software/include/generated/variables.mak").is_file())
        result = subprocess.run(
            ["make", "-B", "-n", "-C", str(PONG), f"BUILD_DIR={build_dir}", "rom"],
            text=True, capture_output=True, check=True,
        )
        self.assertIn("../../soc/FPGBC_red/firmware/uart_link.c -o uart_link.o", result.stdout)
        self.assertNotIn("link32_hal.o", result.stdout)
        self.assertIn("hal_scene_link32.o uart_link.o gfx.o", result.stdout)


if __name__ == "__main__":
    unittest.main()
