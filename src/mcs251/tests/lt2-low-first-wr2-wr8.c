/* LT-2 low-byte-first WR2 <- WR8 register-copy fixture. */

#include <stdint.h>

uint32_t __attribute__ ((noinline))
lt2_low_first_wr2_wr8 (uint32_t value) __reentrant
{
  volatile uint32_t v0 = value + 0;
  volatile uint32_t v1 = value + 1;
  volatile uint32_t v2 = value + 2;

  /* Keep this precedence form to exercise the low-byte-first allocator path. */
  return (v0 ^ v1 ^ v2 << 16) | (v0 ^ v1 ^ v2 >> 16);
}

#if defined (LT2_LOW_FIRST_WR2_WR8_RUNTIME)
volatile __xdata __at (0x010100) uint8_t lt2_low_first_wr2_wr8_status;

void
main (void)
{
  uint32_t got;

  got = lt2_low_first_wr2_wr8 (UINT32_C (0x12345678));
  lt2_low_first_wr2_wr8_status =
    got == UINT32_C (0x567a1235) ? 0x55 : 0xee;
  for (;;)
    {
    }
}
#endif
