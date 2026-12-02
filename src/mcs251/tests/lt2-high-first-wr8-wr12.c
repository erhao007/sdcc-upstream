/* LT-2 high-byte-first WR8 <- WR12 register-copy fixture. */

#include <stdint.h>

uint32_t __attribute__ ((noinline))
lt2_high_first_wr8_wr12 (uint32_t value) __reentrant
{
  volatile uint64_t wide = value;

  return (wide >> 16) | (wide << 16);
}

#if defined (LT2_HIGH_FIRST_WR8_WR12_RUNTIME)
volatile __xdata __at (0x010100) uint8_t lt2_high_first_wr8_wr12_status;

void
main (void)
{
  uint32_t got;

  got = lt2_high_first_wr8_wr12 (UINT32_C (0x12345678));
  lt2_high_first_wr8_wr12_status =
    got == UINT32_C (0x56781234) ? 0x55 : 0xee;
  for (;;)
    {
    }
}
#endif
