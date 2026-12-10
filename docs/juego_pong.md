# Integración del juego Pong en la FPGBC

En este documento se explica cómo quedó integrado el juego **Pong** del repositorio [`FPGBC_juego`](https://github.com/digital-un-2026-2/FPGBC_juego) dentro de `FPGBC_digital_UN`, cómo compilarlo y cargarlo en la consola, y cómo se mapean la pantalla y los botones físicos sobre el SoC LiteX (`--video scene`).

## Cómo se conectan las piezas

La idea de la integración es no duplicar el código del juego ni tocar el submódulo de pantalla:

- **`firmware/FPGBC_juego`** *(submódulo)*: aporta la lógica portable de Pong (`Juegos/Pong/src`, `include` y `assets`), la capa de hardware `hal_scene.c` (`RISCV-FEMTO/firmware/consola_cart_boot/pong/hal_scene.c`) y las ROMs gráficas de cancha, raquetas, pelota y fuente (`RISCV-FEMTO/rtl/consola_cartucho/roms_pong/`).
- **`soc/FPGBC_pantalla`** *(submódulo)*: aporta el motor gráfico `video_scene` sobre MIPI DSI y su librería en C (`sw/gfx.h`, `sw/gfx.c`).
- **`firmware/pong/`**: contiene únicamente el `Makefile` y el `linker.ld` para compilar todo contra `build/FPGBC_unal_platform` y generar `pong.bin`.

Para que `video_scene` use los gráficos de Pong sin modificar archivos dentro de `soc/FPGBC_pantalla`, se agregaron dos opciones en [`soc/FPGBC_unal_target.py`](../soc/FPGBC_unal_target.py):

- `--scene-roms <carpeta>`: copia las ROMs `.hex` personalizadas (`background_rgb.hex`, `hud_font.hex`, `sprite_pattern.hex`, `sprite_fixed_pattern.hex`, `sprite_cannon.hex`) al directorio de gateware antes de sintetizar.
- `--no-cartridge`: permite omitir el controlador de cartucho (habilitado por defecto con `--cartridge`) si se quiere generar un bitstream solo para probar pantalla y juego.

## Cómo sintetizar, compilar y correr Pong

1. Asegúrate de tener los submódulos actualizados y el entorno Pixi activo:
   ```bash
   git submodule update --init --recursive
   pixi shell
   ```

2. Sintetiza y carga el SoC con `video_scene` y las ROMs gráficas de Pong (esto solo hay que repetirlo si cambias el hardware o los `.hex`):
   ```bash
   python3 soc/FPGBC_unal_target.py \
     --video scene \
     --scene-roms firmware/FPGBC_juego/RISCV-FEMTO/rtl/consola_cartucho/roms_pong \
     --build --load
   ```

3. Compila el firmware del juego y cárgalo por el puerto serie del GB Link:
   ```bash
   make -C firmware/pong
   litex_term /dev/ttyUSB0 --kernel=firmware/pong/pong.bin
   ```

El binario ocupa alrededor de **12.9 KiB** en `main_ram` (cabe en los 16 KiB integrados por defecto, sin necesidad de habilitar la PSRAM) y **0.73 KiB** en `sram` (con más de 7 KiB libres para la pila).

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

*(Para arrancar rápido una partida contra la IA desde la pantalla inicial: pulsa `START` en `CONTRA IA`, `START` en la dificultad y `START` para sacar.)*

## Estado probado en placa y notas pendientes

El juego fue probado físicamente sobre la FPGBC con pantalla MIPI DSI y botones funcionales. Algunos detalles importantes a tener en cuenta:

- **Sincronización con la pantalla (`gfx_commit`):** inicialmente `hal_scene.c` esperaba `gfx_is_panel_ready()` al arrancar y, si devolvía `0`, dejaba de llamar a `gfx_commit(true)`, congelando la escena. Se corrigió en el PR #7 de `FPGBC_juego` para publicar siempre con `gfx_commit(true)` en cada cuadro (igual que [`firmware/test/scene/main.c`](../firmware/test/scene/main.c)).
- **Logs por UART:** el diagnóstico inicial por consola está protegido bajo `#ifdef HAL_DEBUG` para no enviar texto por el mismo UART que usa el modo `1 VS 1 CABLE` (`hal_link_send` / `hal_link_recv`).
- **Audio:** `hal_tone()` sigue sin implementar mientras se termina de asignar y conectar el pin del amplificador `TC8002D` en el SoC.
