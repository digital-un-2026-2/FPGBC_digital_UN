#ifndef EEPROM_SCORES_H
#define EEPROM_SCORES_H

#include <stdbool.h>
#include <stdint.h>

#define MAX_SCORES                 3
#define EEPROM_SCORES_MAX_NAME_LEN 7

typedef struct __attribute__((packed)) {
    char nombre[EEPROM_SCORES_MAX_NAME_LEN + 1];
    uint32_t score;
} HighScore;

bool scores_init(void);
bool scores_reset(void);
bool scores_cargar_top(HighScore top[MAX_SCORES]);
bool scores_registrar(const char *nombre, uint32_t nuevo_score);

#endif
