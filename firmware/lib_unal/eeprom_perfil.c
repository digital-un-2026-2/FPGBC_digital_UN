#include <generated/mem.h>

#ifdef EEPROM_I2C_BASE

#include <stddef.h>
#include <string.h>
#include "eeprom_i2c.h"
#include "eeprom_perfil.h"

/* Zona aislada de eeprom_scores (0x10..0x34 usa 0xA7): 3 ranuras en 0x40..0x91 */
#define EEPROM_PERFIL_BASE_ADDR   0x40
#define EEPROM_PERFIL_SLOT_STRIDE 0x20
#define EEPROM_PERFIL_MAGIC_VAL   0xB8

static uint8_t slot_magic_addr(uint8_t slot) {
    return (uint8_t)(EEPROM_PERFIL_BASE_ADDR + (slot * EEPROM_PERFIL_SLOT_STRIDE));
}

static uint8_t slot_data_addr(uint8_t slot) {
    return (uint8_t)(slot_magic_addr(slot) + 1);
}

static bool guardar_perfil_raw(uint8_t slot, const PerfilJugador *p) {
    if (slot >= MAX_PERFIL_SLOTS || p == NULL) {
        return false;
    }
    uint8_t data_addr = slot_data_addr(slot);
    const uint8_t *bytes = (const uint8_t *)p;
    for (uint8_t i = 0; i < sizeof(PerfilJugador); i++) {
        if (!eeprom_i2c_write_byte((uint8_t)(data_addr + i), bytes[i])) {
            return false;
        }
    }
    return eeprom_i2c_write_byte(slot_magic_addr(slot), EEPROM_PERFIL_MAGIC_VAL);
}

bool perfil_reset(uint8_t slot) {
    if (slot >= MAX_PERFIL_SLOTS) {
        return false;
    }
    PerfilJugador p;
    memset(p.nombre, 0, sizeof(p.nombre));
    strcpy(p.nombre, "---");
    p.victorias = 0;
    return guardar_perfil_raw(slot, &p);
}

static bool init_slot(uint8_t slot) {
    uint8_t magic = 0;
    if (!eeprom_i2c_read_byte(slot_magic_addr(slot), &magic)) {
        return false;
    }
    if (magic != EEPROM_PERFIL_MAGIC_VAL) {
        return perfil_reset(slot);
    }
    return true;
}

bool perfil_init(void) {
    for (uint8_t s = 0; s < MAX_PERFIL_SLOTS; s++) {
        if (!init_slot(s)) {
            return false;
        }
    }
    return true;
}

bool perfil_cargar(uint8_t slot, PerfilJugador *p) {
    if (slot >= MAX_PERFIL_SLOTS || p == NULL) {
        return false;
    }
    if (!init_slot(slot)) {
        return false;
    }
    uint8_t data_addr = slot_data_addr(slot);
    uint8_t *bytes = (uint8_t *)p;
    for (uint8_t i = 0; i < sizeof(PerfilJugador); i++) {
        if (!eeprom_i2c_read_byte((uint8_t)(data_addr + i), &bytes[i])) {
            return false;
        }
    }
    p->nombre[PERFIL_MAX_NAME_LEN] = '\0';
    return true;
}

bool perfil_guardar_nombre(uint8_t slot, const char *nombre, bool reiniciar_victorias) {
    if (slot >= MAX_PERFIL_SLOTS || nombre == NULL) {
        return false;
    }
    PerfilJugador p;
    if (reiniciar_victorias) {
        memset(&p, 0, sizeof(p));
    } else if (!perfil_cargar(slot, &p)) {
        return false;
    }
    memset(p.nombre, 0, sizeof(p.nombre));
    for (int k = 0; k < PERFIL_MAX_NAME_LEN && nombre[k] != '\0'; k++) {
        p.nombre[k] = nombre[k];
    }
    return guardar_perfil_raw(slot, &p);
}

bool perfil_sumar_victoria(uint8_t slot) {
    if (slot >= MAX_PERFIL_SLOTS) {
        return false;
    }
    PerfilJugador p;
    if (!perfil_cargar(slot, &p)) {
        return false;
    }
    p.victorias++;
    return guardar_perfil_raw(slot, &p);
}

#endif
