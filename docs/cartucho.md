# Integración y verificación del controlador de cartucho (`CartridgeWB`)

El SoC principal ([`soc/FPGBC_unal_target.py`](../soc/FPGBC_unal_target.py)) integra el submódulo [`soc/FPGBC_cartucho`](../soc/FPGBC_cartucho) mediante el wrapper LiteX [`CartridgeWB`](../soc/FPGBC_cartucho/FPGBC_cartridge_wb/litex/cart_ctrl_wb_litex.py), habilitado por defecto (`with_cartridge=True`).

---

## 1. Mapa de memoria en el SoC

El controlador unificado (`cart_ctrl_wb.v`) expone la **Flash NOR** (8 MiB, `S29GL064N`) y la **FRAM** (128 KiB, `FM28V100`) del cartucho **EverSave MBC5** en dos ventanas Wishbone de 32 bits:

| Región LiteX | Dirección base | Tamaño | Acceso | Bancos MBC5 |
| :--- | :---: | :---: | :---: | :--- |
| `cart_flash` | `0x20000000` | 8 MiB (`0x00800000`) | Solo lectura (`r`, cacheable) | 512 bancos de 16 KiB (`0x20000000 + N * 0x4000`) |
| `cart_fram` | `0x90000000` | 128 KiB (`0x00020000`) | Lectura/escritura (`rw`, sin caché) | 16 bancos de 8 KiB (`0x90000000 + N * 0x2000`) |

- El controlador administra automáticamente el cambio de banco en el MBC5 (`ROMB0` en `0x2000`, `ROMB1` en `0x3000`, `RAMG` en `0x0000` y `RAMB` en `0x4000`).
- Las escrituras hacia `cart_flash` reciben `ack` y se ignoran sin bloquear el bus.

---

## 2. Pines físicos en la FPGA (`soc/FPGBC_unal_platform.py`)

Recurso `cartridge` en [`soc/FPGBC_unal_platform.py`](../soc/FPGBC_unal_platform.py) (`LVCMOS33`):

| Señal | Pin(es) GW2AR-18 | Función |
| :--- | :--- | :--- |
| `clk`, `wr_n`, `rd_n`, `cs_n` | `60`, `61`, `62`, `63` | Reloj y control del bus de cartucho |
| `cmd_oe` | `48` | Habilitación del buffer de control (`TXB0104`, activo en `1`) |
| `data_dir` | `59` | Dirección del transceptor de datos (`1` lectura, `0` escritura) |
| `addr[0..15]` | `64 65 66 67 68 69 70 71 72 76 78 79 80 82 83 84` | Bus de direcciones `A0..A15` |
| `data[0..7]` | `45 44 43 42 41 40 39 38` | Bus de datos bidireccional `D0..D7` |

---

## 3. Cómo sintetizar y probar en placa

1. Construir y cargar el SoC (el cartucho ya viene habilitado por defecto):
   ```bash
   python3 soc/FPGBC_unal_target.py --build --load
   ```
2. Con el cartucho insertado, abrir la consola de la BIOS de LiteX:
   ```bash
   litex_term /dev/ttyUSB0
   ```
3. Verificar en el prompt `litex>`:
   ```text
   mem_list

   # Flash: banco 0 y cambio de bancos MBC5 (ROMB0)
   mem_read  0x20000000 16
   mem_read  0x20004000 16
   mem_read  0x20008000 16
   mem_read  0x2000C000 16

   # Flash solo lectura (escritura ignorada)
   mem_write 0x20000000 0x11223344
   mem_read  0x20000000 4

   # FRAM: lectura/escritura en bancos 0, 1 y 15 (RAMB)
   mem_write 0x90000000 0x12345678
   mem_write 0x90002000 0xAABBCCDD
   mem_write 0x9001E000 0xCAFEBABE
   mem_read  0x90000000 4
   mem_read  0x90002000 4
   mem_read  0x9001E000 4
   ```

---

## 4. Validación en hardware

Probado en consola física **FPGBC** con cartucho **EverSave MBC5** (`S29GL064N` 8 MiB + `FM28V100` 128 KiB) y el SoC LiteX a 40 MHz desde la BIOS (`litex_term`):

- **Mapa de memoria (`mem_list`):** `cart_flash` (`0x20000000`) y `cart_fram` (`0x90000000`) registrados correctamente.
- **Flash NOR (`0x20000000`):** lectura verificada con imagen de prueba de 64 KiB (patrón continuo `AA BB CC DD EE` en bancos `0..3`), confirmando lectura del banco 0, cambio de bancos MBC5 (`0x20004000`, `0x20008000`, `0x2000C000`), lectura `0xFF` en bancos no grabados y protección de solo lectura frente a escrituras.
- **FRAM (`0x90000000`):** escritura y lectura verificadas en orden *little-endian* correcto (`0x12345678` → `78 56 34 12`), independencia entre bancos (`0`, `1` y `15`), persistencia tras reinicio y `mem_test` cruzando frontera de bancos.
- **Acceso intercalado Flash + FRAM:** transiciones consecutivas entre ambas memorias sin corrupción de datos ni contención en el bus.
- **Hardware físico confirmado:** asignación y polaridad de `cmd_oe` (pin `48`), `data_dir` (pin `59`) y orden no invertido de `D0..D7` (pines `45..38`).

---

## 5. Arranque autónomo de juegos (`flashboot`) y grabador USB

Cuando `--cartridge` está activo, [`soc/FPGBC_unal_target.py`](../soc/FPGBC_unal_target.py) expone las constantes de arranque de LiteX sobre `cart_flash`:

- `FLASH_BOOT_ADDRESS = 0x2000_0000`
- `FLASH_BOOT_REGION_BASE = 0x2000_0000`
- `FLASH_BOOT_REGION_SIZE = 0x0080_0000`

Al iniciar, la BIOS de LiteX busca en `0x20000000` una imagen `.fbi` (cabecera de 8 bytes en *little-endian* con longitud y CRC32 generada con `python3 -m litex.soc.software.crcfbigen <juego>.bin -o <juego>.fbi -f -l`), valida el CRC32, la copia a `main_ram` y la ejecuta automáticamente.

Para programar imágenes en la Flash NOR del cartucho desde `pixi shell` se incluye el grabador USB en [`soc/FPGBC_cartucho/FPGBC_grabador/`](../soc/FPGBC_cartucho/FPGBC_grabador/README.md) (ver flujo completo con Pong en [`docs/juego_pong.md`](juego_pong.md)):

```bash
cp firmware/pong/pong.fbi firmware/pong/pong_cart.bin
make -C soc/FPGBC_cartucho/FPGBC_grabador estado
make -C soc/FPGBC_cartucho/FPGBC_grabador cartucho ROM="$PWD/firmware/pong/pong_cart.bin"
make -C soc/FPGBC_cartucho/FPGBC_grabador restaurar
```
