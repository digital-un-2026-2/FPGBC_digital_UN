# Integración del juego Pong en la FPGBC

En este documento se explica cómo quedó integrado el juego **Pong** dentro de `FPGBC_digital_UN` sobre el SoC LiteX con **todos los periféricos oficiales** (`--video scene` de `FPGBC_pantalla`, PSRAM de 4 MiB, cartucho con `flashboot`, audio PWM + volumen, EEPROM ST24C04 y red GB Link 1 VS 1), cómo compilarlo (`pong.bin` y `pong.fbi`), y cómo cargarlo por serial o **arrancarlo de forma autónoma desde el cartucho**.

## Cómo se conectan las piezas

La idea de la integración es mantener un **bitstream genérico de consola** (sin resintetizar la FPGA por juego) y no duplicar código entre submódulos:

- **`firmware/FPGBC_juego`** *(submódulo)*: aporta la base portable de Pong (`Juegos/Pong/src/{main,link,sound}.c`, `assets/tiles.c`, cabeceras) y la adaptación oficial para la consola en `RISCV-FEMTO/firmware/consola_cart_boot/pong/` (`game.c`, `hal_scene.c`, `scene_hud.h` y `README.md`) con el diseño multi-fila `15 × 15` y persistencia EEPROM sobre `lib_unal`.
- **`soc/FPGBC_pantalla`** *(submódulo)*: aporta el motor gráfico oficial `video_scene` (`VideoSceneMIPIDSIPHY`, `sw/gfx.h` y `sw/gfx.c`) con carga dinámica de sprites, fondo `24 × 24` RGB888 y rejilla HUD multi-fila de `15 × 15` sobre MIPI DSI.
- **`soc/FPGBC_cartucho`** *(submódulo)*: aporta el controlador Wishbone `CartridgeWB` (Flash NOR de 8 MiB en `0x20000000` + FRAM de 128 KiB en `0x90000000`) y la herramienta USB `FPGBC_grabador/` para programar imágenes en el cartucho.
- **`soc/FPGBC_sonido`** *(submódulo)*: aporta el periférico de audio PWM `AudioAPU` y su driver `sw/audio.c` para el amplificador `TC8002D`.
- **`soc/FPGBC_eeprom` y `firmware/lib_unal/`**: aportan el controlador I2C `I2CEEPROMController` (`EEPROM_I2C_BASE = 0x80450000`) y los drivers `eeprom_perfil.h` (3 perfiles con nombre y victorias) y `eeprom_scores.h` (Top 3).
- **`soc/FPGBC_red`** *(submódulo)*: aporta el periférico de red `Link32Host` (UART 8N1 en Verilog a 38400 baudios por el puerto GB Link) y su driver `firmware/uart_link.c` para el modo `1 VS 1 CABLE`.
- **`firmware/pong/`**: contiene el `Makefile`, `linker.ld` y `hal_audio.c` que ensamblan los submódulos anteriores sin duplicar código, generando `pong.bin` (arranque por UART) y `pong.fbi` (arranque `flashboot` desde cartucho).

En [`soc/FPGBC_unal_target.py`](../soc/FPGBC_unal_target.py) el soporte relevante para este flujo consiste en:

- **Arranque desde cartucho (`--cartridge`, habilitado por defecto):** además de mapear `cart_flash` (`0x20000000`, 8 MiB) y `cart_fram` (`0x90000000`, 128 KiB), define `FLASH_BOOT_ADDRESS = 0x2000_0000`, `FLASH_BOOT_REGION_BASE = 0x2000_0000` y `FLASH_BOOT_REGION_SIZE = 0x0080_0000`. Con esto, la BIOS de LiteX busca automáticamente al encender una imagen `.fbi` válida al inicio de la Flash del cartucho, verifica su longitud y CRC32, la copia a `main_ram` y salta a ejecutarla.
- **`--no-cartridge`**: permite omitir el controlador de cartucho si se quiere generar un bitstream solo para probar pantalla y juego por UART.
- **`--scene-roms <carpeta>`** *(opcional)*: sigue disponible para sobrescribir las ROMs `.hex` por defecto en tiempo de síntesis, pero **ya no es necesario para Pong** porque sus gráficos se cargan dinámicamente por software al iniciar.

## Cómo sintetizar, compilar y correr Pong

1. Asegúrate de tener los submódulos actualizados y el entorno Pixi activo:
   ```bash
   git submodule update --init --recursive
   pixi shell
   ```

2. Sintetiza el SoC completo con `--video scene`, PSRAM de 4 MiB (`--integrated-main-ram-size 0`), cartucho, audio, EEPROM y red (`--link` para jugar 1 VS 1 por cable; omite `--link` si vas a cargar el binario por `litex_term`):
   ```bash
   # Modo consola final (arranque autónomo desde cartucho + 1 VS 1 por cable)
   python3 soc/FPGBC_unal_target.py --video scene --link --integrated-main-ram-size 0 --build --flash

   # Modo desarrollo / pruebas por litex_term (sin --link)
   python3 soc/FPGBC_unal_target.py --video scene --integrated-main-ram-size 0 --build --load
   ```

3. Compila el firmware del juego (genera `firmware/pong/pong.bin` y `firmware/pong/pong.fbi`):
   ```bash
   make -C firmware/pong clean && make -C firmware/pong
   ```

   Con `video_scene` + EEPROM (`lib_unal`) + Red (`uart_link`) + Audio (`AudioAPU`), el binario supera los 16 KiB de RAM integrada, por lo que requiere la PSRAM de 4 MiB (`--integrated-main-ram-size 0`). `pong.fbi` agrega la cabecera de 8 bytes de LiteX (`length` + `CRC32` en little-endian).

### Opción A: prueba rápida por UART (GB Link)

```bash
litex_term /dev/ttyUSB0 --kernel=firmware/pong/pong.bin
```

### Opción B: arranque autónomo desde el cartucho

1. Deja el bitstream del SoC guardado en la Flash externa de la FPGA (una sola vez mientras no cambie el hardware):
   ```bash
   python3 soc/FPGBC_unal_target.py --video scene --link --integrated-main-ram-size 0 --build --flash
   ```

2. Copia `pong.fbi` con extensión `.bin` (el grabador acepta `.bin`, `.gb`, `.gbc` y `.hex`) y prográmalo en la NOR del cartucho usando [`soc/FPGBC_cartucho/FPGBC_grabador`](../soc/FPGBC_cartucho/FPGBC_grabador/README.md) desde `pixi shell`:
   ```bash
   cp firmware/pong/pong.fbi firmware/pong/pong_cart.bin
   make -C soc/FPGBC_cartucho/FPGBC_grabador estado
   make -C soc/FPGBC_cartucho/FPGBC_grabador cartucho ROM="$PWD/firmware/pong/pong_cart.bin"
   make -C soc/FPGBC_cartucho/FPGBC_grabador restaurar
   ```

   *(El grabador compila y carga temporalmente su propio bitstream en la SRAM de la FPGA usando las herramientas de Pixi —`yosys`, `nextpnr-himbaechel`, `gowin_pack` y `pyserial`— sin sobrescribir la Flash externa de la FPGA. Al ejecutar `make restaurar` o reiniciar la consola, la FPGA arranca el SoC desde MSPI y la BIOS de LiteX ejecuta `pong` automáticamente desde `0x20000000`. Si el CH32V203 aún no tiene instalado el firmware del grabador, consulta la guía de instalación en [`soc/FPGBC_cartucho/FPGBC_grabador/README.md`](../soc/FPGBC_cartucho/FPGBC_grabador/README.md).)*

## Resolución, paleta y diseño del HUD (`video_scene`)

El panel MIPI DSI de la consola es de **720 × 720** píxeles a ~63 Hz y el motor gráfico oficial `video_scene` (`soc/FPGBC_pantalla`) trabaja sobre una rejilla lógica de **120 × 120** (escalada ×6 en hardware):

| Elemento | En `game.c` | En `video_scene` (lógico) | En el panel físico |
| :--- | :---: | :---: | :---: |
| Pantalla / campo | `160 × 144` | `80 × 72` (en `x = 20..99`, `y = 28..99`) | `480 × 432` px |
| Raquetas (J1 y J2) | `8 × 32` | `4 × 16` (sprites 0 y 1, patrón `0`) | `24 × 96` px |
| Pelota | `8 × 8` | `4 × 4` (sprite 2, patrón `1`) | `24 × 24` px |
| Fondo dinámico (menú / cancha) | — | `24 × 24` RGB888 (paleta azul oscuro `#080C18` / `#0C1220` / `#70B0E0`) | `30 × 30` px por bloque |
| HUD multi-fila | Menús, perfiles, teclado, Top 3, marcador | **15 columnas × 15 filas** (`y = 0..119`, glifos `8 × 8` en `#FFF080`) | `720 × 720` px completos |

Gracias a la extensión multi-fila (`15 × 15`) en `hud_layer.v` de `soc/FPGBC_pantalla` (`gfx_hud_putc_at` / `gfx_hud_puts_at`), el título (`P O N G / FPGBC`, `CONTRA IA / 1 VS 1 / TOP 3`, barra `USUARIO / SCORE` con `>NOMBRE WINS:N`), el teclado `6 × 6` (`A-Z`, `0-9`, `BORRAR`, `OK`), el selector de rival `1 VS 1 LOCAL`, la pantalla `CONECTANDO...` y el marcador de 2 filas (nombres / `TU` arriba + puntajes abajo) se muestran a pantalla completa usando únicamente el motor oficial `video_scene`.

## Botones físicos y controles

El SoC expone los 8 botones físicos de la consola mediante el periférico LiteX `game_buttons` (activos en bajo, con pull-up interno). Los desplazamientos de bit vienen definidos en [`firmware/lib_unal/game_buttons.h`](../firmware/lib_unal/game_buttons.h).

En lugar de usar la rutina de interrupción de ejemplo de `lib_unal/game_buttons.c` (que imprime texto por UART y bloquea 10 ms por pulsación), `hal_scene.c` lee `game_buttons_in_read()` una vez por cuadro sincronizado con el VSync (~63 Hz) y aplica un filtro antirrebote sencillo por bit (dos cuadros consecutivos iguales) para evitar saltos dobles en el menú.

Controles dentro del juego:

| Botón | Función |
| :--- | :--- |
| `UP` / `DOWN` | Mover el cursor en los menús y la raqueta del Jugador 1 |
| `LEFT` / `RIGHT` | Cambiar de perfil de usuario (`EEPROM`) en el título / mover cursor en el teclado |
| `START` | Seleccionar opción, confirmar en teclado, sacar la pelota, pausar / continuar y pedir revancha |
| `SELECT` | Volver al menú anterior, cancelar teclado o salir desde pausa / fin de partida |
| `A` / `B` | Raqueta del Jugador 2 en `1 VS 1 LOCAL`; en el teclado `A` elige letra y `B` borra |
| `Vol+` / `Vol-` | Subir y bajar el volumen del audio PWM (`9` niveles, de silencio a máximo) |

*(Para arrancar rápido una partida contra la IA desde la pantalla inicial: pulsa `START` en `CONTRA IA`, `START` en la dificultad y `START` para sacar.)*

## Estado probado en placa y notas pendientes

El juego fue probado físicamente sobre la FPGBC con pantalla MIPI DSI y botones funcionales. Algunos detalles importantes a tener en cuenta:

- **Sincronización con la pantalla (`gfx_wait_panel_ready` y `gfx_commit`):** `hal_init()` espera a que termine la inicialización LPDT del LCD (`gfx_wait_panel_ready()`) antes de cargar los gráficos dinámicos —clave para que el juego arranque bien de forma autónoma desde el cartucho— y publica cada cuadro con `gfx_commit(true)`.
- **Carga dinámica de gráficos:** implementada en `FPGBC_pantalla` (PR #34) y `FPGBC_juego` (PR #8); `hal_scene.c` carga los patrones de raqueta/pelota, dibuja proceduralmente el fondo `24 × 24` y convierte los tiles 2bpp de `game_tiles` a glifos 1bpp para el HUD sin depender de `--scene-roms`.
- **Logs por UART:** el diagnóstico inicial por consola está protegido bajo `#ifdef HAL_DEBUG` para no enviar texto por el mismo UART que usa el modo `1 VS 1 CABLE` (`hal_link_send` / `hal_link_recv`).
- **Audio:** integrado en [`firmware/pong/hal_audio.c`](../firmware/pong/hal_audio.c) usando `-DUSE_SOUND`, `sound.c` de `FPGBC_juego` y `AudioAPU` (`soc/FPGBC_sonido`) con `amp_sd = 0` (altavoz `TC8002D` activo) y control de volumen mediante la rueda física (`volume_buttons`, pines `119` y `121`).
- **EEPROM (perfiles y Top 3):** integrado en `firmware/FPGBC_juego/RISCV-FEMTO/firmware/consola_cart_boot/pong/game.c` usando los drivers oficiales de `lib_unal` ([`eeprom_perfil.h`](../firmware/lib_unal/eeprom_perfil.h) y [`eeprom_scores.h`](../firmware/lib_unal/eeprom_scores.h)) sobre `EEPROM_I2C_BASE = 0x80450000`. Guarda hasta 3 perfiles con nombre (hasta 7 caracteres) y victorias persistentes, más la tabla `TOP 3` sin duplicar nombres.
- **Red (`1 VS 1 CABLE`):** integrado con [`soc/FPGBC_red`](../soc/FPGBC_red) usando `--link` al sintetizar el SoC y `uart_link.c` (`-DUART_LINK_WRAP`) en [`firmware/pong/Makefile`](../firmware/pong/Makefile). Ver detalles de cableado y síntesis en [`docs/red.md`](red.md).
