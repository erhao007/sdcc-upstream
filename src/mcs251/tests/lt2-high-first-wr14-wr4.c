/* LT-2 high-byte-first WR14 <- WR4 register-copy fixture. */

#include <stdint.h>

long long __attribute__ ((noinline))
lt2_high_first_wr14_wr4 (volatile long long a, volatile long long b) __reentrant
{
  return ((a + b) << 32) >> 32;
}

#if defined (LT2_HIGH_FIRST_WR14_WR4_RUNTIME)
volatile __xdata __at (0x010100) uint8_t lt2_high_first_wr14_wr4_status;

void
main (void)
{
  if (lt2_high_first_wr14_wr4 (
        0x1234567876543210LL, 0x2345678765432101LL) !=
      (long long) -610839791)
    lt2_high_first_wr14_wr4_status = 0xee;
  else
    lt2_high_first_wr14_wr4_status = 0x55;

  for (;;)
    {
    }
}
#endif
