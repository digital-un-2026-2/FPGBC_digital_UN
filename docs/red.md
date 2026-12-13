# Integración del periférico de red (`Link32Host` / UART GB Link)

El SoC principal ([`soc/FPGBC_unal_target.py`](../soc/FPGBC_unal_target.py)) integra el submódulo [`soc/FPGBC_red`](../soc/FPGBC_red) mediante el wrapper LiteX [`Link32Host`](../soc/FPGBC_red/gateware/cores/link32_litex.py) usando la opción `--link` (desactivada por defecto con `--no-link` para no interrumpir `litex_term` en el flujo de desarrollo).

---

## 1. Arquitectura en el SoC

Cuando se sintetiza con `--link`, el SoC instancia `self.link32 = Link32Host(platform, gb_link_pads, sys_clk_freq)` en modo UART por defecto (**8N1 a 38400 baudios**, `DIV = 1042` @ 40 MHz) con colas TX/RX de 64 bytes (`Link32Queue`) y control de rol (`RoleControl`).

| Registro CSR (`CSR_LINK32_*`) | Descripción |
| :--- | :--- |
| `link32_role` | `0` = apagado / alta impedancia (valor tras reset), `1` = `HOST`, `2` = `GUEST` (en modo UART ambos habilitan TX/RX por igual). Cambiar de rol reinicia la UART y vacía las colas. |
| `link32_tx_data` / `link32_rx_data` | Byte a transmitir / último byte recibido en los 8 bits bajos. |
| `link32_cmd` | `bit 0` = encolar `tx_data`, `bit 1` = descartar/avanzar el byte en `rx_data`. |
| `link32_status` | `bit 0` = TX con espacio, `bit 1` = RX con dato, `bit 2` = desborde RX, `bit 3` = error de trama. |
| `link32_diag_rate` / `link32_diag_level` | Pulsos por segundo (`[15:0]` SC, `[31:16]` datos) y nivel actual (`bit 0` SC, `bit 1` datos). |

### Relación con la UART de LiteX (`litex_term`)

Los pines `27` (`serial_out`) y `28` (`serial_in`) del conector GB Link son los mismos que usa la consola UART de LiteX (`uart_pads`):

- **Con `--no-link` (por defecto):** los pines `27` y `28` se conectan a la UART de LiteX (`litex_term`, `serialboot` y pruebas interactivas en `firmware/test/*`).
- **Con `--link`:** los pines físicos de `GB_Link` pasan a `Link32Host`, y la UART interna de LiteX queda conectada a señales internas (`tx = Signal()`, `rx = Constant(1)`). De este modo `CSR_UART_BASE` sigue existiendo para que la BIOS y `uart_init()` no se bloqueen, y la consola arranca automáticamente el juego desde el cartucho (`FLASH_BOOT_ADDRESS = 0x20000000`, imagen `.fbi`).

---

## 2. Pines físicos y cableado entre consolas

Recurso `GB_Link` en [`soc/FPGBC_unal_platform.py`](../soc/FPGBC_unal_platform.py) (`LVCMOS33`):

| Señal | Pin GW2AR-18 | Contacto del conector Link | Función en modo UART |
| :--- | :---: | :---: | :--- |
| `serial_out` (`SO` / TX) | `27` | `3` | Salida TX 8N1 a 38400 baudios (habilitada cuando `role != 0`) |
| `serial_in` (`SI` / RX) | `28` | `2` | Entrada RX 8N1 a 38400 baudios |
| `clk_oe` | `29` | *(interno)* | Control local `OE` del traductor `TXS0101` (activo cuando `role != 0`) |
| `clk` (`SC`) | `30` | `5` | Sin uso en modo UART (se mantiene en alta impedancia) |
| `GND` | — | `6` | Tierra común entre ambas consolas |

> **Cableado físico:** el cable debe cruzar los hilos de datos (`2 ↔ 3`, `3 ↔ 2`) y unir tierras (`6 ↔ 6`). **No unir `VCC` (contacto 1)** entre consolas alimentadas por separado.

---

## 3. Integración en firmware (Pong)

El submódulo provee el driver C [`soc/FPGBC_red/firmware/uart_link.c`](../soc/FPGBC_red/firmware/uart_link.c) y [`uart_link.h`](../soc/FPGBC_red/firmware/uart_link.h). En [`firmware/pong/Makefile`](../firmware/pong/Makefile) se compila con `-DUART_LINK_WRAP` y se enlaza con:

```makefile
-Wl,--wrap=hal_link_send -Wl,--wrap=hal_link_recv
```

Esto reemplaza las implementaciones basadas en `libbase/uart.h` de `hal_scene.c` sin modificar el submódulo `firmware/FPGBC_juego`:

- Si el SoC fue sintetizado con `--link` (`CSR_LINK32_BASE` definido), Pong usa automáticamente la UART Verilog a 38400 baudios y enciende el periférico en la primera llamada.
- Si el SoC fue sintetizado con `--no-link`, `uart_link.c` compila igualmente como *stub* inofensivo sin romper el compilado.

---

## 4. Cómo sintetizar, compilar y probar

1. **Verificar simulación y síntesis aislada de la UART Verilog:**
   ```bash
   make -C soc/FPGBC_red sim
   make -C soc/FPGBC_red synth
   ```

2. **Sintetizar y grabar el SoC de consola completo en la Flash de la FPGA** (pantalla oficial `--video scene` + PSRAM de 4 MiB + cartucho + audio + volumen + EEPROM + red):
   ```bash
   python3 soc/FPGBC_unal_target.py --video scene --link --integrated-main-ram-size 0 --build --flash
   ```

3. **Compilar Pong (`pong.bin` y `pong.fbi`) y grabarlo en el cartucho** siguiendo [`docs/juego_pong.md`](juego_pong.md):
   ```bash
   make -C firmware/pong clean && make -C firmware/pong
   cp firmware/pong/pong.fbi firmware/pong/pong_cart.bin
   make -C soc/FPGBC_cartucho/FPGBC_grabador cartucho ROM="$PWD/firmware/pong/pong_cart.bin"
   make -C soc/FPGBC_cartucho/FPGBC_grabador restaurar
   ```

4. En ambas consolas: seleccionar **`1 VS 1`** → **`CABLE`** → **`START`**; las dos consolas intercambian paquetes `LINK_HOLA` y negocian automáticamente `MAESTRO` (J1) y `ESCLAVO` (J2).
