# Integración del juego Pong en la FPGBC

En este documento se explica cómo quedó integrado el juego **Pong** del repositorio [`FPGBC_juego`](https://github.com/digital-un-2026-2/FPGBC_juego) dentro de `FPGBC_digital_UN`, cómo compilarlo (`pong.bin` y `pong.fbi`), cómo cargarlo por serial o **arrancarlo de forma autónoma desde el cartucho**, y cómo se mapean la pantalla y los botones físicos sobre el SoC LiteX (`--video scene`).

## Cómo se conectan las piezas

La idea de la integración es mantener un **bitstream genérico de consola** (sin resintetizar la FPGA por juego) y no duplicar código entre submódulos:

- **`firmware/FPGBC_juego`** *(submódulo)*: aporta la lógica portable de Pong (`Juegos/Pong/src`, `include` y `assets`) y la capa de hardware `hal_scene.c` (`RISCV-FEMTO/firmware/consola_cart_boot/pong/hal_scene.c`), que espera la inicialización del panel LCD y carga dinámicamente los sprites, el fondo y la fuente del HUD al arrancar.
- **`soc/FPGBC_pantalla`** *(submódulo)*: aporta el motor gráfico `video_scene` sobre MIPI DSI con soporte de carga dinámica de recursos gráficos (`gfx_pattern_load`, `gfx_bg_set_pixel`, `gfx_font_clear`, `gfx_font_load_glyph` en `sw/gfx.h` y `sw/gfx.c`).
- **`soc/FPGBC_cartucho`** *(submódulo)*: aporta el controlador Wishbone `CartridgeWB` (Flash NOR de 8 MiB en `0x20000000` + FRAM de 128 KiB en `0x90000000`) y la herramienta USB `FPGBC_grabador/` para programar imágenes en el cartucho.
- **`soc/FPGBC_sonido`** *(submódulo)*: aporta el periférico de audio PWM `AudioAPU` y su driver `sw/audio.c` para el amplificador `TC8002D`.
- **`firmware/pong/`**: contiene el `Makefile`, `linker.ld` y `hal_audio.c` (que enlaza `hal_tone()` y `sound_update()` con `AudioAPU` y la rueda física de volumen `volume_buttons` sin modificar `FPGBC_juego`) para compilar todo contra `build/FPGBC_unal_platform` y generar tanto `pong.bin` (arranque por UART) como `pong.fbi` (arranque `flashboot` desde cartucho).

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

2. Sintetiza el SoC genérico con `video_scene` y soporte de cartucho (usa `--load` para pruebas en SRAM o `--flash` para dejarlo persistente en la Flash externa de la FPGA):
   ```bash
   python3 soc/FPGBC_unal_target.py --video scene --build --load
   ```

3. Compila el firmware del juego (genera `firmware/pong/pong.bin` y `firmware/pong/pong.fbi`):
   ```bash
   make -C firmware/pong
   ```

   El binario ocupa **13.86 KiB** (`14192 bytes`) en `main_ram` (cabe en los 16 KiB integrados por defecto, sin necesidad de habilitar la PSRAM) y **0.73 KiB** en `sram` (con `7.27 KiB` libres para la pila). `pong.fbi` agrega la cabecera de 8 bytes de LiteX (`length` + `CRC32` en little-endian, `14200 bytes` en total).

### Opción A: prueba rápida por UART (GB Link)

```bash
litex_term /dev/ttyUSB0 --kernel=firmware/pong/pong.bin
```

### Opción B: arranque autónomo desde el cartucho

1. Deja el bitstream del SoC guardado en la Flash externa de la FPGA (una sola vez mientras no cambie el hardware):
   ```bash
   python3 soc/FPGBC_unal_target.py --video scene --build --flash
   ```

2. Copia `pong.fbi` con extensión `.bin` (el grabador acepta `.bin`, `.gb`, `.gbc` y `.hex`) y prográmalo en la NOR del cartucho usando [`soc/FPGBC_cartucho/FPGBC_grabador`](../soc/FPGBC_cartucho/FPGBC_grabador/README.md) desde `pixi shell`:
   ```bash
   cp firmware/pong/pong.fbi firmware/pong/pong_cart.bin
   make -C soc/FPGBC_cartucho/FPGBC_grabador estado
   make -C soc/FPGBC_cartucho/FPGBC_grabador cartucho ROM="$PWD/firmware/pong/pong_cart.bin"
   make -C soc/FPGBC_cartucho/FPGBC_grabador restaurar
   ```

   *(El grabador compila y carga temporalmente su propio bitstream en la SRAM de la FPGA usando las herramientas de Pixi —`yosys`, `nextpnr-himbaechel`, `gowin_pack` y `pyserial`— sin sobrescribir la Flash externa de la FPGA. Al ejecutar `make restaurar` o reiniciar la consola, la FPGA arranca el SoC desde MSPI y la BIOS de LiteX ejecuta `pong` automáticamente desde `0x20000000`. Si el CH32V203 aún no tiene instalado el firmware del grabador, consulta la guía de instalación en [`soc/FPGBC_cartucho/FPGBC_grabador/README.md`](../soc/FPGBC_cartucho/FPGBC_grabador/README.md).)*

## Resolución y cómo cuadra en la pantalla

El panel MIPI DSI de la consola es de **720 × 720** píxeles a ~63 Hz, pero `video_scene` trabaja sobre una rejilla lógica de **120 × 120** (cada píxel lógico se escala ×6 en hardware).

Como la lógica original de Pong (`game.c`) está pensada en resolución Game Boy (**160 × 144**), `hal_scene.c` divide las coordenadas a la mitad (`>> 1`) y centra el campo en `(OFS_X, OFS_Y) = (20, 28)`:

| Elemento | En `game.c` | En `video_scene` (lógico) | En el panel físico |
| :--- | :---: | :---: | :---: |
| Pantalla / campo | `160 × 144` | `80 × 72` (en `x = 20..99`, `y = 28..99`) | `480 × 432` px |
| Raquetas (J1 y J2) | `8 × 32` | `4 × 16` (sprites 0 y 1, patrón `0`) | `24 × 96` px |
| Pelota | `8 × 8` | `4 × 4` (sprite 2, patrón `1`) | `24 × 24` px |
| Fondo (cancha y red) | Tiles `8 × 8` | `24 × 24` bloques de `5 × 5` | `30 × 30` px por bloque |
| HUD (menú y marcador) | Texto en fondo | 15 columnas × 1 fila en `y = 0..7` | `48` px de alto arriba |

El campo queda centrado horizontalmente con márgenes negros a los lados y sin recortes. Hay un detalle menor en la parte inferior: como el fondo usa bloques de `5 × 5` y la zona jugable mide 56 píxeles lógicos de alto (no es múltiplo de 5), el borde inferior de la pelota y las raquetas alcanza a pisar 1 píxel lógico de la pared gris de abajo.

Respecto al texto, `game.c` sigue escribiendo sus pantallas de menú, pausa y marcador como si tuviera un mapa de tiles de `20 × 18`. `hal_scene.c` guarda ese mapa en memoria y, en cada cuadro, elige una sola fila para mostrar centrada en las 15 columnas del HUD (prioriza la fila con el cursor `>`, luego avisos como `PAUSA` o `GANASTE`, y por último el marcador).

## Botones físicos y controles

El SoC expone los 8 botones físicos de la consola mediante el periférico LiteX `game_buttons` (activos en bajo, con pull-up interno). Los desplazamientos de bit vienen definidos en [`firmware/lib_unal/game_buttons.h`](../firmware/lib_unal/game_buttons.h).

En lugar de usar la rutina de interrupción de ejemplo de `lib_unal/game_buttons.c` (que imprime texto por UART y bloquea 10 ms por pulsación), `hal_scene.c` lee `game_buttons_in_read()` una vez por cuadro sincronizado con el VSync (~63 Hz) y aplica un filtro antirrebote sencillo por bit (dos cuadros consecutivos iguales) para evitar saltos dobles en el menú.

Controles dentro del juego:

| Botón | Función |
| :--- | :--- |
| `UP` / `DOWN` | Mover el cursor en el menú y la raqueta del Jugador 1 |
| `START` | Seleccionar opción, sacar la pelota, pausar / continuar y pedir revancha |
| `SELECT` | Volver al menú anterior o salir desde pausa / fin de partida |
| `A` / `B` | Subir y bajar la raqueta del Jugador 2 en el modo `1 VS 1 LOCAL` |
| `Vol+` / `Vol-` | Subir y bajar el volumen del audio PWM (`9` niveles, de silencio a máximo) |

*(Para arrancar rápido una partida contra la IA desde la pantalla inicial: pulsa `START` en `CONTRA IA`, `START` en la dificultad y `START` para sacar.)*

## Estado probado en placa y notas pendientes

El juego fue probado físicamente sobre la FPGBC con pantalla MIPI DSI y botones funcionales. Algunos detalles importantes a tener en cuenta:

- **Sincronización con la pantalla (`gfx_wait_panel_ready` y `gfx_commit`):** `hal_init()` espera a que termine la inicialización LPDT del LCD (`gfx_wait_panel_ready()`) antes de cargar los gráficos dinámicos —clave para que el juego arranque bien de forma autónoma desde el cartucho— y publica cada cuadro con `gfx_commit(true)`.
- **Carga dinámica de gráficos:** implementada en `FPGBC_pantalla` (PR #34) y `FPGBC_juego` (PR #8); `hal_scene.c` carga los patrones de raqueta/pelota, dibuja proceduralmente el fondo `24 × 24` y convierte los tiles 2bpp de `game_tiles` a glifos 1bpp para el HUD sin depender de `--scene-roms`.
- **Logs por UART:** el diagnóstico inicial por consola está protegido bajo `#ifdef HAL_DEBUG` para no enviar texto por el mismo UART que usa el modo `1 VS 1 CABLE` (`hal_link_send` / `hal_link_recv`).
- **Audio:** integrado en [`firmware/pong/hal_audio.c`](../firmware/pong/hal_audio.c) usando `-DUSE_SOUND`, `sound.c` de `FPGBC_juego` y `AudioAPU` (`soc/FPGBC_sonido`) con `amp_sd = 0` (altavoz `TC8002D` activo) y control de volumen mediante la rueda física (`volume_buttons`, pines `119` y `121`).
