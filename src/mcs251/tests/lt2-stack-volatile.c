/* LT-2: volatile SPX accesses must keep the byte sequence from codegen.
   Build the same C functions with and without volatile qualification so the
   guard is tested against real iCode, not unannotated inline assembly. */
#include <stdint.h>

#ifdef LT2_STACK_VOLATILE
#define QUAL volatile
#else
#define QUAL
#endif

uint16_t
word_store (QUAL uint16_t input) __reentrant
{
  QUAL uint16_t first = input;
  QUAL uint16_t second = input + 1;
  return first + second;
}

uint32_t
wide_load (QUAL uint32_t value0, QUAL uint32_t value1,
           QUAL uint32_t value2) __reentrant
{
  return value0 | value1 | value2;
}

uint32_t
wide_store (QUAL uint32_t value0, QUAL uint32_t value1,
            QUAL uint32_t value2) __reentrant
{
  QUAL uint32_t local0 = value0;
  QUAL uint32_t local1 = value1;
  QUAL uint32_t local2 = value2;
  QUAL uint32_t local3 = value0 + value1;
  QUAL uint32_t local4 = value1 + value2;
  QUAL uint32_t local5 = value2 + value0;
  return local0 ^ local1 ^ local2 ^ local3 ^ local4 ^ local5;
}

uint32_t
mixed_store (uint32_t value0, uint32_t value1, uint32_t value2) __reentrant
{
  /* Non-volatile parameters keep the high-bank source tuples live.  All
     explicit SPX stores below still target QUAL locals. */
  QUAL uint32_t local0 = value0;
  QUAL uint32_t local1 = value1;
  QUAL uint32_t local2 = value2;
  QUAL uint32_t local3 = value0 + value1;
  QUAL uint32_t local4 = value1 + value2;
  QUAL uint32_t local5 = value2 + value0;
  return local0 ^ local1 ^ local2 ^ local3 ^ local4 ^ local5;
}

uint32_t
wide_reload (QUAL uint32_t value0, QUAL uint32_t value1,
             QUAL uint32_t value2) __reentrant
{
  typedef unsigned _BitInt (33) wide_t;
  QUAL wide_t first = (wide_t)value0;
  QUAL wide_t second = (wide_t)value1;
  wide_t sum = first + second;
  return (uint32_t)(sum >> 30) + value2;
}

uint32_t
pressure_load (QUAL uint32_t value0, QUAL uint32_t value1,
               QUAL uint32_t value2) __reentrant
{
  uint32_t first = value0, second = value1, third = value2;
  return first + second + third + (first | second | third);
}

uint32_t
increment_load (uint32_t first, QUAL uint32_t second) __reentrant
{
  first += second + 1;
  return first;
}

uint64_t
pressure_store (uint64_t first, uint64_t second, uint64_t third) __reentrant
{
  QUAL uint64_t a = first, b = second, c = third;
  QUAL uint64_t d = first + second, e = second + third, f = first + third;
  return a ^ b ^ c ^ d ^ e ^ f;
}

/* Allocate the control block normally at --data-loc 0x40 so the linker
   places the hardware stack above it, including when no other data exists. */
volatile __data uint8_t status;
volatile __data uint32_t results[8];

void
main (void)
{
  status = 0;
  results[0] = word_store (UINT16_C (0xa1b2));
  results[1] = wide_load (UINT32_C (0x10203040), UINT32_C (0x50607080),
                          UINT32_C (0x90a0b0c0));
  results[2] = wide_store (UINT32_C (0x10203040), UINT32_C (0x50607080),
                           UINT32_C (0x90a0b0c0));
  results[3] = wide_reload (UINT32_C (0xf0203040), UINT32_C (0xd0607080),
                            UINT32_C (0x12345678));
  results[4] = mixed_store (UINT32_C (0x10203040), UINT32_C (0x50607080),
                            UINT32_C (0x90a0b0c0));
  results[5] = pressure_load (UINT32_C (0x10203040), UINT32_C (0x50607080),
                              UINT32_C (0x90a0b0c0));
  results[6] = increment_load (UINT32_C (0x12345678), UINT32_C (0x90abcdef));
  results[7] = pressure_store (UINT64_C (0x1020304050607080),
                               UINT64_C (0x90a0b0c0d0e0f001),
                               UINT64_C (0x123456789abcdef0)) ==
                 UINT64_C (0xb2f5b678bbfdbf71);
  status = 0x55;
  /* uCsim's main-return status is DPH:DPL. */
  __asm
    mov dptr,#0
  __endasm;
}
