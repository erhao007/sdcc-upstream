/* LT-2 high-byte-first WR8 <- WR2 register-copy fixture. */

#include <stdint.h>

uint32_t __attribute__ ((noinline))
lt2_high_first_wr8_wr2 (uint32_t value) __reentrant
{
  volatile uint32_t v0 = value + 0;
  volatile uint32_t v1 = value + 1;
  volatile uint32_t v2 = value + 2;

  /* Keep this precedence form to exercise the high-byte-first allocator path. */
  return (v0 ^ v1 ^ v2 >> 16) | (v0 ^ v1 ^ v2 << 16);
}

#if defined (LT2_HIGH_FIRST_WR8_WR2_RUNTIME)
volatile __xdata __at (0x010100) uint8_t lt2_high_first_wr8_wr2_status;

void
main (void)
{
  uint32_t got;

  got = lt2_high_first_wr8_wr2 (UINT32_C (0x12345678));
  lt2_high_first_wr8_wr2_status =
    got == UINT32_C (0x567a1235) ? 0x55 : 0xee;
  for (;;)
    {
    }
}
#endif
