#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>

#include <generated/csr.h>
#include <generated/soc.h>
#include <irq.h>
#include <libbase/console.h>
#include <libbase/uart.h>
#include <system.h>

#include "audio.h"

#ifndef CONFIG_CLOCK_FREQUENCY
#define CONFIG_CLOCK_FREQUENCY 40000000u
#endif

/* volume_buttons_n en FPGBC_unal_platform.py: bit 0 = up (pin 119), bit 1 = down (pin 121) */
#define VOL_BTN_UP_MASK   (1u << 0)
#define VOL_BTN_DOWN_MASK (1u << 1)

static const uint8_t DUTY_LEVELS[] = {0, 4, 8, 16, 32, 64, 128, 192, 255};
#define NUM_DUTY_LEVELS (sizeof(DUTY_LEVELS) / sizeof(DUTY_LEVELS[0]))

static const uint32_t TEST_FREQS[] = {
    262u,  /* 1: C4 */
    294u,  /* 2: D4 */
    330u,  /* 3: E4 */
    349u,  /* 4: F4 */
    392u,  /* 5: G4 */
    440u,  /* 6: A4 */
    494u,  /* 7: B4 */
    523u,  /* 8: C5 */
    1000u, /* 9: 1 kHz */
};

static void print_help(void) {
    printf("\n--- Demo interactiva de audio (AudioAPU / TC8002D) ---\n");
    printf("  1..8  : notas C4..C5 (262..523 Hz)\n");
    printf("  9     : tono de prueba 1000 Hz\n");
    printf("  s/esp : detener tono (audio_stop)\n");
    printf("  + / - : subir / bajar volumen (o rueda fisica Vol+ / Vol-)\n");
    printf("  a     : alternar pin amp_sd (0 = altavoz activo, 1 = shutdown)\n");
    printf("  ?     : ver ayuda\n");
}

static void print_state(bool amp_sd, uint32_t freq_hz, uint8_t duty) {
    printf("active=%u amp_sd=%u freq=%lu Hz duty=%u\n",
           audio_is_active(), amp_sd, (unsigned long)freq_hz, duty);
}

int main(void) {
#ifdef CONFIG_CPU_HAS_INTERRUPT
    irq_setmask(0);
    irq_setie(1);
#endif
    uart_init();

    audio_init(CONFIG_CLOCK_FREQUENCY);
    /* TC8002D pin 1 (SHUTDOWN) es activo en alto: 0 habilita el altavoz. */
    bool amp_sd = false;
    audio_set_amp(amp_sd);

    uint8_t duty_idx = 5; /* 64/255 */
    uint32_t current_freq = 0;

#ifdef CSR_VOLUME_BUTTONS_BASE
    uint32_t vol_prev = volume_buttons_in_read();
#endif

    print_help();
    print_state(amp_sd, current_freq, DUTY_LEVELS[duty_idx]);

    while (1) {
        bool changed = false;

        if (readchar_nonblock()) {
            char ch = readchar();

            if (ch >= '1' && ch <= '9') {
                current_freq = TEST_FREQS[ch - '1'];
                audio_play_freq(current_freq, DUTY_LEVELS[duty_idx]);
                changed = true;
            } else if (ch == 's' || ch == ' ') {
                current_freq = 0;
                audio_stop();
                changed = true;
            } else if (ch == '+') {
                if (duty_idx + 1 < NUM_DUTY_LEVELS) {
                    duty_idx++;
                }
                if (current_freq > 0) {
                    audio_play_freq(current_freq, DUTY_LEVELS[duty_idx]);
                }
                changed = true;
            } else if (ch == '-') {
                if (duty_idx > 0) {
                    duty_idx--;
                }
                if (current_freq > 0) {
                    audio_play_freq(current_freq, DUTY_LEVELS[duty_idx]);
                }
                changed = true;
            } else if (ch == 'a') {
                amp_sd = !amp_sd;
                audio_set_amp(amp_sd);
                changed = true;
            } else if (ch == '?') {
                print_help();
            }
        }

#ifdef CSR_VOLUME_BUTTONS_BASE
        uint32_t vol_now = volume_buttons_in_read();
        bool up_pressed = ((vol_prev & VOL_BTN_UP_MASK) != 0u) &&
                          ((vol_now & VOL_BTN_UP_MASK) == 0u);
        bool dn_pressed = ((vol_prev & VOL_BTN_DOWN_MASK) != 0u) &&
                          ((vol_now & VOL_BTN_DOWN_MASK) == 0u);
        vol_prev = vol_now;

        if (up_pressed) {
            if (duty_idx + 1 < NUM_DUTY_LEVELS) {
                duty_idx++;
            }
            if (current_freq > 0) {
                audio_play_freq(current_freq, DUTY_LEVELS[duty_idx]);
            }
            changed = true;
        } else if (dn_pressed) {
            if (duty_idx > 0) {
                duty_idx--;
            }
            if (current_freq > 0) {
                audio_play_freq(current_freq, DUTY_LEVELS[duty_idx]);
            }
            changed = true;
        }
#endif

        if (changed) {
            print_state(amp_sd, current_freq, DUTY_LEVELS[duty_idx]);
        }

        busy_wait(20);
    }
    return 0;
}
