/* LT-2 high-byte-first WR12 <- WR14 register-copy fixture. */

#include <stdint.h>

uint32_t __attribute__ ((noinline))
lt2_high_first_wr12_wr14 (uint32_t value) __reentrant
{
  volatile uint32_t t = value;

  return (t >> 16) | (t << 16);
}

#if defined (LT2_HIGH_FIRST_WR12_WR14_RUNTIME)
volatile __xdata __at (0x010100) uint8_t lt2_high_first_wr12_wr14_status;

void
main (void)
{
  uint32_t got;

  got = lt2_high_first_wr12_wr14 (UINT32_C (0x12345678));
  lt2_high_first_wr12_wr14_status =
    got == UINT32_C (0x56781234) ? 0x55 : 0xee;
  for (;;)
    {
    }
}
#endif
