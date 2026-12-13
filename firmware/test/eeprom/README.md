# Demo interactiva de puntajes en EEPROM (`ST24C04`)

Aplicación bare-metal de referencia para validar el controlador maestro I2C (`soc/FPGBC_eeprom`) y la librería `lib_unal/eeprom_scores` (Top 3 de puntajes en direcciones `0x10..0x34`, firma `0xA7`).

## Requisitos previos

Desde la raíz de `FPGBC_digital_UN` (con el entorno Pixi activo):

```bash
python3 soc/FPGBC_unal_target.py --build --load
```

## Compilar y cargar en la placa

```bash
cd firmware/test/eeprom
make
litex_term /dev/ttyUSB0 --kernel=demo.bin
```

## Controles por consola serie

- `n`: registrar un nuevo puntaje (nombre de hasta 7 caracteres + puntaje numérico)
- `x`: restablecer la tabla Top 3 a valores por defecto (`---`, `0`)
- `r`: volver a leer y mostrar la tabla desde la EEPROM
