/*
 * hal_audio.c - Enlace de hal_tone() y control de volumen de Pong con AudioAPU
 * (soc/FPGBC_sonido) y la rueda física de volumen (volume_buttons).
 *
 * Se enlaza con -Wl,--wrap=hal_tone -Wl,--wrap=sound_update para activar el
 * sonido y la rueda de volumen sin modificar el submódulo firmware/FPGBC_juego.
 */
#include <stdbool.h>
#include <stdint.h>

#include <generated/csr.h>
#include <generated/soc.h>

#ifdef CSR_AUDIO_BASE
#include "audio.h"

#ifndef CONFIG_CLOCK_FREQUENCY
#define CONFIG_CLOCK_FREQUENCY 40000000u
#endif

/* volume_buttons_n en FPGBC_unal_platform.py: bit 0 = up (pin 119), bit 1 = down (pin 121) */
#define VOL_BTN_UP_MASK   (1u << 0)
#define VOL_BTN_DOWN_MASK (1u << 1)

static const uint8_t DUTY_LEVELS[] = {0, 4, 8, 16, 32, 64, 128, 192, 255};
#define NUM_DUTY_LEVELS ((uint8_t)(sizeof(DUTY_LEVELS) / sizeof(DUTY_LEVELS[0])))

static bool     audio_ready = false;
static uint8_t  vol_idx     = 6u; /* 128/255 por defecto */
static uint16_t current_hz  = 0u;

#ifdef CSR_VOLUME_BUTTONS_BASE
static uint8_t vol_prev_raw = 0u;
static uint8_t vol_stable   = 0u;
static uint8_t vol_prev     = 0u;
#endif

static void ensure_audio_init(void)
{
    if (!audio_ready) {
        audio_init(CONFIG_CLOCK_FREQUENCY);
        /* TC8002D pin 1 (SHUTDOWN) es activo en alto: 0 = altavoz activo. */
        audio_set_amp(false);
#ifdef CSR_VOLUME_BUTTONS_BASE
        uint8_t raw = (uint8_t)(~volume_buttons_in_read() & (VOL_BTN_UP_MASK | VOL_BTN_DOWN_MASK));
        vol_prev_raw = raw;
        vol_stable   = raw;
        vol_prev     = raw;
#endif
        audio_ready = true;
    }
}

static void apply_tone(uint16_t hz)
{
    uint8_t duty = DUTY_LEVELS[vol_idx];
    if (hz == 0u || duty == 0u) {
        audio_stop();
    } else {
        audio_play_freq((uint32_t)hz, duty);
    }
}

static void poll_volume_buttons(void)
{
#ifdef CSR_VOLUME_BUTTONS_BASE
    uint8_t raw  = (uint8_t)(~volume_buttons_in_read() & (VOL_BTN_UP_MASK | VOL_BTN_DOWN_MASK));
    uint8_t same = (uint8_t)~(raw ^ vol_prev_raw);
    vol_stable   = (uint8_t)((vol_stable & (uint8_t)~same) | (raw & same));
    vol_prev_raw = raw;

    uint8_t pressed = (uint8_t)(vol_stable & (uint8_t)~vol_prev);
    vol_prev        = vol_stable;

    bool changed = false;
    if ((pressed & VOL_BTN_UP_MASK) && (vol_idx + 1u < NUM_DUTY_LEVELS)) {
        vol_idx++;
        changed = true;
    } else if ((pressed & VOL_BTN_DOWN_MASK) && (vol_idx > 0u)) {
        vol_idx--;
        changed = true;
    }

    if (changed && current_hz != 0u) {
        apply_tone(current_hz);
    }
#endif
}
#endif

void __wrap_hal_tone(uint16_t hz);
void __real_sound_update(void);
void __wrap_sound_update(void);

void __wrap_hal_tone(uint16_t hz)
{
#ifdef CSR_AUDIO_BASE
    ensure_audio_init();
    current_hz = hz;
    apply_tone(hz);
#else
    (void)hz;
#endif
}

void __wrap_sound_update(void)
{
#ifdef CSR_AUDIO_BASE
    ensure_audio_init();
    poll_volume_buttons();
#endif
    __real_sound_update();
}
