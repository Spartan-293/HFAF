#include <stdint.h>

#define SENSOR_ADDR 0x48U

static uint8_t last_value = 0U;

uint8_t sensor_read(void)
{
    last_value = (uint8_t)(SENSOR_ADDR & 0xFFU);
    return last_value;
}

int main(void)
{
    return (int)sensor_read();
}
