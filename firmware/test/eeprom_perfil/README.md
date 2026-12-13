# Demo interactiva de perfiles de jugador en EEPROM (`ST24C04`)

Aplicación bare-metal de referencia para validar `lib_unal/eeprom_perfil` (3 ranuras de perfil de jugador con nombre de hasta 12 caracteres y contador de victorias en direcciones `0x40..0x91`, firma `0xB8`).

## Requisitos previos

Desde la raíz de `FPGBC_digital_UN` (con el entorno Pixi activo):

```bash
python3 soc/FPGBC_unal_target.py --build --load
```

## Compilar y cargar en la placa

```bash
cd firmware/test/eeprom_perfil
make
litex_term /dev/ttyUSB0 --kernel=demo.bin
```

## Controles por consola serie

- `1`: mostrar las 3 ranuras guardadas
- `2`: seleccionar la ranura activa (`1`, `2` o `3`)
- `3`: registrar un nuevo nombre en la ranura activa (reinicia victorias a `0`)
- `4`: sumar `+1` victoria en la ranura activa
- `5`: restablecer la ranura activa (`---`, `0` victorias)
