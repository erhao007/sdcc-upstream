/* LT-2 direct tail-call semantic fixture.

   The ordinary wrapper is intentionally frame-free and returns the call
   result without a conversion.  The __reentrant wrapper has an automatic
   object and is the regression guard for the historical unsafe peephole:
   it must retain ECALL plus its SPX frame teardown. */

#include <stdint.h>

volatile __data __at (0x30) uint8_t tail_status;
volatile __data __at (0x31) uint8_t tail_reserved;
volatile __data __at (0x32) uint16_t tail_fail_line;
volatile __xdata uint8_t tail_calls;

#define TAIL_ASSERT(condition) do {                                      \
    if (!(condition)) {                                                  \
      tail_status = 0xee;                                                \
      tail_fail_line = __LINE__;                                        \
      while (1);                                                        \
    }                                                                   \
  } while (0)

uint32_t
tail_target (uint32_t value, uint8_t increment)
{
  ++tail_calls;
  return value + increment;
}

uint32_t
tail_forward (uint32_t value)
{
  return tail_target (value, 7);
}

uint32_t
framed_forward (uint32_t value) __reentrant
{
  volatile uint8_t increment = 9;
  return tail_target (value, increment);
}

/* Some front-end paths fold a constant function pointer into a literal CALL
   operand rather than a PCALL symbol.  It is never executed here; compiling
   it ensures the tail-call name guard handles that operand kind safely. */
void
literal_zero_call (void)
{
  ((void (*) (uint8_t)) 0) (0);
}

void
main (void)
{
  uint8_t i;

  tail_status = 0;
  tail_fail_line = 0;
  tail_calls = 0;

  for (i = 0; i != 32; ++i)
    TAIL_ASSERT (tail_forward (0x10203000UL + i) ==
                 0x10203007UL + i);

  TAIL_ASSERT (framed_forward (0x01020304UL) == 0x0102030dUL);
  TAIL_ASSERT (tail_calls == 33);

  tail_status = 0x55;
  while (1);
}
