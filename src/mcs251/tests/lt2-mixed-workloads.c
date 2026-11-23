/* LT-2 size/semantic workloads; timing is deliberately not measured here. */
#include <stdint.h>
#include <string.h>

static const __code uint8_t packet[32] = {
    0x51, 0xa3, 0x07, 0x92, 0xfe, 0x13, 0x68, 0x40,
    0xb2, 0x21, 0x7f, 0x00, 0xdf, 0x35, 0x81, 0x66,
    0xc4, 0x19, 0xa0, 0x55, 0xe7, 0x02, 0x73, 0x9c,
    0x10, 0xfa, 0x47, 0x8e, 0x24, 0x6d, 0xb8, 0x3a
};

/* Let the linker place these before the runtime overlay and stack. */
volatile __data uint8_t status;
volatile __data uint32_t results[5];
volatile __xdata __at(0x010120) uint8_t copied[32];

uint32_t mix32(uint32_t x) __reentrant
{
    uint8_t i;
    for (i = 0; i < 32; ++i)
        x = (x ^ (x >> 7)) * UINT32_C(1664525) + UINT32_C(1013904223);
    return x;
}

uint16_t crc16(void) __reentrant
{
    uint16_t crc = 0xffff;
    uint8_t i, b;
    for (i = 0; i < 32; ++i) {
        crc ^= (uint16_t)packet[i] << 8;
        for (b = 0; b < 8; ++b)
            crc = (crc & 0x8000u) ? (crc << 1) ^ 0x1021u : crc << 1;
    }
    return crc;
}

uint32_t branch_scan(void) __reentrant
{
    uint8_t i;
    uint32_t result = 0;
    for (i = 0; i < 32; ++i) {
        uint8_t x = packet[i];
        if (x > 0x80)
            result += (uint32_t)x * (i + 1u);
        else if (x & 1)
            result ^= (uint32_t)x << ((i & 3) * 8);
        else
            result += x;
    }
    return result;
}

uint32_t sort16(void) __reentrant
{
    uint16_t a[16];
    uint8_t i, j;
    uint32_t sum = 0;
    for (i = 0; i < 16; ++i)
        a[i] = ((uint16_t)packet[2 * i] << 8) | packet[2 * i + 1];
    for (i = 1; i < 16; ++i) {
        uint16_t x = a[i];
        j = i;
        while (j && a[j - 1] > x) {
            a[j] = a[j - 1];
            --j;
        }
        a[j] = x;
    }
    for (i = 0; i < 16; ++i)
        sum += (uint32_t)a[i] * (i + 1u);
    return sum;
}

uint32_t overlap_copy(void) __reentrant
{
    uint8_t a[32], i;
    uint32_t sum = 0;
    for (i = 0; i < 32; ++i)
        a[i] = packet[i];
    memmove(a + 3, a, 20);
    memset(a + 1, 0xa5, 2);
    for (i = 0; i < 32; ++i) {
        copied[i] = a[i];
        sum += (uint32_t)a[i] * (i + 1u);
    }
    return sum;
}

void main(void)
{
    status = 0;
    results[0] = mix32(UINT32_C(0x12345678));
    results[1] = crc16();
    results[2] = branch_scan();
    results[3] = sort16();
    results[4] = overlap_copy();
    status = 0x55;
    __asm
        mov dptr,#0
    __endasm;
    for (;;) {}
}
