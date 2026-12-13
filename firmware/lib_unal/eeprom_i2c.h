#ifndef EEPROM_I2C_H
#define EEPROM_I2C_H

#include <stdbool.h>
#include <stdint.h>

/*
 * Driver de bajo nivel para el periférico EEPROM I2C (ST24C04, bloque 0: 0x00..0xFF).
 * Usa la dirección base EEPROM_I2C_BASE generada por LiteX en <generated/mem.h>.
 */

bool eeprom_i2c_write_byte(uint8_t addr, uint8_t data);
bool eeprom_i2c_read_byte(uint8_t addr, uint8_t *out_data);

#endif
