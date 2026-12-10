# Integración del periférico de sonido (`AudioAPU`)

El SoC principal ([`soc/FPGBC_unal_target.py`](../soc/FPGBC_unal_target.py)) integra el submódulo [`soc/FPGBC_sonido`](../soc/FPGBC_sonido) mediante el wrapper LiteX [`AudioAPU`](../soc/FPGBC_sonido/CPU-PERIFERICO/gateware/cores/audio_apu.py), habilitado por defecto (`--audio`, con opción `--no-audio` para omitirlo).

---

## 1. Arquitectura en el SoC

El periférico instancia el módulo RTL [`audio_top.v`](../soc/FPGBC_sonido/CPU-PERIFERICO/rtl/audio_top.v) en el dominio de reloj del sistema (`sys`, 40 MHz por defecto) bajo el nombre `self.audio`, exponiendo tres registros CSR en `<generated/csr.h>`:

| Registro CSR | Campos | Descripción |
| :--- | :--- | :--- |
| `audio_ctrl` | `enable` (`bit 0`), `tone_en` (`bit 1`), `amp_sd` (`bit 2`) | Habilitación general, activación del generador de tono PWM y control directo del pin `amp_sd` del `TC8002D`. |
| `audio_tone` | `half_period` (`bits 0..23`), `duty` (`bits 24..31`) | Semiperíodo en ciclos de `sys_clk` (`sys_clk / (2 * freq_hz)`) y ciclo útil PWM (`0..255`). |
| `audio_status` | `active` (`bit 0`) | Indica si el bloque de audio está habilitado (`audio_ctrl.enable`). |

El driver en C provisto por el submódulo ([`audio.h`](../soc/FPGBC_sonido/CPU-PERIFERICO/sw/audio.h) y [`audio.c`](../soc/FPGBC_sonido/CPU-PERIFERICO/sw/audio.c)) consume directamente estos CSRs con la API:

- `audio_init(uint32_t sys_clk_hz)`
- `audio_set_amp(bool enabled)`
- `audio_play_freq(uint32_t freq_hz, uint8_t duty)`
- `audio_stop(void)`
- `audio_is_active(void)`

---

## 2. Pines físicos en la FPGA (`soc/FPGBC_unal_platform.py`)

Recurso `audio` en [`soc/FPGBC_unal_platform.py`](../soc/FPGBC_unal_platform.py) (`LVCMOS33`, Bank 4):

| Señal | Pin GW2AR-18 | Restricciones | Función |
| :--- | :---: | :--- | :--- |
| `audio_l` | `56` | `LVCMOS33` | Salida PWM canal izquierdo hacia filtro RC / etapa analógica |
| `audio_r` | `57` | `LVCMOS33` | Salida PWM canal derecho hacia filtro RC / etapa analógica |
| `amp_sd` | `58` | `LVCMOS33`, `PULL_MODE=NONE` | Control de *shutdown* del `TC8002D` (`0` = altavoz activo, `1` = apagado) |
| `volume_buttons.up` | `119` | `LVCMOS25`, `PULL_MODE=UP` | Rueda de volumen subir (`volume_buttons_in_read()` bit `0`, activo en bajo) |
| `volume_buttons.down` | `121` | `LVCMOS25`, `PULL_MODE=UP` | Rueda de volumen bajar (`volume_buttons_in_read()` bit `1`, activo en bajo) |

> **Validación en placa (`amp_sd`):** confirmado en la FPGBC física que el pin 1 (`SHUTDOWN`) del `TC8002D` es **activo en alto**: `amp_sd = 0` (`audio_set_amp(false)`) enciende el altavoz, mientras que `amp_sd = 1` lo silencia (los audífonos suenan independientemente al tomar la señal antes del amplificador). Como `audio_init()` en `FPGBC_sonido` inicializa `amp_sd = 1`, conviene llamar `audio_set_amp(false)` inmediatamente después de `audio_init()`.

> **Botones de volumen (`--volume-buttons`):** habilitados por defecto en el SoC como periférico `GPIOIn` (`self.volume_buttons`, deshabilitable con `--no-volume-buttons`). El firmware lee `volume_buttons_in_read()` (`bit 0 = up`, `bit 1 = down`, activos en bajo) para ajustar el ciclo útil PWM (`duty`) o el volumen del juego.

---

## 3. Cómo sintetizar y probar en placa

1. Construir y cargar el SoC (el audio viene habilitado por defecto; usar `--no-audio` para deshabilitarlo):
   ```bash
   python3 soc/FPGBC_unal_target.py --video scene --build --load
   ```
2. Compilar y cargar la demo interactiva de audio por UART ([`firmware/test/audio/`](../firmware/test/audio/)):
   ```bash
   make -C firmware/test/audio
   litex_term /dev/ttyUSB0 --kernel=firmware/test/audio/demo.bin
   ```
3. Usar la consola serie para reproducir notas (`1`..`9`), ajustar volumen PWM (`+` / `-`), detener (`s`) y comprobar la polaridad de `amp_sd` (`a`).
