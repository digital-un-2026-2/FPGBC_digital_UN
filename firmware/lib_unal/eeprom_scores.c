#include <generated/mem.h>

#ifdef EEPROM_I2C_BASE

#include <stddef.h>
#include <string.h>
#include "eeprom_i2c.h"
#include "eeprom_scores.h"

/* Mapa en EEPROM ST24C04: 0x10 (magic) + 0x11..0x34 (3 x 12 bytes) */
#define EEPROM_SCORES_MAGIC_ADDR 0x10
#define EEPROM_SCORES_DATA_ADDR  0x11
#define EEPROM_SCORES_MAGIC_VAL  0xA7

static bool guardar_tabla(const HighScore top[MAX_SCORES]) {
    const uint8_t *p = (const uint8_t *)top;
    for (uint8_t i = 0; i < sizeof(HighScore) * MAX_SCORES; i++) {
        if (!eeprom_i2c_write_byte((uint8_t)(EEPROM_SCORES_DATA_ADDR + i), p[i])) {
            return false;
        }
    }
    return eeprom_i2c_write_byte(EEPROM_SCORES_MAGIC_ADDR, EEPROM_SCORES_MAGIC_VAL);
}

bool scores_reset(void) {
    HighScore v[MAX_SCORES];
    for (int i = 0; i < MAX_SCORES; i++) {
        memset(v[i].nombre, 0, sizeof(v[i].nombre));
        strcpy(v[i].nombre, "---");
        v[i].score = 0;
    }
    return guardar_tabla(v);
}

bool scores_init(void) {
    uint8_t magic = 0;
    if (!eeprom_i2c_read_byte(EEPROM_SCORES_MAGIC_ADDR, &magic)) {
        return false;
    }
    if (magic != EEPROM_SCORES_MAGIC_VAL) {
        return scores_reset();
    }
    return true;
}

bool scores_cargar_top(HighScore top[MAX_SCORES]) {
    if (top == NULL) {
        return false;
    }
    if (!scores_init()) {
        return false;
    }
    uint8_t *p = (uint8_t *)top;
    for (uint8_t i = 0; i < sizeof(HighScore) * MAX_SCORES; i++) {
        if (!eeprom_i2c_read_byte((uint8_t)(EEPROM_SCORES_DATA_ADDR + i), &p[i])) {
            return false;
        }
    }
    for (int j = 0; j < MAX_SCORES; j++) {
        top[j].nombre[EEPROM_SCORES_MAX_NAME_LEN] = '\0';
    }
    return true;
}

bool scores_registrar(const char *nombre, uint32_t nuevo_score) {
    if (nombre == NULL) {
        return false;
    }
    HighScore top[MAX_SCORES];
    if (!scores_cargar_top(top)) {
        return false;
    }

    char norm[EEPROM_SCORES_MAX_NAME_LEN + 1];
    memset(norm, 0, sizeof(norm));
    for (int k = 0; k < EEPROM_SCORES_MAX_NAME_LEN && nombre[k] != '\0'; k++) {
        norm[k] = nombre[k];
    }

    /* Si el jugador ya existe en el Top 3, actualizar en sitio y reordenar sin duplicar */
    for (int i = 0; i < MAX_SCORES; i++) {
        if (strcmp(top[i].nombre, norm) == 0) {
            if (nuevo_score <= top[i].score) {
                return true;
            }
            top[i].score = nuevo_score;
            while (i > 0 && top[i].score > top[i - 1].score) {
                HighScore tmp = top[i - 1];
                top[i - 1] = top[i];
                top[i] = tmp;
                i--;
            }
            return guardar_tabla(top);
        }
    }

    for (int i = 0; i < MAX_SCORES; i++) {
        if (nuevo_score > top[i].score) {
            for (int j = MAX_SCORES - 1; j > i; j--) {
                top[j] = top[j - 1];
            }
            memcpy(top[i].nombre, norm, sizeof(norm));
            top[i].score = nuevo_score;
            return guardar_tabla(top);
        }
    }
    return true;
}

#endif
