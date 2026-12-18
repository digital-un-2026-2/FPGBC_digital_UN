# FPGBC digital UN

Repositorio principal para la ingeniería inversa de la [FPGBC](https://funnyplaying.com/products/fpgbc-kit) y el desarrollo propio en hardware y software.

## Equipo Integrador
- Samuel Felipe Hernandez - C.C 1027400044
- Oscar Arias
### Ayuda extra
- David Alejandro Mutumbajoy Martínez
<details>
<summary><h2>Contenido</h2></summary>

- [Guía para el equipo de juego](#guía-para-el-equipo-de-juego)
- [Arquitectura Propuesta](#arquitectura-propuesta)
- [Diagrama de conexiones general](#conexiones-general)
- [Herramientas](#herramientas)
    - [Instalación de herramientas](#instalación-de-herramientas)
    - [Uso de herramientas](#uso-de-las-herramientas)
</details>

## Guía para el equipo de juego

Si vas a programar un juego en C usando la pantalla MIPI DSI (`--video scene`) y los botones físicos de la FPGBC, sigue la **[Guía de inicio rápido para el equipo de juego](docs/guia_equipo_juego.md)**:

- **SoC con pantalla**: `python3 soc/FPGBC_unal_target.py --video scene --build --load`
- **Plantilla y demo interactiva**: [`firmware/test/scene/`](firmware/test/scene/) (`make` + `litex_term /dev/ttyUSB0 --kernel=demo.bin`)
- **Referencia completa de la API gráfica (`gfx.h`)**: [`soc/FPGBC_pantalla/docs/api_grafica.md`](soc/FPGBC_pantalla/docs/api_grafica.md)
- **Integración de Pong y arranque desde cartucho (`--video scene`)**: [`docs/juego_pong.md`](docs/juego_pong.md) y [`firmware/pong/`](firmware/pong/) (motor oficial `video_scene` de `FPGBC_pantalla` + perfiles/Top 3 en EEPROM `lib_unal` + red 1 VS 1 `FPGBC_red` + audio `FPGBC_sonido`, compilación de `pong.bin` y `pong.fbi` para `flashboot` desde `0x20000000`)
- **Grabador USB de cartuchos (`FPGBC_cartucho`)**: [`soc/FPGBC_cartucho/FPGBC_grabador/README.md`](soc/FPGBC_cartucho/FPGBC_grabador/README.md) (programación de imágenes en la Flash NOR de 8 MiB desde `pixi shell`)
- **Periférico de sonido (`FPGBC_sonido`)**: [`docs/sonido.md`](docs/sonido.md) y demo [`firmware/test/audio/`](firmware/test/audio/) (`AudioAPU` con salida PWM + control `TC8002D`, habilitado por defecto con `--audio`)
- **Periférico de red / GB Link (`FPGBC_red`)**: [`docs/red.md`](docs/red.md) (`Link32Host` con UART 8N1 38400 en Verilog para Pong `1 VS 1 CABLE`, habilitable con `--link`)

---

## Arquitectura propuesta
Se propone una arquitectura inspirada fuertemente por la consola [RISCBoy](https://github.com/Wren6991/RISCBoy) desarrollada por Luke Wren adaptada a herramientas diferentes y lo visto en el curso.

![arquitectura_bloques](blocks/out_arc.svg)
---
## Memoria disponible
### Gowin GW2AR-18
Las FPGAs GW2AR corresponden a la serie Arora II de Gowin, y son la variante con memoria RAM integrada.

En su [datasheet](https://cdn.gowinsemi.com.cn/DS226E.pdf) indica que para la referencia EQ144P se tiene memoria PSRAM de 64 Mbits de capacidad con largo de 16 bits, Gowin ofrece un [modulo IP](https://cdn.gowinsemi.com.cn/IPUG525E.pdf) para el control y acceso a esta memoria

Además dispone de 828Kbits de BSRAM repartidos en 46 bloques/celdas de [18Kbits](https://cdn.gowinsemi.com.cn/UG285E.pdf) que pueden ser usados en diferentes modos.

### [Cartucho](https://github.com/digital-un-2026-2/FPGBC_cartucho)
Según lo encontrado por el Equipo Cartucho se dispone de 8 MiB en Flash ROM (`S29GL064N`) y 128 KiB en FRAM (`FM28V100`) a los que se accede mediante un Memory Bank Controller (MBC5).

El controlador unificado Wishbone (`CartridgeWB`, submódulo [`soc/FPGBC_cartucho`](soc/FPGBC_cartucho)) ya está integrado y **validado en hardware** en el SoC principal (`--cartridge`, habilitado por defecto):
- **Flash (8 MiB, solo lectura, 512 bancos):** `0x20000000` (con `FLASH_BOOT_ADDRESS` para arranque automático de imágenes `.fbi`)
- **FRAM (128 KiB, lectura/escritura, 16 bancos):** `0x90000000`
- **Documentación y verificación en placa:** [`docs/cartucho.md`](docs/cartucho.md)
- **Grabador USB de cartuchos:** [`soc/FPGBC_cartucho/FPGBC_grabador/`](soc/FPGBC_cartucho/FPGBC_grabador/README.md)

### [Memoria EEPROM](https://github.com/digital-un-2026-2/FPGBC_eeprom)
Según lo encontrado por el Equipo EEPROM esta memoria tiene una capacidad de 4Kbits con interfaz I2C.

Así, se identifica que la FPGA es quien tiene más memoria, sin embargo, esta no permite almacenamiento permanente que es critico para el almacenamiento de los datos de un juego, por lo tanto esta memoria tiene como propósito el procesamiento interno de imagen, audio y software. Por otro lado la memoria disponible en el cartucho tiene como propósito almacenar el juego, su código y recursos, además de ofrecer memoria RAM extra para las consolas antiguas. Y la memoria EEPROM puede ser util para el almacenamiento de datos no relacionados a los juegos si no al sistema de la consola.

---

## [Soporte para Interrupciones](/soc/femtorv32_intermissum/README.md)


## Conexiones general
![bloques](blocks/out_conn.svg)

### Conexiones por integrado
#### FPGA
#### Memoria Flash
#### [Memoria EEPROM](https://github.com/digital-un-2026-2/FPGBC_eeprom)
#### MCU
#### Convertidores de nivel
#### Amplificador de audio
El subsistema de audio PWM y control del amplificador `TC8002D` (`AudioAPU`, submódulo [`soc/FPGBC_sonido`](soc/FPGBC_sonido)) está integrado en el SoC principal (`--audio`, habilitado por defecto; `--no-audio` para omitirlo):
- `audio_l` (`56`), `audio_r` (`57`), `amp_sd` (`58`, **`0` = altavoz activo**, `1` = *shutdown* del `TC8002D`)
- Botones físicos de volumen (`volume_buttons`, habilitado por defecto con `--volume-buttons`): `up` (`119`) y `down` (`121`, `LVCMOS25`, `PULL_MODE=UP`, activos en bajo)
- **API en C:** [`soc/FPGBC_sonido/CPU-PERIFERICO/sw/audio.h`](soc/FPGBC_sonido/CPU-PERIFERICO/sw/audio.h) y demo interactiva en [`firmware/test/audio/`](firmware/test/audio/).
- **Documentación de integración:** [`docs/sonido.md`](docs/sonido.md).

## Herramientas
Para el proyecto se utilizan las siguientes herramientas
- [Yosys](https://github.com/YosysHQ/yosys)
- [nextpnr](https://github.com/YosysHQ/nextpnr) en su versión para [Gowin](https://www.gowinsemi.com/) (`nextpnr-himbaechel`), compilado localmente en `.nextpnr/` (ver [PSRAM interna](#psram-interna-y-nextpnr))
- [Project Apicula](https://github.com/YosysHQ/apicula), versión con los pines de la PSRAM interna (`vendor/`)
- [openFPGALoader](https://github.com/trabucayre/openFPGALoader)
- [LiteX](https://github.com/enjoy-digital/litex/)
- [gtkwave](https://github.com/gtkwave/gtkwave)
- [Iverilog](https://github.com/steveicarus/iverilog)
- [RISC-V GNU Compiler Toolchain](https://github.com/riscv-collab/riscv-gnu-toolchain) via [xPack GNU RISC-V Embedded GCC](https://github.com/xpack-dev-tools/riscv-none-elf-gcc-xpack)

### Instalación de Herramientas
Para facilitar la instalación y evitar problemas asociados a rutas y dependencias se utiliza [Pixi](https://pixi.prefix.dev/v0.82.0/)

1. Instalar Pixi con [oneliner](https://pixi.prefix.dev/v0.82.0/installation/)

```bash
curl -fsSL https://pixi.sh/install.sh | sh
```

2. Copiar este repositorio y entrar a la carpeta
```bash
git clone ----recurse-submodules https://github.com/digital-un-2026-2/FPGBC_digital_UN.git
cd FPGBC_digital_UN
```
2.1. Si ya tenias el repositorio y necesitas actualizar los submodulos

```bash
git submodule update --init --recursive
```
3. Instalar el espacio de trabajo, si se cambio algo y tienes el repositorio actualizado se hace casi automático.
```bash
[ FPGBC_digital_UN]$ pixi install
```
4. Configurar el entorno: se descarga el RISC-V toolchain, se compila nextpnr (algunos minutos, requiere `git` y conexión a internet), se pide **autorización** para agregar las reglas udev para acceder al usb, también se añade un comando para activar el entorno desde cualquier lugar[^shellnote]. Puede ser necesario volver a ejecutar este comando con algunas actualizaciones del repositorio 
```bash
[ FPGBC_digital_UN]$ pixi run setup-env 
```
5. Reinicie o cree otra terminal
6. Probar que se han instalado las herramientas, se ejecuta un ejemplo de LiteX que conlleva compilación de software, síntesis de hardware y intenta subir a una tarjeta 
```bash
[ FPGBC_digital_UN]$ pixi run test-EDA
```


### Uso de las herramientas
Puede utilizar el entorno y sus herramientas mediante comandos propios de pixi `pixi run <comando>` o puede activar el entorno con los siguientes métodos :

- En la carpeta de repositorio `[ FPGBC_digital_UN]$ pixi shell`
- En cualquier lugar `$ FPGBC_workspace_activate`[^shellnote]

[^shellnote]: El comando `FPGBC_workspace_activate` se añadió al archivo ~/.bashrc, si utiliza otro shell puede que no funcione

### PSRAM interna y nextpnr
La PSRAM integrada en el GW2AR-18 (eLQFP144P) se conecta a la FPGA por pines internos que no están en el empaquetado. Apicula (hasta la 0.36) no incluye ese mapeo para este empaquetado, así que el proyecto usa un wheel modificado en `vendor/apycula-0.36+psram-py3-none-any.whl` que añade los 26 pines (`sip_cst["GW2AR-18C"]["eLQFP144P"]`). Con esto nextpnr coloca los puertos `O_psram_*` / `IO_psram_*` en los IOB internos sin necesidad de `IO_LOC`.

- **nextpnr ya no depende de YoWASP**: `yowasp-nextpnr-himbaechel-gowin` trae una chipdb precompilada sin estos pines. En su lugar `nextpnr-0.11.1` se compila contra la apycula del entorno y se instala en `.nextpnr/` (dentro del proyecto), que pixi añade al `PATH`.
- La compilación la hace `pixi run setup-env`. Si cambia apycula, se recompila con:
```bash
[ FPGBC_digital_UN]$ pixi run build-nextpnr
```
  El script detecta si la chipdb está desactualizada; `FORCE=1 pixi run build-nextpnr` fuerza la recompilación.
- Para regenerar el wheel con otra versión de apycula (por ejemplo, descargando el `.whl` desde PyPI):
```bash
[ FPGBC_digital_UN]$ pixi run python scripts/apycula_psram/make_wheel.py apycula-X.Y-py3-none-any.whl vendor
```
  Luego se actualiza la ruta en `pixi.toml` y se ejecuta `pixi install` y `pixi run build-nextpnr`.

### PSRAM como `main_ram`: límite de bursts en LiteX
**Síntoma:** con la PSRAM como `main_ram` (`GowinHyperRAM`), la BIOS funciona y pasan `mem_test`, `mem_speed` y la verificación por `crc` del firmware cargado. Sin embargo, cualquier firmware cargado con `serialboot` (incluido `litex_bare_metal_demo`) se cuelga o reinicia la BIOS justo después de `Liftoff!`.

**Causa:** el core `hyperbus.py` de LiteX encadena en un mismo burst las lecturas y escrituras a direcciones consecutivas. En la PSRAM interna de Gowin, un burst que cruza una frontera de 32 bytes devuelve datos incorrectos. Al ejecutar código desde la PSRAM, el CPU lee instrucciones consecutivas que forman ese burst, y al pasar de un bloque de 32 B al siguiente recibe instrucciones erróneas. El memtest no lo detecta porque corre desde la ROM y FemtoRV (sin caché) casi nunca genera bursts. En cambio, un bucle de menos de 32 B ejecutado desde la PSRAM sí funciona.

**Solución en LiteX:** [enjoy-digital/litex#2811](https://github.com/enjoy-digital/litex/pull/2811) (merge `d2239f3b`, relacionado con el issue [#2802](https://github.com/enjoy-digital/litex/issues/2802)) agrega el parámetro `burst_boundary` al core HyperRAM, que impide continuar un burst al pasar a un nuevo bloque. `GowinHyperRAM` ahora lo usa con `burst_boundary=32`. El cambio es solo de gateware, no afecta el software (`libbase`) y no cambia la velocidad medida con `mem_speed` (5.0 MiB/s escritura, 3.4 MiB/s lectura).

Por eso `pixi.toml` fija LiteX a un commit que incluye ese PR. Con una versión anterior, la alternativa es `GowinHyperRAM(..., with_bursting=False)`, que resulta más lenta.

## Prueba de SoC mínimo
1. Verificar conexiones físicas
```
cable ft232RL --pins TXD:CTS:DTR:RXD
              --fpga TDI:TDO:TCK:TMS
```
2. Usar el la orden
```bash
[ FPGBC_digital_UN]$ pixi run make -C test/env/min_soc <comando>
```
Con los comandos presentes en el Makefile:
 - sim_cart_calc
 - check_synth
 - build_cart_calc
 - configure_cart_calc
 - load_cart_calc
 - detect



