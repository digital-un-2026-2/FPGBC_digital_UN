# Demo interactiva de audio (`AudioAPU`)

Aplicación bare-metal de referencia para probar el periférico de audio PWM (`AudioAPU`, submódulo [`soc/FPGBC_sonido`](../../../soc/FPGBC_sonido)) y el amplificador `TC8002D` sobre el SoC principal (`soc/FPGBC_unal_target.py`, habilitado por defecto con `--audio`).

## Requisitos previos

Desde la raíz de `FPGBC_digital_UN` (con el entorno Pixi activo):

```bash
python3 soc/FPGBC_unal_target.py --build --load
```

## Compilar y cargar en la placa

```bash
cd firmware/test/audio
make
litex_term /dev/ttyUSB0 --kernel=demo.bin
```

## Controles por consola serie

- `1`..`8`: reproducir notas `C4`..`C5` (`262`..`523 Hz`)
- `9`: tono de prueba de `1000 Hz`
- `s` o espacio: detener el tono (`audio_stop()`)
- `+` / `-` (o rueda física **Vol+ / Vol-**): subir / bajar ciclo útil PWM (`0, 4, 8, 16, 32, 64, 128, 192, 255`)
- `a`: alternar el pin `amp_sd` (`0` = altavoz activo, `1` = *shutdown* del `TC8002D`; arranca en `0`)
- `?`: mostrar ayuda

## Documentación completa

- Integración del submódulo en el SoC: [`docs/sonido.md`](../../../docs/sonido.md)
- Referencia del periférico en el submódulo: [`soc/FPGBC_sonido/CPU-PERIFERICO/README.md`](../../../soc/FPGBC_sonido/CPU-PERIFERICO/README.md)
