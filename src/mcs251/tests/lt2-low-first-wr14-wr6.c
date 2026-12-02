/* LT-2 low-byte-first WR14 <- WR6 register-copy fixture. */

#include <stdint.h>

uint64_t __attribute__ ((noinline))
lt2_low_first_wr14_wr6 (volatile uint64_t a, volatile uint64_t b) __reentrant
{
  return ((a + b) << 48) >> 48;
}

#if defined (LT2_LOW_FIRST_WR14_WR6_RUNTIME)
volatile __xdata __at (0x010100) uint8_t lt2_low_first_wr14_wr6_status;

void
main (void)
{
  uint64_t got;

  got = lt2_low_first_wr14_wr6 (
    UINT64_C (0x1234567876543210), UINT64_C (0x2345678765432101));
  lt2_low_first_wr14_wr6_status =
    got == UINT64_C (0x0000000000005311) ? 0x55 : 0xee;
  for (;;)
    {
    }
}
#endif
