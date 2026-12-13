#include <generated/mem.h>

#ifdef EEPROM_I2C_BASE

#include <stddef.h>
#include "eeprom_i2c.h"

#define I2C_ADDR   (*(volatile uint32_t *)(EEPROM_I2C_BASE + 0x00))
#define I2C_DATA   (*(volatile uint32_t *)(EEPROM_I2C_BASE + 0x04))
#define I2C_CTRL   (*(volatile uint32_t *)(EEPROM_I2C_BASE + 0x08))
#define I2C_STATUS (*(volatile uint32_t *)(EEPROM_I2C_BASE + 0x0C))

#define I2C_CTRL_WRITE    0x01u
#define I2C_CTRL_READ     0x02u
#define I2C_STATUS_BUSY   0x01u
#define I2C_STATUS_ACKERR 0x02u

#define I2C_TIMEOUT_LOOPS 2000000UL

static bool i2c_wait_ready(void) {
    uint32_t timeout = I2C_TIMEOUT_LOOPS;
    while (I2C_STATUS & I2C_STATUS_BUSY) {
        if (--timeout == 0) {
            return false;
        }
    }
    return true;
}

bool eeprom_i2c_write_byte(uint8_t addr, uint8_t data) {
    if (!i2c_wait_ready()) {
        return false;
    }
    I2C_ADDR = addr;
    I2C_DATA = data;
    I2C_CTRL = I2C_CTRL_WRITE;
    if (!i2c_wait_ready()) {
        return false;
    }
    return (I2C_STATUS & I2C_STATUS_ACKERR) == 0;
}

bool eeprom_i2c_read_byte(uint8_t addr, uint8_t *out_data) {
    if (out_data == NULL) {
        return false;
    }
    if (!i2c_wait_ready()) {
        return false;
    }
    I2C_ADDR = addr;
    I2C_CTRL = I2C_CTRL_READ;
    if (!i2c_wait_ready()) {
        return false;
    }
    if (I2C_STATUS & I2C_STATUS_ACKERR) {
        return false;
    }
    *out_data = (uint8_t)(I2C_DATA & 0xFFu);
    return true;
}

#endif
