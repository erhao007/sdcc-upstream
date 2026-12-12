/* LT-2 high-byte-first WR12 <- WR6 register-copy fixture. */

#include <stdint.h>

typedef union
{
  uint32_t l;
  uint8_t c[4];
} lt2_high_first_wr12_wr6_long_t;

#if defined (__SDCC_MODEL_LARGE)
volatile __idata uint32_t lt2_high_first_wr12_wr6_t =
  UINT32_C (0x12345678);
#else
volatile uint32_t lt2_high_first_wr12_wr6_t = UINT32_C (0x12345678);
#endif

uint8_t __attribute__ ((noinline))
lt2_high_first_wr12_wr6 (void)
{
  uint32_t tt;
  lt2_high_first_wr12_wr6_long_t x;

  tt = lt2_high_first_wr12_wr6_t;
  tt = ((((tt << 16) | (tt >> 16)) & UINT32_C (0xffffffff)));
  if (tt != ((((UINT32_C (0x12345678) << 16) |
               (UINT32_C (0x12345678) >> 16)) & UINT32_C (0xffffffff))))
    return 0xee;

  x.l = lt2_high_first_wr12_wr6_t;
  {
    uint8_t c;

    c = x.c[0];
    x.c[0] = x.c[2];
    x.c[2] = c;
    c = x.c[1];
    x.c[1] = x.c[3];
    x.c[3] = c;
  }
  if (x.l != ((((UINT32_C (0x12345678) << 16) |
                (UINT32_C (0x12345678) >> 16)) & UINT32_C (0xffffffff))))
    return 0xed;

  return 0x55;
}

#if defined (LT2_HIGH_FIRST_WR12_WR6_RUNTIME)
volatile __xdata __at (0x010100) uint8_t lt2_high_first_wr12_wr6_status;

void
main (void)
{
  lt2_high_first_wr12_wr6_status = lt2_high_first_wr12_wr6 ();
  for (;;)
    {
    }
}
#endif
