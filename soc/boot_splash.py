"""Pantalla de arranque animada ``FPGBC_UNAL`` para ``--video scene``.

Reemplaza en tiempo de arranque la escena inicial de Space Invaders sin modificar
el submódulo ``soc/FPGBC_pantalla``:

1. ``stage_boot_splash_roms(rom_dir)`` escribe en ``rom_dir`` un fondo 24x24 con
   estética FPGBC/UNAL, una fuente 8x8 completa (dejando en cero únicamente los
   8 glifos usados por ``"PUNTOS:0000    "`` para evitar cualquier parpadeo en
   el cuadro 0) y patrones de sprite vacíos en el cuadro 0.
2. ``VideoSceneBootSplash`` intercepta la entrada en dominio ``sys`` de
   ``scene_cmd_cdc`` con una FSM liviana que:
   - Limpia la fila 0 y oculta los sprites antes de que encienda el backlight.
   - Tras el primer ``COMMIT``, carga los 8 glifos faltantes y los 3 patrones de
     la barra de carga.
   - Ejecuta una animación tipo Game Boy: ``FPGBC_UNAL`` desciende al centro de
     la pantalla y luego anima ``CARGANDO...`` junto a una barra luminosa de 3
     sprites mientras la BIOS ejecuta ``memtest``, ``serialboot`` y ``flashboot``.
   - Cede el control de forma inmediata y libre de condiciones de carrera en
     cuanto la CPU escribe cualquier registro CSR de ``video_scene``.
"""

from pathlib import Path

from migen import *
from migen.fhdl.specials import Instance
from litex.gen import LiteXModule


# Fuente 8x8 (bit 7 a la izquierda, 1 px de margen a la derecha/abajo).
# Incluye todos los caracteres necesarios para FPGBC_UNAL, CARGANDO...,
# DIGITAL UN y compatibilidad con demos que usan 0-9, A-Z y símbolos básicos.
BOOT_FONT_GLYPHS = {
    "0": (0x3C, 0x66, 0x6E, 0x76, 0x66, 0x66, 0x3C, 0x00),
    "1": (0x18, 0x38, 0x18, 0x18, 0x18, 0x18, 0x7E, 0x00),
    "2": (0x3C, 0x66, 0x06, 0x1C, 0x30, 0x60, 0x7E, 0x00),
    "3": (0x3C, 0x66, 0x06, 0x1C, 0x06, 0x66, 0x3C, 0x00),
    "4": (0x0C, 0x1C, 0x3C, 0x6C, 0x7E, 0x0C, 0x0C, 0x00),
    "5": (0x7E, 0x60, 0x7C, 0x06, 0x06, 0x66, 0x3C, 0x00),
    "6": (0x3C, 0x60, 0x7C, 0x66, 0x66, 0x66, 0x3C, 0x00),
    "7": (0x7E, 0x06, 0x0C, 0x18, 0x18, 0x18, 0x18, 0x00),
    "8": (0x3C, 0x66, 0x66, 0x3C, 0x66, 0x66, 0x3C, 0x00),
    "9": (0x3C, 0x66, 0x66, 0x3E, 0x06, 0x0C, 0x38, 0x00),
    ":": (0x00, 0x18, 0x18, 0x00, 0x00, 0x18, 0x18, 0x00),
    ".": (0x00, 0x00, 0x00, 0x00, 0x00, 0x18, 0x18, 0x00),
    "-": (0x00, 0x00, 0x00, 0x7E, 0x00, 0x00, 0x00, 0x00),
    "_": (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x7E, 0x00),
    "!": (0x18, 0x18, 0x18, 0x18, 0x18, 0x00, 0x18, 0x00),
    "/": (0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x00, 0x00),
    "+": (0x00, 0x18, 0x18, 0x7E, 0x18, 0x18, 0x00, 0x00),
    ">": (0x60, 0x30, 0x18, 0x0C, 0x18, 0x30, 0x60, 0x00),
    "A": (0x3C, 0x66, 0x66, 0x7E, 0x66, 0x66, 0x66, 0x00),
    "B": (0x7C, 0x66, 0x66, 0x7C, 0x66, 0x66, 0x7C, 0x00),
    "C": (0x3C, 0x66, 0x60, 0x60, 0x60, 0x66, 0x3C, 0x00),
    "D": (0x78, 0x6C, 0x66, 0x66, 0x66, 0x6C, 0x78, 0x00),
    "E": (0x7E, 0x60, 0x60, 0x7C, 0x60, 0x60, 0x7E, 0x00),
    "F": (0x7E, 0x60, 0x60, 0x7C, 0x60, 0x60, 0x60, 0x00),
    "G": (0x3C, 0x66, 0x60, 0x6E, 0x66, 0x66, 0x3E, 0x00),
    "H": (0x66, 0x66, 0x66, 0x7E, 0x66, 0x66, 0x66, 0x00),
    "I": (0x3C, 0x18, 0x18, 0x18, 0x18, 0x18, 0x3C, 0x00),
    "J": (0x1E, 0x0C, 0x0C, 0x0C, 0x6C, 0x6C, 0x38, 0x00),
    "K": (0x66, 0x6C, 0x78, 0x70, 0x78, 0x6C, 0x66, 0x00),
    "L": (0x60, 0x60, 0x60, 0x60, 0x60, 0x60, 0x7E, 0x00),
    "M": (0x63, 0x77, 0x7F, 0x6B, 0x63, 0x63, 0x63, 0x00),
    "N": (0x66, 0x76, 0x7E, 0x7E, 0x6E, 0x66, 0x66, 0x00),
    "O": (0x3C, 0x66, 0x66, 0x66, 0x66, 0x66, 0x3C, 0x00),
    "P": (0x7C, 0x66, 0x66, 0x7C, 0x60, 0x60, 0x60, 0x00),
    "Q": (0x3C, 0x66, 0x66, 0x66, 0x6A, 0x6C, 0x36, 0x00),
    "R": (0x7C, 0x66, 0x66, 0x7C, 0x6C, 0x66, 0x66, 0x00),
    "S": (0x3C, 0x66, 0x60, 0x3C, 0x06, 0x66, 0x3C, 0x00),
    "T": (0x7E, 0x18, 0x18, 0x18, 0x18, 0x18, 0x18, 0x00),
    "U": (0x66, 0x66, 0x66, 0x66, 0x66, 0x66, 0x3C, 0x00),
    "V": (0x66, 0x66, 0x66, 0x66, 0x66, 0x3C, 0x18, 0x00),
    "W": (0x63, 0x63, 0x63, 0x6B, 0x7F, 0x77, 0x63, 0x00),
    "X": (0x66, 0x66, 0x3C, 0x18, 0x3C, 0x66, 0x66, 0x00),
    "Y": (0x66, 0x66, 0x66, 0x3C, 0x18, 0x18, 0x18, 0x00),
    "Z": (0x7E, 0x06, 0x0C, 0x18, 0x30, 0x60, 0x7E, 0x00),
}

# Caracteres presentes en hud_layer.v RESET_TEXT ("PUNTOS:0000    ").
# Se dejan en cero en hud_font.hex para que el cuadro 0 salga 100% limpio
# y luego la FSM los escribe en FONT inmediatamente tras el primer COMMIT.
DEFERRED_RESET_CHARS = ("0", ":", "N", "O", "P", "S", "T", "U")

# Patrones 8x8 de la barra luminosa animada (centrados en filas 3..4 -> y=90..93
# cuando SPR_Y = 84, encajando exactamente en el riel bg_y = 18 de y=90..94).
BOOT_BAR_PATTERNS = (
    (0x00, 0x00, 0x00, 0x7E, 0x7E, 0x00, 0x00, 0x00),  # Patrón 0: segmento líder (12x4)
    (0x00, 0x00, 0x00, 0x3C, 0x3C, 0x00, 0x00, 0x00),  # Patrón 1: segmento medio (8x4)
    (0x00, 0x00, 0x00, 0x18, 0x18, 0x00, 0x00, 0x00),  # Patrón 2: estela (4x4)
)


def _boot_bg_pixel(x, y):
    """Devuelve el color RGB888 para la celda (x, y) del fondo 24x24 de arranque.

    El bisel físico de la carcasa FPGBC (ventana 10:9 sobre panel 720x720)
    recorta aproximadamente a partir de y = 108 (fila HUD 13 a la mitad), por
    lo que todo el marco y contenido se mantiene dentro de bg_y = 0..20
    (y = 0..104, 630 px físicos) para quedar 100% visible sin cortes.
    """
    # Zona oculta bajo el bisel inferior físico + borde exterior oscuro.
    if x == 0 or x == 23 or y == 0 or y >= 21:
        return 0x050A14

    # Marco interior (bg_y = 1..20) con esquinas doradas estilo consola UNAL.
    if x in (1, 22) or y in (1, 20):
        if (x in (1, 2, 21, 22)) and (y in (1, 2, 19, 20)):
            return 0xD4AF37
        return 0x1B3B5A

    # Banda central donde aterriza "FPGBC_UNAL" (HUD fila 5 -> y = 40..46,
    # enmarcado por bg_y = 7..9 -> y = 35..49 con márgenes simétricos).
    if y in (6, 10):
        return 0x8C7326 if x in (2, 21) else 0x1E4268
    if y in (7, 8, 9):
        return 0x142C52 if 3 <= x <= 20 else 0x0E203C

    # Riel de la barra de carga animada (bg_y = 15 -> y = 75..79, x = 15..104).
    if y == 15 and 3 <= x <= 20:
        return 0x040810

    # Degradado vertical azul marino profundo en el resto del lienzo visible.
    dist_center = abs(y - 10)
    if dist_center <= 3:
        return 0x0B182E
    if dist_center <= 6:
        return 0x091426
    return 0x07101E


def stage_boot_splash_roms(output_dir):
    """Genera las ROMs ``.hex`` de arranque FPGBC_UNAL en ``output_dir``."""
    dst = Path(output_dir)
    dst.mkdir(parents=True, exist_ok=True)

    # 1. Fondo 24x24 RGB888.
    bg_lines = [
        f"{_boot_bg_pixel(x, y):06x}"
        for y in range(24)
        for x in range(24)
    ]
    (dst / "background_rgb.hex").write_text("\n".join(bg_lines) + "\n", encoding="ascii")

    # 2. Fuente HUD 128x8: glifos completos excepto DEFERRED_RESET_CHARS en 0.
    font_bytes = [0] * (128 * 8)
    for ch, rows in BOOT_FONT_GLYPHS.items():
        if ch in DEFERRED_RESET_CHARS:
            continue
        base = (ord(ch) & 0x7F) * 8
        for r, val in enumerate(rows):
            font_bytes[base + r] = val
    font_lines = [
        " ".join(f"{b:02x}" for b in font_bytes[i : i + 16])
        for i in range(0, len(font_bytes), 16)
    ]
    (dst / "hud_font.hex").write_text("\n".join(font_lines) + "\n", encoding="ascii")

    # 3. Patrones de sprite vacíos en el cuadro 0 (evita ver Space Invaders).
    blank_sprite = "\n".join(["00"] * 8) + "\n"
    for name in ("sprite_pattern.hex", "sprite_fixed_pattern.hex", "sprite_cannon.hex"):
        (dst / name).write_text(blank_sprite, encoding="ascii")

    return dst


class VideoSceneBootSplash(LiteXModule):
    """Controlador hardware de pantalla de arranque animada ``FPGBC_UNAL``.

    Se acopla sobre ``VideoSceneMIPIDSIPHY`` interceptando la entrada en dominio
    ``sys`` de ``scene_cmd_cdc``. Anima de forma autónoma desde reset (mientras
    la BIOS corre ``memtest``/``serialboot``/``flashboot``) y entrega el control
    sin pérdida de comandos en la primera escritura CSR de la CPU.
    """

    def __init__(
        self,
        video_scene,
        sys_clk_freq=40e6,
        drop_step_ms=55,
        anim_step_ms=30,
        drop_step_ticks=None,
        anim_step_ticks=None,
    ):
        drop_ticks = (
            int(drop_step_ticks)
            if drop_step_ticks is not None
            else max(1, int(sys_clk_freq * drop_step_ms / 1000))
        )
        anim_ticks = (
            int(anim_step_ticks)
            if anim_step_ticks is not None
            else max(1, int(sys_clk_freq * anim_step_ms / 1000))
        )

        # Localiza la instancia scene_cmd_cdc dentro de video_scene.
        cdc_inst = None
        for special in video_scene._fragment.specials:
            if isinstance(special, Instance) and special.of == "scene_cmd_cdc":
                cdc_inst = special
                break
        if cdc_inst is None:
            raise RuntimeError("VideoSceneBootSplash: no se encontró instancia scene_cmd_cdc")

        cdc_items = {item.name: item for item in cdc_inst.items}
        cdc_cmd_ready = cdc_items["SYS_CMD_READY"].expr
        cdc_commit_pending = cdc_items["SYS_COMMIT_PENDING"].expr

        # Señal init_done ya sincronizada al dominio sys dentro de video_scene.
        init_done_sys = video_scene._status.fields.init_done

        # Detección de toma de control por parte de la CPU (cualquier CSR de video_scene).
        cpu_write_data = Signal()
        cpu_cmd_pulse = Signal()
        cpu_touch = Signal()
        cpu_claimed = Signal(reset=0)
        cpu_deferred = Signal(reset=0)
        boot_en = Signal()

        self.comb += [
            cpu_write_data.eq(
                video_scene._sprite_cfg.re
                | video_scene._sprite_color.re
                | video_scene._hud_cfg.re
                | video_scene._mem_addr.re
                | video_scene._mem_data.re
            ),
            cpu_cmd_pulse.eq(video_scene._cmd.re & (video_scene._cmd.fields.op != 0)),
            cpu_touch.eq(cpu_write_data | cpu_cmd_pulse),
            boot_en.eq(~cpu_claimed & ~cpu_touch & ~cpu_deferred),
        ]

        self.sync += [
            If(cpu_touch,
                cpu_claimed.eq(1),
            ),
            If(cpu_cmd_pulse & ~cdc_cmd_ready,
                cpu_deferred.eq(1),
            ).Elif(cpu_deferred & cdc_cmd_ready,
                cpu_deferred.eq(0),
            ),
        ]

        # Señales emitidas por la FSM de arranque hacia scene_cmd_cdc.
        boot_cmd_valid = Signal()
        boot_op = Signal(3)
        boot_hud_row = Signal(4)
        boot_hud_col = Signal(4)
        boot_hud_char = Signal(8)
        boot_spr_id = Signal(2)
        boot_spr_x = Signal(8)
        boot_spr_y = Signal(8)
        boot_spr_color = Signal(24)
        boot_spr_pattern = Signal(2)
        boot_spr_enable = Signal()
        boot_mem_addr = Signal(10)
        boot_mem_data = Signal(24)

        # Mux libre de glitches entre boot splash y CPU en las entradas de scene_cmd_cdc.
        orig_cpu_valid = cpu_cmd_pulse | cpu_deferred
        mux_map = {
            "SYS_CMD_VALID":   Mux(boot_en, boot_cmd_valid, orig_cpu_valid),
            "SYS_COMMIT":      Mux(boot_en, boot_op == 1, cdc_items["SYS_COMMIT"].expr),
            "SYS_WRITE_HUD":   Mux(boot_en, boot_op == 2, cdc_items["SYS_WRITE_HUD"].expr),
            "SYS_SET_SPRITE":  Mux(boot_en, boot_op == 3, cdc_items["SYS_SET_SPRITE"].expr),
            "SYS_WRITE_PAT":   Mux(boot_en, boot_op == 4, cdc_items["SYS_WRITE_PAT"].expr),
            "SYS_WRITE_BG":    Mux(boot_en, boot_op == 5, cdc_items["SYS_WRITE_BG"].expr),
            "SYS_WRITE_FONT":  Mux(boot_en, boot_op == 6, cdc_items["SYS_WRITE_FONT"].expr),
            "SYS_HUD_ROW":     Mux(boot_en, boot_hud_row, cdc_items["SYS_HUD_ROW"].expr),
            "SYS_HUD_COL":     Mux(boot_en, boot_hud_col, cdc_items["SYS_HUD_COL"].expr),
            "SYS_HUD_CHAR":    Mux(boot_en, boot_hud_char, cdc_items["SYS_HUD_CHAR"].expr),
            "SYS_SPR_ID":      Mux(boot_en, boot_spr_id, cdc_items["SYS_SPR_ID"].expr),
            "SYS_SPR_X":       Mux(boot_en, boot_spr_x, cdc_items["SYS_SPR_X"].expr),
            "SYS_SPR_Y":       Mux(boot_en, boot_spr_y, cdc_items["SYS_SPR_Y"].expr),
            "SYS_SPR_COLOR":   Mux(boot_en, boot_spr_color, cdc_items["SYS_SPR_COLOR"].expr),
            "SYS_SPR_PATTERN": Mux(boot_en, boot_spr_pattern, cdc_items["SYS_SPR_PATTERN"].expr),
            "SYS_SPR_ENABLE":  Mux(boot_en, boot_spr_enable, cdc_items["SYS_SPR_ENABLE"].expr),
            "SYS_MEM_ADDR":    Mux(boot_en, boot_mem_addr, cdc_items["SYS_MEM_ADDR"].expr),
            "SYS_MEM_DATA":    Mux(boot_en, boot_mem_data, cdc_items["SYS_MEM_DATA"].expr),
        }
        for port_name, expr in mux_map.items():
            cdc_items[port_name].expr = expr

        # Enmascara cmd_ready / commit_pending vistos por la CPU durante un comando diferido.
        patched_cmd_ready = False
        patched_commit_pending = False
        for assign in video_scene._fragment.comb:
            if assign.l is video_scene._status.fields.cmd_ready:
                assign.r = cdc_cmd_ready & ~cpu_deferred & ~(boot_en & boot_cmd_valid)
                patched_cmd_ready = True
            elif assign.l is video_scene._status.fields.commit_pending:
                assign.r = cdc_commit_pending | (cpu_deferred & (video_scene._cmd.fields.op == 1))
                patched_commit_pending = True
        if not (patched_cmd_ready and patched_commit_pending):
            raise RuntimeError("VideoSceneBootSplash: no se encontraron asignaciones de _status")

        # ------------------------------------------------------------------
        # Tablas compactas en LUT para glifos diferidos, patrones y textos.
        # ------------------------------------------------------------------
        deferred_font_entries = []
        for ch in DEFERRED_RESET_CHARS:
            base = (ord(ch) & 0x7F) << 3
            for r, val in enumerate(BOOT_FONT_GLYPHS[ch]):
                deferred_font_entries.append((base | r, val))

        font_addr_lut = Array([Constant(a, 10) for a, _ in deferred_font_entries])
        font_data_lut = Array([Constant(v, 8) for _, v in deferred_font_entries])

        pat_entries = [
            val
            for pat in BOOT_BAR_PATTERNS
            for val in pat
        ]
        pat_data_lut = Array([Constant(v, 8) for v in pat_entries])

        title_str = "FPGBC_UNAL"  # 10 chars -> cols 2..11
        title_lut = Array([Constant(ord(c), 8) for c in title_str])

        # Texto estático tras aterrizaje: "CARGANDO" (row 8, cols 2..9) y
        # "DIGITAL UN" (row 11, cols 2..11), ambos seguros sobre el bisel inferior.
        static_entries = (
            [(8, 2 + i, ord(c)) for i, c in enumerate("CARGANDO")]
            + [(11, 2 + i, ord(c)) for i, c in enumerate("DIGITAL UN")]
        )
        static_row_lut = Array([Constant(r, 4) for r, _, _ in static_entries])
        static_col_lut = Array([Constant(c, 4) for _, c, _ in static_entries])
        static_chr_lut = Array([Constant(ch, 8) for _, _, ch in static_entries])

        # ------------------------------------------------------------------
        # Registros de animación.
        # ------------------------------------------------------------------
        idx = Signal(7)
        drop_row = Signal(4, reset=1)
        bar_x = Signal(8, reset=16)
        bar_dir = Signal(reset=0)  # 0: derecha, 1: izquierda
        dot_div = Signal(4)
        dot_phase = Signal(2, reset=1)
        timer_max = max(drop_ticks, anim_ticks)
        timer = Signal(max=timer_max + 2)

        # Coordenadas de los 3 segmentos de la barra luminosa (track x=16..88).
        spr1_x = Signal(8)
        spr2_x = Signal(8)
        self.comb += [
            If(bar_dir == 0,
                spr1_x.eq(Mux(bar_x >= 26, bar_x - 10, 16)),
                spr2_x.eq(Mux(bar_x >= 34, bar_x - 18, 16)),
            ).Else(
                spr1_x.eq(Mux(bar_x <= 78, bar_x + 10, 88)),
                spr2_x.eq(Mux(bar_x <= 70, bar_x + 18, 88)),
            ),
        ]

        # Helper: emitir un comando cuando cdc_cmd_ready == 1.
        fire = Signal()
        self.comb += fire.eq(boot_en & cdc_cmd_ready)

        # ------------------------------------------------------------------
        # FSM de arranque.
        # ------------------------------------------------------------------
        self.submodules.fsm = fsm = FSM(reset_state="CLEAR_ROW0")

        # 1. Limpia fila 0 ("PUNTOS:0000    " -> espacios) antes del backlight.
        fsm.act("CLEAR_ROW0",
            If(boot_en,
                boot_cmd_valid.eq(1),
                boot_op.eq(2),  # WRITE_HUD
                boot_hud_row.eq(0),
                boot_hud_col.eq(idx[:4]),
                boot_hud_char.eq(ord(" ")),
                If(fire,
                    If(idx == 14,
                        NextValue(idx, 0),
                        NextState("HIDE_SPRITES"),
                    ).Else(
                        NextValue(idx, idx + 1),
                    ),
                ),
            ),
        )

        # 2. Oculta los 3 sprites iniciales en la tabla sombra.
        fsm.act("HIDE_SPRITES",
            If(boot_en,
                boot_cmd_valid.eq(1),
                boot_op.eq(3),  # SET_SPRITE
                boot_spr_id.eq(idx[:2]),
                boot_spr_x.eq(0),
                boot_spr_y.eq(0),
                boot_spr_color.eq(0),
                boot_spr_pattern.eq(0),
                boot_spr_enable.eq(0),
                If(fire,
                    If(idx == 2,
                        NextValue(idx, 0),
                        NextState("WAIT_INIT"),
                    ).Else(
                        NextValue(idx, idx + 1),
                    ),
                ),
            ),
        )

        # 3. Espera a que termine la inicialización LPDT del LCD.
        fsm.act("WAIT_INIT",
            If(boot_en & init_done_sys,
                NextState("COMMIT_CLEAR"),
            ),
        )

        # 4. Publica la limpieza en el primer VSync (fin del cuadro 0).
        fsm.act("COMMIT_CLEAR",
            If(boot_en,
                boot_cmd_valid.eq(1),
                boot_op.eq(1),  # COMMIT
                If(fire,
                    NextState("WAIT_CLEAR_DONE"),
                ),
            ),
        )

        # 5. Espera a que se aplique el COMMIT (fila 0 y sprites ya limpios).
        fsm.act("WAIT_CLEAR_DONE",
            If(boot_en & cdc_cmd_ready & ~cdc_commit_pending,
                NextValue(idx, 0),
                NextState("LOAD_FONT"),
            ),
        )

        # 6. Restaura los 8 glifos diferidos (0, :, N, O, P, S, T, U) en FONT.
        fsm.act("LOAD_FONT",
            If(boot_en,
                boot_cmd_valid.eq(1),
                boot_op.eq(6),  # WRITE_FONT
                boot_mem_addr.eq(font_addr_lut[idx[:6]]),
                boot_mem_data.eq(font_data_lut[idx[:6]]),
                If(fire,
                    If(idx == len(deferred_font_entries) - 1,
                        NextValue(idx, 0),
                        NextState("LOAD_PATTERNS"),
                    ).Else(
                        NextValue(idx, idx + 1),
                    ),
                ),
            ),
        )

        # 7. Carga los 3 patrones de la barra de carga en PATTERN.
        fsm.act("LOAD_PATTERNS",
            If(boot_en,
                boot_cmd_valid.eq(1),
                boot_op.eq(4),  # WRITE_PAT
                boot_mem_addr.eq(idx[:5]),
                boot_mem_data.eq(pat_data_lut[idx[:5]]),
                If(fire,
                    If(idx == len(pat_entries) - 1,
                        NextValue(idx, 0),
                        NextValue(drop_row, 1),
                        NextState("DROP_DRAW"),
                    ).Else(
                        NextValue(idx, idx + 1),
                    ),
                ),
            ),
        )

        # 8a. Borra la fila anterior durante la caída tipo Game Boy de FPGBC_UNAL.
        fsm.act("DROP_CLEAR",
            If(boot_en,
                boot_cmd_valid.eq(1),
                boot_op.eq(2),  # WRITE_HUD
                boot_hud_row.eq(drop_row - 1),
                boot_hud_col.eq(2 + idx[:4]),
                boot_hud_char.eq(ord(" ")),
                If(fire,
                    If(idx == len(title_str) - 1,
                        NextValue(idx, 0),
                        NextState("DROP_DRAW"),
                    ).Else(
                        NextValue(idx, idx + 1),
                    ),
                ),
            ),
        )

        # 8b. Dibuja "FPGBC_UNAL" en la fila actual (cols 2..11).
        fsm.act("DROP_DRAW",
            If(boot_en,
                boot_cmd_valid.eq(1),
                boot_op.eq(2),  # WRITE_HUD
                boot_hud_row.eq(drop_row),
                boot_hud_col.eq(2 + idx[:4]),
                boot_hud_char.eq(title_lut[idx[:4]]),
                If(fire,
                    If(idx == len(title_str) - 1,
                        NextValue(idx, 0),
                        NextValue(timer, drop_ticks),
                        NextState("DROP_WAIT"),
                    ).Else(
                        NextValue(idx, idx + 1),
                    ),
                ),
            ),
        )

        # 8c. Pausa entre pasos de descenso hasta aterrizar en la fila 5.
        fsm.act("DROP_WAIT",
            If(boot_en,
                If(timer == 0,
                    If(drop_row == 5,
                        NextValue(idx, 0),
                        NextState("DRAW_STATIC"),
                    ).Else(
                        NextValue(drop_row, drop_row + 1),
                        NextValue(idx, 0),
                        NextState("DROP_CLEAR"),
                    ),
                ).Else(
                    NextValue(timer, timer - 1),
                ),
            ),
        )

        # 9. Escribe "CARGANDO" (fila 8) y "DIGITAL UN" (fila 11).
        fsm.act("DRAW_STATIC",
            If(boot_en,
                boot_cmd_valid.eq(1),
                boot_op.eq(2),  # WRITE_HUD
                boot_hud_row.eq(static_row_lut[idx[:5]]),
                boot_hud_col.eq(static_col_lut[idx[:5]]),
                boot_hud_char.eq(static_chr_lut[idx[:5]]),
                If(fire,
                    If(idx == len(static_entries) - 1,
                        NextValue(idx, 0),
                        NextState("ANIM_DOTS"),
                    ).Else(
                        NextValue(idx, idx + 1),
                    ),
                ),
            ),
        )

        # 10a. Actualiza los 3 puntos animados de "CARGANDO..." (fila 8, cols 10..12).
        fsm.act("ANIM_DOTS",
            If(boot_en,
                boot_cmd_valid.eq(1),
                boot_op.eq(2),  # WRITE_HUD
                boot_hud_row.eq(8),
                boot_hud_col.eq(10 + idx[:2]),
                boot_hud_char.eq(Mux(idx[:2] < dot_phase, ord("."), ord(" "))),
                If(fire,
                    If(idx == 2,
                        NextValue(idx, 0),
                        NextState("ANIM_SPRITES"),
                    ).Else(
                        NextValue(idx, idx + 1),
                    ),
                ),
            ),
        )

        # 10b. Posiciona los 3 sprites de la barra luminosa (y=69 -> píxeles y=75..78).
        fsm.act("ANIM_SPRITES",
            If(boot_en,
                boot_cmd_valid.eq(1),
                boot_op.eq(3),  # SET_SPRITE
                boot_spr_id.eq(idx[:2]),
                boot_spr_y.eq(69),
                boot_spr_enable.eq(1),
                Case(idx[:2], {
                    0: [
                        boot_spr_x.eq(bar_x),
                        boot_spr_pattern.eq(0),
                        boot_spr_color.eq(0xFFF080),  # Dorado UNAL
                    ],
                    1: [
                        boot_spr_x.eq(spr1_x),
                        boot_spr_pattern.eq(1),
                        boot_spr_color.eq(0x34D399),  # Verde esmeralda
                    ],
                    2: [
                        boot_spr_x.eq(spr2_x),
                        boot_spr_pattern.eq(2),
                        boot_spr_color.eq(0x38BDF8),  # Cian brillante
                    ],
                }),
                If(fire,
                    If(idx == 2,
                        NextValue(idx, 0),
                        NextState("ANIM_COMMIT"),
                    ).Else(
                        NextValue(idx, idx + 1),
                    ),
                ),
            ),
        )

        # 10c. Publica los sprites sincronizados con VSync (sin tearing).
        fsm.act("ANIM_COMMIT",
            If(boot_en,
                boot_cmd_valid.eq(1),
                boot_op.eq(1),  # COMMIT
                If(fire,
                    NextValue(timer, anim_ticks),
                    NextState("ANIM_WAIT"),
                ),
            ),
        )

        # 10d. Espera al siguiente paso de animación y avanza la barra / puntos.
        fsm.act("ANIM_WAIT",
            If(boot_en,
                If(timer != 0,
                    NextValue(timer, timer - 1),
                ).Elif(cdc_cmd_ready & ~cdc_commit_pending,
                    If(bar_dir == 0,
                        If(bar_x >= 86,
                            NextValue(bar_x, 88),
                            NextValue(bar_dir, 1),
                        ).Else(
                            NextValue(bar_x, bar_x + 2),
                        ),
                    ).Else(
                        If(bar_x <= 18,
                            NextValue(bar_x, 16),
                            NextValue(bar_dir, 0),
                        ).Else(
                            NextValue(bar_x, bar_x - 2),
                        ),
                    ),
                    If(dot_div == 9,
                        NextValue(dot_div, 0),
                        NextValue(dot_phase, dot_phase + 1),
                    ).Else(
                        NextValue(dot_div, dot_div + 1),
                    ),
                    NextValue(idx, 0),
                    NextState("ANIM_DOTS"),
                ),
            ),
        )
