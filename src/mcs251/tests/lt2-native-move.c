/* LT-2 native WR/DR move selection and runtime fixture.

   The non-volatile source arrays keep the loads eligible for a native
   register-width MOV while the simultaneous values force one tuple into the
   already-approved R12..R15 register bank. */

#include <stdint.h>

#if defined (LT2_NATIVE_MOVE_RUNTIME) && defined (LT2_VOLATILE_LOAD_RUNTIME)
#error select exactly one LT-2 runtime fixture
#endif
#if defined (LT2_POINTER_MOVE_RUNTIME) && \
    (defined (LT2_NATIVE_MOVE_RUNTIME) || \
     defined (LT2_VOLATILE_LOAD_RUNTIME))
#error select exactly one LT-2 runtime fixture
#endif
#if defined (LT2_REVERSE_STORE_RUNTIME) && \
    (defined (LT2_NATIVE_MOVE_RUNTIME) || \
     defined (LT2_VOLATILE_LOAD_RUNTIME) || \
     defined (LT2_POINTER_MOVE_RUNTIME))
#error select exactly one LT-2 runtime fixture
#endif
#if defined (LT2_REVERSE_LOAD_RUNTIME) && \
    (defined (LT2_NATIVE_MOVE_RUNTIME) || \
     defined (LT2_VOLATILE_LOAD_RUNTIME) || \
     defined (LT2_POINTER_MOVE_RUNTIME) || \
     defined (LT2_REVERSE_STORE_RUNTIME))
#error select exactly one LT-2 runtime fixture
#endif

#if !defined (LT2_VOLATILE_LOAD_RUNTIME) && \
    !defined (LT2_POINTER_MOVE_RUNTIME) && \
    !defined (LT2_REVERSE_STORE_RUNTIME) && \
    !defined (LT2_REVERSE_LOAD_RUNTIME)
__data uint32_t lt2_dword_values[3] = {
  UINT32_C (0x10203040), UINT32_C (0x50607080), UINT32_C (0x90a0b0c0)
};
__data uint16_t lt2_word_values[10] = {
  UINT16_C (0x1020), UINT16_C (0x3040), UINT16_C (0x5060),
  UINT16_C (0x7080), UINT16_C (0x90a0), UINT16_C (0xb0c0),
  UINT16_C (0x1234), UINT16_C (0x5678), UINT16_C (0x0f0f),
  UINT16_C (0xf0f0)
};
__data uint16_t lt2_wr6_explicit_values[4] = {
  UINT16_C (0x1020), UINT16_C (0x3040),
  UINT16_C (0x5060), UINT16_C (0x7080)
};
__xdata uint8_t lt2_reloc_targets[7];
volatile __xdata uint8_t lt2_remaining_immediate_iterations;
__xdata uint16_t lt2_wr6_store_values[4] = {
  UINT16_C (0xa1b2), UINT16_C (0xc3d4),
  UINT16_C (0xe5f6), UINT16_C (0x789a)
};
#endif
#if !defined (LT2_NATIVE_MOVE_RUNTIME) && \
    !defined (LT2_POINTER_MOVE_RUNTIME) && \
    !defined (LT2_REVERSE_STORE_RUNTIME) && \
    !defined (LT2_REVERSE_LOAD_RUNTIME)
volatile __data uint32_t lt2_volatile_dword_values[3] = {
  UINT32_C (0x10203040), UINT32_C (0x50607080), UINT32_C (0x90a0b0c0)
};
volatile __data uint16_t lt2_volatile_word_values[10] = {
  UINT16_C (0x1020), UINT16_C (0x3040), UINT16_C (0x5060),
  UINT16_C (0x7080), UINT16_C (0x90a0), UINT16_C (0xb0c0),
  UINT16_C (0x1234), UINT16_C (0x5678), UINT16_C (0x0f0f),
  UINT16_C (0xf0f0)
};
volatile __data uint16_t lt2_volatile_wr6_explicit_values[4] = {
  UINT16_C (0x1020), UINT16_C (0x3040),
  UINT16_C (0x5060), UINT16_C (0x7080)
};
volatile __xdata uint16_t lt2_volatile_wr6_store_values[4] = {
  UINT16_C (0x1357), UINT16_C (0x2468),
  UINT16_C (0xabcd), UINT16_C (0xef01)
};
#endif
#if !defined (LT2_VOLATILE_LOAD_RUNTIME) && \
    !defined (LT2_POINTER_MOVE_RUNTIME) && \
    !defined (LT2_REVERSE_STORE_RUNTIME) && \
    !defined (LT2_REVERSE_LOAD_RUNTIME)
__xdata uint32_t lt2_store_dword_inputs[3] = {
  UINT32_C (0x10203040), UINT32_C (0x50607080), UINT32_C (0x90a0b0c0)
};
__xdata uint16_t lt2_store_word_inputs[12] = {
  UINT16_C (0x1020), UINT16_C (0x3040), UINT16_C (0x5060),
  UINT16_C (0x7080), UINT16_C (0x90a0), UINT16_C (0xb0c0),
  UINT16_C (0x1234), UINT16_C (0x5678), UINT16_C (0x0f0f),
  UINT16_C (0xf0f0), UINT16_C (0x1111), UINT16_C (0x2222)
};
__data uint32_t lt2_dword_results[3];
__data uint16_t lt2_word_results[6];
#if !defined (LT2_NATIVE_MOVE_RUNTIME)
volatile uint32_t lt2_volatile_dword_results[3];
volatile uint16_t lt2_volatile_word_results[6];
#endif
#endif

#if !defined (LT2_VOLATILE_LOAD_RUNTIME) && \
    !defined (LT2_POINTER_MOVE_RUNTIME) && \
    !defined (LT2_REVERSE_STORE_RUNTIME) && \
    !defined (LT2_REVERSE_LOAD_RUNTIME)
uint32_t
lt2_native_dword_load (void)
{
  uint32_t value0 = lt2_dword_values[0] + lt2_dword_values[1];
  uint32_t value1 = lt2_dword_values[2] ^ UINT32_C (0x01020304);

  return value0 + value1;
}

uint16_t
lt2_native_word_load (uint8_t input)
{
  uint16_t value0 = lt2_word_values[0] + lt2_word_values[1];
  uint16_t value1 = lt2_word_values[2] ^ lt2_word_values[3];
  uint16_t value2 = lt2_word_values[4] + lt2_word_values[5];
  uint16_t value3 = lt2_word_values[6] ^ lt2_word_values[7];
  uint16_t value4 = lt2_word_values[8] + lt2_word_values[9];

  return value0 + value1 + value2 + value3 + value4 + input;
}

uint16_t
lt2_forward_wr12_offset_load (uint8_t input)
{
  uint16_t value0 = UINT16_C (0x1000);
  uint16_t value1 = UINT16_C (0x2111);
  uint16_t value2 = UINT16_C (0x3222);
  uint16_t value =
    *((__data uint16_t *)((uint8_t *)lt2_dword_values + 2));

  while (input--)
    {
      value += 1;
      value0 += 1;
      value1 += 2;
      value2 += 3;
    }

  return value + value0 + value1 + value2;
}

uint32_t
lt2_stack_wr14_load (uint32_t value0, uint32_t value1, uint32_t value2)
  __reentrant
{
  return value0 | value1 | value2;
}

uint32_t __attribute__ ((noinline))
lt2_stack_wr12_inc (uint32_t value0, uint32_t value1, uint32_t value2)
  __reentrant
{
  value0 += value1 + UINT32_C (1);
  return value0;
}

uint32_t __attribute__ ((noinline))
lt2_stack_wr12_a_reload (uint32_t value0, uint32_t value1, uint32_t value2)
  __reentrant
{
  typedef unsigned _BitInt (33) lt2_bitint33_t;
  volatile lt2_bitint33_t value3 = (lt2_bitint33_t)value0;
  volatile lt2_bitint33_t value4 = (lt2_bitint33_t)value1;
  lt2_bitint33_t value5 = value3 + value4;

  return (uint32_t)(value5 >> 30) + value2;
}

static uint32_t __attribute__ ((noinline))
lt2_stack_wr14_store_sink (const uint32_t *value0,
                           const uint32_t *value1,
                           const uint32_t *value2,
                           const uint32_t *value3,
                           const uint32_t *value4,
                           const uint32_t *value5)
  __reentrant
{
  return *value0 ^ *value1 ^ *value2 ^ *value3 ^ *value4 ^ *value5;
}

uint32_t __attribute__ ((noinline))
lt2_stack_wr14_store (uint32_t value0, uint32_t value1, uint32_t value2)
  __reentrant
{
  uint32_t local0 = value0;
  uint32_t local1 = value1;
  uint32_t local2 = value2;
  uint32_t local3 = value0 + value1;
  uint32_t local4 = value1 + value2;
  uint32_t local5 = value2 + value0;

  return lt2_stack_wr14_store_sink (&local0, &local1, &local2,
                                    &local3, &local4, &local5);
}

uint32_t __attribute__ ((noinline))
lt2_stack_wr12_clear_store (uint32_t value0, uint32_t value1, uint32_t value2)
  __reentrant
{
  uint32_t local0 = value0;
  uint32_t local1 = value1;
  uint32_t local2 = value2;
  uint32_t local3 = value0 + value1;
  uint32_t local4 = value1 + value2;
  volatile uint8_t clear = 0;
  uint32_t local5 = value2 + value0;

  return lt2_stack_wr14_store_sink (&local0, &local1, &local2,
                                    &local3, &local4, &local5) + clear;
}

uint32_t __attribute__ ((noinline))
lt2_stack_wr8_clear_store (uint32_t value0, uint32_t value1,
                           uint32_t value2)
  __reentrant
{
  uint32_t local0 = value0;
  uint32_t local1 = value1;
  uint32_t local2 = value2;
  volatile uint8_t clear = 0;
  uint32_t local3 = value0 + value1;
  uint32_t local4 = value1 + value2;
  uint32_t local5 = value2 + value0;

  return lt2_stack_wr14_store_sink (&local0, &local1, &local2,
                                    &local3, &local4, &local5) + clear;
}

static uint16_t __attribute__ ((noinline))
lt2_stack_wr6_zero_store_sink (const uint16_t *value)
  __reentrant
{
  return *value;
}

uint16_t __attribute__ ((noinline))
lt2_stack_wr6_zero_store (uint16_t value)
  __reentrant
{
  volatile uint8_t clear = 0;
  uint16_t local = value;

  return (lt2_stack_wr6_zero_store_sink (&local) ^ UINT16_C (0x5a5a)) + clear;
}

static uint16_t __attribute__ ((noinline))
lt2_stack_wr4_zero_store_sink (const uint16_t *value)
  __reentrant
{
  return *value;
}

uint16_t __attribute__ ((noinline))
lt2_stack_wr4_zero_store (uint16_t value)
  __reentrant
{
  volatile uint8_t clear = 0;
  uint16_t first = value + UINT16_C (0x1111);
  uint16_t second = value + UINT16_C (0x2222);
  uint16_t local = first;

  return (lt2_stack_wr4_zero_store_sink (&local) ^ second) + clear;
}

static uint16_t __attribute__ ((noinline))
lt2_stack_wr2_zero_store_sink (const uint16_t *value)
  __reentrant
{
  return *value;
}

uint16_t __attribute__ ((noinline))
lt2_stack_wr2_zero_store (uint16_t value)
  __reentrant
{
  volatile uint8_t clear = 0;
  uint16_t first = value + UINT16_C (0x1111);
  uint16_t local = value + UINT16_C (0x2222);
  uint16_t third = value + UINT16_C (0x3333);

  return (lt2_stack_wr2_zero_store_sink (&local) ^ first ^ local ^ third)
         + clear;
}

static uint16_t __attribute__ ((noinline))
lt2_volatile_stack_wr6_zero_store_sink (const volatile uint16_t *value)
  __reentrant
{
  return *value;
}

uint16_t __attribute__ ((noinline))
lt2_volatile_stack_wr6_zero_store_guard (uint16_t value)
  __reentrant
{
  volatile uint8_t clear = 0;
  volatile uint16_t local = value;
  uint16_t result = lt2_volatile_stack_wr6_zero_store_sink (&local);

  return (result ^ local) + clear;
}

static uint16_t __attribute__ ((noinline))
lt2_volatile_stack_wr4_zero_store_sink (const volatile uint16_t *value)
  __reentrant
{
  return *value;
}

uint16_t __attribute__ ((noinline))
lt2_volatile_stack_wr4_zero_store_guard (uint16_t value)
  __reentrant
{
  volatile uint8_t clear = 0;
  uint16_t first = value + UINT16_C (0x1111);
  uint16_t second = value + UINT16_C (0x2222);
  volatile uint16_t local = first;

  return (lt2_volatile_stack_wr4_zero_store_sink (&local) ^ second) + clear;
}

static uint16_t __attribute__ ((noinline))
lt2_volatile_stack_wr2_zero_store_sink (const volatile uint16_t *value)
  __reentrant
{
  return *value;
}

uint16_t __attribute__ ((noinline))
lt2_volatile_stack_wr2_zero_store_guard (uint16_t value)
  __reentrant
{
  volatile uint8_t clear = 0;
  uint16_t first = value + UINT16_C (0x1111);
  volatile uint16_t local = value + UINT16_C (0x2222);
  uint16_t third = value + UINT16_C (0x3333);

  return (lt2_volatile_stack_wr2_zero_store_sink (&local) ^ first ^ local ^
          third) + clear;
}

uint16_t
lt2_high_immediate_init (uint8_t input)
{
  uint16_t value0 = UINT16_C (0x1234);
  uint16_t value1 = UINT16_C (0x5678);
  uint16_t value2 = UINT16_C (0x3456);
  uint16_t value3 = UINT16_C (0x789a);
  uint16_t value4 = UINT16_C (0xbcde);

  while (input--)
    {
      value0 += 1;
      value1 += 2;
      value2 += 3;
      value3 += 4;
      value4 += 5;
    }

  return value0 + value1 + value2 + value3 + value4;
}

uint16_t
lt2_high_reloc_init_guard (uint8_t input)
{
  uint16_t value0 = (uint16_t)(uintptr_t)&lt2_reloc_targets[0];
  uint16_t value1 = (uint16_t)(uintptr_t)&lt2_reloc_targets[1];
  uint16_t value2 = (uint16_t)(uintptr_t)&lt2_reloc_targets[2];
  uint16_t value3 = (uint16_t)(uintptr_t)&lt2_reloc_targets[3];
  uint16_t value4 = (uint16_t)(uintptr_t)&lt2_reloc_targets[4];

  while (input--)
    {
      value0 += 1;
      value1 += 2;
      value2 += 3;
      value3 += 4;
      value4 += 5;
    }

  return value0 + value1 + value2 + value3 + value4;
}

uint16_t
lt2_remaining_immediate_init (void)
{
  uint16_t value0 = UINT16_C (0x1357);
  uint16_t value1 = UINT16_C (0x2468);
  uint16_t value2 = UINT16_C (0x3456);
  uint16_t value3 = UINT16_C (0x789a);
  uint16_t value4 = UINT16_C (0xbcde);
  uint16_t value5 = UINT16_C (0x5678);
  uint16_t value6 = UINT16_C (0xace1);

  while (lt2_remaining_immediate_iterations)
    {
      --lt2_remaining_immediate_iterations;
      value0 += 1;
      value1 += 2;
      value2 += 3;
      value3 += 4;
      value4 += 5;
      value5 += 6;
      value6 += 7;
    }

  return value0 + value1 + value2 + value3 + value4 + value5 + value6;
}

uint16_t
lt2_remaining_reloc_init_guard (void)
{
  uint16_t value0 = (uint16_t)(uintptr_t)&lt2_reloc_targets[0];
  uint16_t value1 = (uint16_t)(uintptr_t)&lt2_reloc_targets[1];
  uint16_t value2 = (uint16_t)(uintptr_t)&lt2_reloc_targets[2];
  uint16_t value3 = (uint16_t)(uintptr_t)&lt2_reloc_targets[3];
  uint16_t value4 = (uint16_t)(uintptr_t)&lt2_reloc_targets[4];
  uint16_t value5 = (uint16_t)(uintptr_t)&lt2_reloc_targets[5];
  uint16_t value6 = (uint16_t)(uintptr_t)&lt2_reloc_targets[6];

  while (lt2_remaining_immediate_iterations)
    {
      --lt2_remaining_immediate_iterations;
      value0 += 1;
      value1 += 2;
      value2 += 3;
      value3 += 4;
      value4 += 5;
      value5 += 6;
      value6 += 7;
    }

  return value0 + value1 + value2 + value3 + value4 + value5 + value6;
}

uint8_t
lt2_wr6_explicit_load (void)
{
  if (lt2_wr6_explicit_values[0] != UINT16_C (0x1020))
    return 1;
  if (lt2_wr6_explicit_values[1] != UINT16_C (0x3040))
    return 2;
  if (lt2_wr6_explicit_values[2] != UINT16_C (0x5060))
    return 3;
  if (lt2_wr6_explicit_values[3] != UINT16_C (0x7080))
    return 4;
  return 0;
}

uint8_t
lt2_wr6_explicit_store (void)
{
  uint16_t value;

  value = lt2_wr6_store_values[0];
  if (value != UINT16_C (0xa1b2))
    return 1;
  lt2_wr6_explicit_values[0] = value;
  value = lt2_wr6_store_values[1];
  if (value != UINT16_C (0xc3d4))
    return 2;
  lt2_wr6_explicit_values[1] = value;
  value = lt2_wr6_store_values[2];
  if (value != UINT16_C (0xe5f6))
    return 3;
  lt2_wr6_explicit_values[2] = value;
  value = lt2_wr6_store_values[3];
  if (value != UINT16_C (0x789a))
    return 4;
  lt2_wr6_explicit_values[3] = value;
  return 0;
}

#endif

#if !defined (LT2_NATIVE_MOVE_RUNTIME) && \
    !defined (LT2_POINTER_MOVE_RUNTIME) && \
    !defined (LT2_REVERSE_STORE_RUNTIME) && \
    !defined (LT2_REVERSE_LOAD_RUNTIME)
uint32_t
lt2_volatile_dword_load_guard (void)
{
  uint32_t value0 = (lt2_volatile_dword_values[0] +
                     lt2_volatile_dword_values[1]);
  uint32_t value1 = (lt2_volatile_dword_values[2] ^
                     UINT32_C (0x01020304));

  return value0 + value1;
}

uint16_t
lt2_volatile_word_load_guard (uint8_t input)
{
  uint16_t value0 = (lt2_volatile_word_values[0] +
                     lt2_volatile_word_values[1]);
  uint16_t value1 = (lt2_volatile_word_values[2] ^
                     lt2_volatile_word_values[3]);
  uint16_t value2 = (lt2_volatile_word_values[4] +
                     lt2_volatile_word_values[5]);
  uint16_t value3 = (lt2_volatile_word_values[6] ^
                     lt2_volatile_word_values[7]);
  uint16_t value4 = (lt2_volatile_word_values[8] +
                     lt2_volatile_word_values[9]);

  return value0 + value1 + value2 + value3 + value4 + input;
}

uint16_t
lt2_volatile_forward_wr12_offset_load_guard (uint8_t input)
{
  uint16_t value0 = UINT16_C (0x1000);
  uint16_t value1 = UINT16_C (0x2111);
  uint16_t value2 = UINT16_C (0x3222);
  uint16_t value = *((volatile __data uint16_t *)
                     ((uint8_t *)lt2_volatile_dword_values + 2));

  while (input--)
    {
      value += 1;
      value0 += 1;
      value1 += 2;
      value2 += 3;
    }

  return value + value0 + value1 + value2;
}

uint8_t
lt2_volatile_wr6_explicit_load_guard (void)
{
  if (lt2_volatile_wr6_explicit_values[0] != UINT16_C (0x1020))
    return 1;
  if (lt2_volatile_wr6_explicit_values[1] != UINT16_C (0x3040))
    return 2;
  if (lt2_volatile_wr6_explicit_values[2] != UINT16_C (0x5060))
    return 3;
  if (lt2_volatile_wr6_explicit_values[3] != UINT16_C (0x7080))
    return 4;
  return 0;
}

uint8_t
lt2_volatile_wr6_explicit_store_guard (void)
{
  uint16_t value;

  value = lt2_volatile_wr6_store_values[0];
  if (value != UINT16_C (0x1357))
    return 1;
  lt2_volatile_wr6_explicit_values[0] = value;
  value = lt2_volatile_wr6_store_values[1];
  if (value != UINT16_C (0x2468))
    return 2;
  lt2_volatile_wr6_explicit_values[1] = value;
  value = lt2_volatile_wr6_store_values[2];
  if (value != UINT16_C (0xabcd))
    return 3;
  lt2_volatile_wr6_explicit_values[2] = value;
  value = lt2_volatile_wr6_store_values[3];
  if (value != UINT16_C (0xef01))
    return 4;
  lt2_volatile_wr6_explicit_values[3] = value;
  return 0;
}

#endif

#if !defined (LT2_VOLATILE_LOAD_RUNTIME) && \
    !defined (LT2_POINTER_MOVE_RUNTIME) && \
    !defined (LT2_REVERSE_STORE_RUNTIME) && \
    !defined (LT2_REVERSE_LOAD_RUNTIME)
uint32_t
lt2_native_dword_store (uint8_t input)
{
  uint32_t value0 = lt2_store_dword_inputs[0] + input;
  uint32_t value1 = lt2_store_dword_inputs[1] ^ input;
  uint32_t value2 = lt2_store_dword_inputs[2] - input;

  lt2_dword_results[0] = value0;
  lt2_dword_results[1] = value1;
  lt2_dword_results[2] = value2;
  return value0 + value1 + value2;
}

uint16_t
lt2_native_word_store (uint8_t input)
{
  uint16_t value0 = lt2_store_word_inputs[0] + lt2_store_word_inputs[1];
  uint16_t value1 = lt2_store_word_inputs[2] ^ lt2_store_word_inputs[3];
  uint16_t value2 = lt2_store_word_inputs[4] + lt2_store_word_inputs[5];
  uint16_t value3 = lt2_store_word_inputs[6] ^ lt2_store_word_inputs[7];
  uint16_t value4 = lt2_store_word_inputs[8] ^ lt2_store_word_inputs[9];
  uint16_t value5 = lt2_store_word_inputs[10] + lt2_store_word_inputs[11];

  lt2_word_results[0] = value0;
  lt2_word_results[1] = value1;
  lt2_word_results[2] = value2;
  lt2_word_results[3] = value3;
  lt2_word_results[4] = value4;
  lt2_word_results[5] = value5;
  return value0 + value1 + value2 + value3 + value4 + value5 + input;
}

#if !defined (LT2_NATIVE_MOVE_RUNTIME)
void
lt2_volatile_store_guard (uint8_t input)
{
  uint32_t dword0 = lt2_store_dword_inputs[0] + input;
  uint32_t dword1 = lt2_store_dword_inputs[1] ^ input;
  uint32_t dword2 = lt2_store_dword_inputs[2] - input;
  uint16_t word0 = lt2_store_word_inputs[0] + lt2_store_word_inputs[1];
  uint16_t word1 = lt2_store_word_inputs[2] ^ lt2_store_word_inputs[3];
  uint16_t word2 = lt2_store_word_inputs[4] + lt2_store_word_inputs[5];
  uint16_t word3 = lt2_store_word_inputs[6] ^ lt2_store_word_inputs[7];
  uint16_t word4 = lt2_store_word_inputs[8] ^ lt2_store_word_inputs[9];
  uint16_t word5 = lt2_store_word_inputs[10] + lt2_store_word_inputs[11];

  lt2_volatile_dword_results[0] = dword0;
  lt2_volatile_dword_results[1] = dword1;
  lt2_volatile_dword_results[2] = dword2;
  lt2_volatile_word_results[0] = word0;
  lt2_volatile_word_results[1] = word1;
  lt2_volatile_word_results[2] = word2;
  lt2_volatile_word_results[3] = word3;
  lt2_volatile_word_results[4] = word4;
  lt2_volatile_word_results[5] = word5;
}
#endif
#endif

#if defined (LT2_REVERSE_STORE_RUNTIME) || \
    (!defined (LT2_NATIVE_MOVE_RUNTIME) && \
     !defined (LT2_VOLATILE_LOAD_RUNTIME) && \
     !defined (LT2_POINTER_MOVE_RUNTIME) && \
     !defined (LT2_REVERSE_LOAD_RUNTIME))
__data uint32_t lt2_reverse_high_result;
volatile __data uint32_t lt2_volatile_reverse_high_result;

static uint32_t
lt2_reverse_high_source (uint8_t input)
{
  return UINT32_C (0x10203040) + input;
}

uint32_t
lt2_reverse_high_store (uint8_t input)
{
  uint32_t score = lt2_reverse_high_source (input);

  score += (lt2_reverse_high_result =
            lt2_reverse_high_source ((uint8_t)(input + 1)));
  return score;
}

static uint32_t
lt2_volatile_reverse_high_source (uint8_t input)
{
  return UINT32_C (0x50607080) + input;
}

uint32_t
lt2_volatile_reverse_high_store_guard (uint8_t input)
{
  uint32_t score = lt2_volatile_reverse_high_source (input);

  score += (lt2_volatile_reverse_high_result =
            lt2_volatile_reverse_high_source ((uint8_t)(input + 1)));
  return score;
}

__data uint16_t lt2_reverse_wr14_result;
volatile __data uint16_t lt2_volatile_reverse_wr14_result;
__data uint16_t lt2_reverse_wr12_result;
volatile __data uint16_t lt2_volatile_reverse_wr12_result;
__data uint16_t lt2_reverse_wr8_result;
volatile __data uint16_t lt2_volatile_reverse_wr8_result;

uint16_t
lt2_reverse_wr14_store (uint8_t input)
{
  uint16_t value0 = UINT16_C (0x2143);
  uint16_t value1 = UINT16_C (0x6587);
  uint16_t value2 = UINT16_C (0x4365);
  uint16_t value3 = UINT16_C (0x87a9);
  uint16_t value4 = UINT16_C (0xcdef);

  while (input--)
    {
      value0 += 1;
      value1 += 2;
      value2 += 3;
      value3 += 4;
      value4 += 5;
    }

  lt2_reverse_wr14_result = value2;
  return value0 + value1 + value2 + value3 + value4;
}

uint16_t
lt2_volatile_reverse_wr14_store_guard (uint8_t input)
{
  uint16_t value0 = UINT16_C (0x1357);
  uint16_t value1 = UINT16_C (0x2468);
  uint16_t value2 = UINT16_C (0x9abc);
  uint16_t value3 = UINT16_C (0xdef0);
  uint16_t value4 = UINT16_C (0x1122);

  while (input--)
    {
      value0 += 5;
      value1 += 4;
      value2 += 3;
      value3 += 2;
      value4 += 1;
    }

  lt2_volatile_reverse_wr14_result = value2;
  return value0 + value1 + value2 + value3 + value4;
}

uint16_t
lt2_reverse_wr12_store (uint8_t input)
{
  uint16_t value0 = UINT16_C (0x1023);
  uint16_t value1 = UINT16_C (0x4567);
  uint16_t value2 = UINT16_C (0x89ab);
  uint16_t value3 = UINT16_C (0xcdef);
  uint16_t value4 = UINT16_C (0x1357);

  while (input--)
    {
      value0 += 1;
      value1 += 2;
      value2 += 3;
      value3 += 4;
      value4 += 5;
    }

  lt2_reverse_wr12_result = value3;
  return value0 + value1 + value2 + value3 + value4;
}

uint16_t
lt2_volatile_reverse_wr12_store_guard (uint8_t input)
{
  uint16_t value0 = UINT16_C (0x2468);
  uint16_t value1 = UINT16_C (0x3579);
  uint16_t value2 = UINT16_C (0x9bdf);
  uint16_t value3 = UINT16_C (0xace1);
  uint16_t value4 = UINT16_C (0x1248);

  while (input--)
    {
      value0 += 5;
      value1 += 4;
      value2 += 3;
      value3 += 2;
      value4 += 1;
    }

  lt2_volatile_reverse_wr12_result = value3;
  return value0 + value1 + value2 + value3 + value4;
}

uint16_t
lt2_reverse_wr8_store (uint8_t input)
{
  uint16_t value0 = UINT16_C (0x3141);
  uint16_t value1 = UINT16_C (0x5926);
  uint16_t value2 = UINT16_C (0x5358);
  uint16_t value3 = UINT16_C (0x9793);
  uint16_t value4 = UINT16_C (0x2384);

  while (input--)
    {
      value0 += 1;
      value1 += 2;
      value2 += 3;
      value3 += 4;
      value4 += 5;
    }

  lt2_reverse_wr8_result = value4;
  return value0 + value1 + value2 + value3 + value4;
}

uint16_t
lt2_volatile_reverse_wr8_store_guard (uint8_t input)
{
  uint16_t value0 = UINT16_C (0x4268);
  uint16_t value1 = UINT16_C (0x3571);
  uint16_t value2 = UINT16_C (0x9bd1);
  uint16_t value3 = UINT16_C (0xace3);
  uint16_t value4 = UINT16_C (0x1642);

  while (input--)
    {
      value0 += 5;
      value1 += 4;
      value2 += 3;
      value3 += 2;
      value4 += 1;
    }

  lt2_volatile_reverse_wr8_result = value4;
  return value0 + value1 + value2 + value3 + value4;
}
#endif

#if defined (LT2_REVERSE_LOAD_RUNTIME) || \
    (!defined (LT2_NATIVE_MOVE_RUNTIME) && \
     !defined (LT2_VOLATILE_LOAD_RUNTIME) && \
     !defined (LT2_POINTER_MOVE_RUNTIME) && \
     !defined (LT2_REVERSE_STORE_RUNTIME))
__data float lt2_reverse_wr8_load_source = 13.625f;
volatile __data float lt2_volatile_reverse_wr8_load_source = 7.375f;
__data uint8_t lt2_reverse_dr12_byte_source = UINT8_C (0x2d);
__data uint16_t lt2_reverse_dr12_word_source = UINT16_C (0x1357);
__data uint32_t lt2_reverse_dr12_load_source = UINT32_C (0x10203040);
__data uint16_t lt2_reverse_wr12_load_source = UINT16_C (0xc1d2);
volatile __data uint8_t lt2_volatile_reverse_dr12_byte_source = UINT8_C (0x3c);
volatile __data uint16_t lt2_volatile_reverse_dr12_word_source =
  UINT16_C (0x2468);
volatile __data uint32_t lt2_volatile_reverse_dr12_load_source =
  UINT32_C (0x50607080);
volatile __data uint16_t lt2_volatile_reverse_wr12_load_source =
  UINT16_C (0xa3b4);
__xdata uint16_t lt2_reverse_wr4_register_copy_source[4] = {
  UINT16_C (0x0123), UINT16_C (0x1234),
  UINT16_C (0x2345), UINT16_C (0x3456)
};
__xdata uint16_t lt2_reverse_wr6_register_copy_source[4] = {
  UINT16_C (0x0123), UINT16_C (0x1234),
  UINT16_C (0x2345), UINT16_C (0x3456)
};
__xdata uint16_t lt2_wr4_wr12_register_copy_source[4] = {
  UINT16_C (0x0123), UINT16_C (0x1234),
  UINT16_C (0x2345), UINT16_C (0x3456)
};
volatile __data uint8_t lt2_wr6_wr12_register_copy_count = UINT8_C (2);
volatile __data uint8_t lt2_wr12_wr4_register_copy_count = UINT8_C (2);
volatile __data uint8_t lt2_wr12_wr2_register_copy_count = UINT8_C (2);
#if defined (LT2_REVERSE_LOAD_RUNTIME)
__xdata int lt2_wr2_wr12_register_copy_source[4] = {0, 1, 2, 3};
__xdata uint8_t lt2_wr2_wr12_register_copy_index;
#else
__data int lt2_wr2_wr12_register_copy_source[4] = {0, 1, 2, 3};
__data uint8_t lt2_wr2_wr12_register_copy_index;
#endif
__xdata int lt2_reverse_wr14_register_copy_values[13] = {
  11, 12, 46, 3, 2, 2, 3, 2, 1, 3, 2, 1, 2
};
__xdata int lt2_reverse_wr14_register_copy_count = 13;
volatile __data uint8_t lt2_reverse_dr12_call_sink;
volatile __xdata uint32_t lt2_reverse_dr12_snapshot_sink;

#if defined (LT2_REVERSE_LOAD_RUNTIME)
__xdata uint16_t lt2_reverse_wr14_results[4] = {
  UINT16_C (2), UINT16_C (2), UINT16_C (2), UINT16_C (2)
};
__xdata uint16_t lt2_volatile_reverse_wr14_results[4] = {
  UINT16_C (2), UINT16_C (2), UINT16_C (2), UINT16_C (2)
};
const __xdata float lt2_reverse_wr14_left[4] = {5.0f, 1.0f, 3.0f, 5.0f};
const __xdata float lt2_reverse_wr14_right[4] = {2.0f, 4.0f, 3.0f, 0.0f};
#endif

void lt2_reverse_dr12_call_barrier (uint8_t value);

#if defined (LT2_REVERSE_LOAD_RUNTIME)
void __attribute__ ((noinline))
lt2_reverse_dr12_call_barrier (uint8_t value)
{
  lt2_reverse_dr12_call_sink = value;
}
#endif

uint32_t
lt2_reverse_dr12_load (void)
{
  uint8_t byte_value = lt2_reverse_dr12_byte_source;
  uint16_t word_value = lt2_reverse_dr12_word_source;
  uint32_t dword_value = lt2_reverse_dr12_load_source;

  lt2_reverse_dr12_snapshot_sink = dword_value;
  lt2_reverse_dr12_call_barrier (byte_value);
  return dword_value + word_value + byte_value;
}

uint32_t
lt2_volatile_reverse_dr12_load_guard (void)
{
  uint8_t byte_value = lt2_volatile_reverse_dr12_byte_source;
  uint16_t word_value = lt2_volatile_reverse_dr12_word_source;
  uint32_t dword_value = lt2_volatile_reverse_dr12_load_source;

  lt2_reverse_dr12_call_barrier (byte_value);
  return dword_value + word_value + byte_value;
}

void
lt2_reverse_wr14_load (uint16_t *destination, const float *left,
                       const float *right, uint16_t count)
{
  while (count--)
    *destination++ = *left++ == *right++;
}

void
lt2_volatile_reverse_wr14_load_guard (uint16_t *destination,
                                      const float *left,
                                      const float *right,
                                      volatile uint16_t count)
{
  while (count--)
    *destination++ = *left++ == *right++;
}

uint16_t
lt2_reverse_wr12_load (uint8_t input)
{
  uint16_t value0 = UINT16_C (0x1023);
  uint16_t value1 = UINT16_C (0x4567);
  uint16_t value2 = UINT16_C (0x89ab);
  uint16_t value3 = lt2_reverse_wr12_load_source;
  uint16_t value4 = UINT16_C (0x1357);

  while (input--)
    {
      value0 += 1;
      value1 += 2;
      value2 += 3;
      value3 += 4;
      value4 += 5;
    }

  return value0 + value1 + value2 + value3 + value4;
}

uint16_t
lt2_volatile_reverse_wr12_load_guard (uint8_t input)
{
  uint16_t value0 = UINT16_C (0x2468);
  uint16_t value1 = UINT16_C (0x3579);
  uint16_t value2 = UINT16_C (0x9bdf);
  uint16_t value3 = lt2_volatile_reverse_wr12_load_source;
  uint16_t value4 = UINT16_C (0x1248);

  while (input--)
    {
      value0 += 5;
      value1 += 4;
      value2 += 3;
      value3 += 2;
      value4 += 1;
    }

  return value0 + value1 + value2 + value3 + value4;
}

uint16_t
lt2_reverse_wr4_register_copy (uint8_t count)
{
  uint8_t index;
  uint8_t seen = 0;
  uint16_t previous = 0;

  for (index = 0; index < count; ++index)
    {
      uint16_t current = lt2_reverse_wr4_register_copy_source[index];

      if (seen && current <= previous)
        return UINT16_C (0xffff);
      previous = current;
      seen = 1;
    }

  return previous;
}

uint16_t
lt2_reverse_wr6_register_copy (void)
{
  uint8_t index;
  uint8_t pressure0 = 1;
  uint8_t pressure1 = 2;
  uint16_t previous = 0;

  for (index = 0; index < 4; ++index)
    {
      uint16_t current = lt2_reverse_wr6_register_copy_source[index];

      /* Keep the allocator pressure shape that exposes WR6<-WR14. */
      pressure0 += (uint8_t) current;
      pressure1 ^= (uint8_t) current;
      if (index && current <= previous)
        return UINT16_C (0xffff);
      previous = current;
    }

  return previous;
}

uint16_t
lt2_wr4_wr12_register_copy (void)
{
  uint8_t index;
  uint8_t pressure0 = 1;
  uint8_t pressure1 = 2;
  uint16_t previous = 0;
  uint16_t wide0 = UINT16_C (0x1122);
  uint16_t wide1 = UINT16_C (0x3344);

  for (index = 0; index < 4; ++index)
    {
      uint16_t current = lt2_wr4_wr12_register_copy_source[index];

      pressure0 += (uint8_t) current;
      pressure1 ^= (uint8_t) current;
      wide0 += current;
      wide1 += (uint16_t) pressure0;
      if (index && current <= previous)
        return UINT16_C (0xffff);
      previous = current;
    }

  return previous + wide0 + wide1;
}

uint8_t
lt2_wr2_wr12_register_copy (void)
{
  uint8_t niterations = 0;

  for (;;)
    {
      int i;
      int maximum;
      int slot_guard = 0;

      maximum = 0;

      for (i = 0; i < 4; ++i)
        {
          slot_guard += i;
          if (lt2_wr2_wr12_register_copy_source[i] > maximum)
          {
            maximum = lt2_wr2_wr12_register_copy_source[i];
            lt2_wr2_wr12_register_copy_index = (uint8_t) i;
          }
        }

      slot_guard ^= maximum;

      if (maximum == 0)
        break;
      if (slot_guard == -1)
        return 0xee;
      lt2_wr2_wr12_register_copy_source[
        lt2_wr2_wr12_register_copy_index] = 0;
      ++niterations;
      if (niterations > 4)
        return 0xee;
    }

  return niterations;
}

uint16_t
lt2_wr8_wr12_register_copy (uint8_t input)
{
  uint8_t index;
  uint16_t value0 = UINT16_C (0x1023);
  uint16_t value1 = UINT16_C (0x4567);
  uint16_t value2 = UINT16_C (0x89ab);
  uint16_t current = 0;
  uint16_t value4 = UINT16_C (0x1357);

  for (index = 0; index < input; ++index)
    {
      current = lt2_wr4_wr12_register_copy_source[index];
      value0 += current;
      value1 += (uint16_t) index;
      value2 ^= current;
      value4 = current;
    }

  return value0 + value1 + value2 + current + value4;
}

uint16_t
lt2_wr8_wr14_register_copy (uint8_t input)
{
  uint8_t index;
  uint16_t value0 = UINT16_C (0x1023);
  uint16_t value1 = UINT16_C (0x4567);
  uint16_t current = 0;
  uint16_t filler = UINT16_C (0x89ab);
  uint16_t value4 = UINT16_C (0x1357);

  for (index = 0; index < input; ++index)
    {
      current = lt2_wr4_wr12_register_copy_source[index];
      value0 += current;
      value1 += (uint16_t) index;
      filler ^= current;
      value4 = current;
    }

  return value0 + value1 + current + filler + value4;
}

uint16_t
lt2_wr2_wr14_register_copy (uint8_t input)
{
  uint8_t index;
  uint16_t value0 = UINT16_C (0x1023);
  uint16_t target = UINT16_C (0x2468);
  uint16_t current = 0;

  for (index = 0; index < input; ++index)
    {
      current = lt2_wr4_wr12_register_copy_source[index];
      target = current;
      value0 += current;
    }

  return target + value0 + current;
}

uint16_t
lt2_wr14_wr8_register_copy (uint8_t input)
{
  uint8_t index;
  uint16_t value0 = UINT16_C (0x1023);
  uint16_t value1 = UINT16_C (0x4567);
  uint16_t target = UINT16_C (0x1357);
  uint16_t filler = UINT16_C (0x89ab);
  uint16_t source = 0;

  for (index = 0; index < input; ++index)
    {
      source = lt2_wr4_wr12_register_copy_source[index];
      value0 += source;
      value1 += (uint16_t) index;
      filler ^= source;
      target = source;
    }

  return value0 + value1 + source + filler + target;
}

uint16_t
lt2_wr12_wr4_register_copy (void)
{
  uint16_t pre = UINT16_C (0x2468);
  uint16_t source = 0;
  uint16_t filler = UINT16_C (0x89ab);
  uint16_t value0 = UINT16_C (0x1023);
  uint16_t target = UINT16_C (0x1357);

  while (lt2_wr12_wr4_register_copy_count--)
    {
      source = lt2_wr4_wr12_register_copy_source[0];
      filler ^= source;
      value0 += source;
      target = source;
      pre += source;
    }

  return target + filler + source + value0 + pre;
}

uint16_t
lt2_wr12_wr2_register_copy (void)
{
  uint16_t pre = UINT16_C (0x2468);
  uint16_t blocker = UINT16_C (0x89ab);
  uint16_t source = 0;
  uint16_t value0 = UINT16_C (0x1023);
  uint16_t target = UINT16_C (0x1357);

  while (lt2_wr12_wr2_register_copy_count--)
    {
      source = lt2_wr4_wr12_register_copy_source[0];
      blocker ^= source;
      value0 += source;
      target = source;
      pre += source;
    }

  return target + blocker + source + value0 + pre;
}

uint16_t
lt2_wr14_wr4_register_copy (void)
{
  uint16_t pre = UINT16_C (0x2468);
  uint16_t source = 0;
  uint16_t blocker = UINT16_C (0x89ab);
  uint16_t target = UINT16_C (0x1357);
  uint16_t value0 = UINT16_C (0x1023);

  lt2_wr12_wr2_register_copy_count = UINT8_C (2);
  while (lt2_wr12_wr2_register_copy_count--)
    {
      source = lt2_wr4_wr12_register_copy_source[0];
      blocker ^= source;
      value0 += source;
      target = source;
      pre += source;
    }

  return target + blocker + source + value0 + pre;
}

uint16_t
lt2_wr8_wr4_register_copy (void)
{
  uint16_t pre = UINT16_C (0x2468);
  uint16_t source = 0;
  uint16_t blocker = UINT16_C (0x89ab);
  uint16_t value0 = UINT16_C (0x1023);
  uint16_t value1 = UINT16_C (0x4567);
  uint16_t target = UINT16_C (0x1357);

  lt2_wr12_wr2_register_copy_count = UINT8_C (2);
  while (lt2_wr12_wr2_register_copy_count--)
    {
      source = lt2_wr4_wr12_register_copy_source[0];
      blocker ^= source;
      value0 += source;
      value1 += source;
      target = source;
      pre += source;
    }

  return target + blocker + source + value0 + value1 + pre;
}

uint16_t
lt2_wr12_wr6_register_copy (void)
{
  uint16_t source = 0;
  uint16_t blocker = UINT16_C (0x89ab);
  uint16_t value0 = UINT16_C (0x1023);
  uint16_t value1 = UINT16_C (0x4567);
  uint16_t target = UINT16_C (0x1357);

  lt2_wr12_wr2_register_copy_count = UINT8_C (2);
  while (lt2_wr12_wr2_register_copy_count--)
    {
      source = lt2_wr4_wr12_register_copy_source[0];
      blocker ^= source;
      value0 += source;
      value1 += source;
      target = source;
    }

  return target + blocker + source + value0 + value1;
}

uint16_t
lt2_wr14_wr6_register_copy (void)
{
  uint16_t source = 0;
  uint16_t blocker = UINT16_C (0x89ab);
  uint16_t value0 = UINT16_C (0x1023);
  uint16_t target = UINT16_C (0x1357);
  uint16_t pre = UINT16_C (0x2468);

  lt2_wr12_wr2_register_copy_count = UINT8_C (2);
  while (lt2_wr12_wr2_register_copy_count--)
    {
      source = lt2_wr4_wr12_register_copy_source[0];
      blocker ^= source;
      value0 += source;
      target = source;
      pre += source;
    }

  return target + blocker + source + value0 + pre;
}

uint32_t __attribute__ ((noinline))
lt2_wr14_wr2_register_copy_helper (void)
{
  return UINT32_C (0x10203040);
}

uint32_t
lt2_wr14_wr2_register_copy (uint8_t index)
{
  uint16_t source = ((uint16_t *)&lt2_reverse_dr12_word_source)[index];
  uint16_t target = source;
  uint32_t value = lt2_wr14_wr2_register_copy_helper ();

  return value + target;
}

uint16_t __attribute__ ((noinline))
lt2_wr8_wr6_register_copy_helper (void)
{
  return UINT16_C (0x1357);
}

uint16_t
lt2_wr8_wr6_register_copy (uint8_t count)
{
  uint16_t pre = UINT16_C (0x2468);
  uint16_t filler0 = UINT16_C (0x1023);
  uint16_t filler1 = UINT16_C (0x2134);
  uint16_t source = 0;
  uint16_t target = UINT16_C (0x1357);

  while (count--)
    {
      source = lt2_wr8_wr6_register_copy_helper ();
      target = source;
      filler0 ^= source;
      filler1 ^= source;
      pre += source;
    }

  return target + source + pre + filler0 + filler1;
}

uint16_t
lt2_wr8_wr2_register_copy (uint8_t count)
{
  uint16_t pre = UINT16_C (0x2468);
  uint16_t source = UINT16_C (0x1023);
  uint16_t filler0 = UINT16_C (0x2134);
  uint16_t filler1 = UINT16_C (0x4567);
  uint16_t target = UINT16_C (0x1357);

  while (count--)
    {
      target = source;
      source ^= filler0;
      filler0 += filler1;
      filler1 += source;
      pre += target;
    }

  return target + source + filler0 + filler1 + pre;
}

uint16_t
lt2_wr12_wr8_register_copy (uint8_t count)
{
  uint16_t pre = UINT16_C (0x2468);
  uint16_t value0 = UINT16_C (0x1023);
  uint16_t value1 = UINT16_C (0x4567);
  uint16_t target = UINT16_C (0x1357);
  uint16_t source = 0;
  uint16_t value2 = UINT16_C (0x89ab);

  while (count--)
    {
      source = lt2_wr4_wr12_register_copy_source[0];
      target = source;
      value0 += source;
      value1 ^= source;
      value2 += target;
      pre += target;
    }

  return pre + value0 + value1 + value2 + source + target;
}

uint16_t
lt2_wr6_wr12_register_copy (void)
{
  uint16_t target = UINT16_C (0x2468);
  uint16_t value1 = UINT16_C (0x4567);
  uint16_t value2 = UINT16_C (0x89ab);
  uint16_t filler = UINT16_C (0x1023);
  uint16_t source = 0;

  while (lt2_wr6_wr12_register_copy_count--)
    {
      source = lt2_wr4_wr12_register_copy_source[0];
      target = source;
      value1 += lt2_wr6_wr12_register_copy_count;
      value2 ^= source;
      filler += target;
    }

  return target + value1 + value2 + filler + source;
}

uint16_t
lt2_reverse_wr14_register_copy (void)
{
  int index;

  for (index = 0; index < lt2_reverse_wr14_register_copy_count; ++index)
    {
      int reverse;

      for (reverse = lt2_reverse_wr14_register_copy_count - 1;
           reverse > index; --reverse)
        if (lt2_reverse_wr14_register_copy_values[reverse - 1] <
            lt2_reverse_wr14_register_copy_values[reverse])
          {
            int temporary =
              lt2_reverse_wr14_register_copy_values[reverse];

            lt2_reverse_wr14_register_copy_values[reverse] =
              lt2_reverse_wr14_register_copy_values[reverse - 1];
            lt2_reverse_wr14_register_copy_values[reverse - 1] = temporary;
          }
    }

  return (uint16_t) lt2_reverse_wr14_register_copy_values[0];
}

float
lt2_reverse_wr8_load (void)
{
  float alpha = lt2_reverse_wr8_load_source;
  float beta = lt2_reverse_wr8_load_source + alpha;
  float gamma = lt2_reverse_wr8_load_source + beta;

  return alpha + beta + gamma;
}

float
lt2_volatile_reverse_wr8_load_guard (void)
{
  float alpha = lt2_volatile_reverse_wr8_load_source;
  float beta = lt2_volatile_reverse_wr8_load_source + alpha;
  float gamma = lt2_volatile_reverse_wr8_load_source + beta;

  return alpha + beta + gamma;
}
#endif

#if defined (LT2_POINTER_MOVE_RUNTIME) || \
    (!defined (LT2_NATIVE_MOVE_RUNTIME) && \
     !defined (LT2_VOLATILE_LOAD_RUNTIME) && \
     !defined (LT2_REVERSE_STORE_RUNTIME) && \
     !defined (LT2_REVERSE_LOAD_RUNTIME))
__xdata uint8_t lt2_pointer_targets[4] = {
  UINT8_C (0x19), UINT8_C (0x2a), UINT8_C (0x3b), UINT8_C (0x4c)
};
__xdata uint8_t *lt2_pointer_slot;
__xdata uint8_t * volatile lt2_volatile_pointer_slot;

uint8_t
lt2_wr6_pointer_roundtrip (uint8_t index, uint8_t bias,
                           __xdata uint8_t *pointer)
{
  pointer += index;
  lt2_pointer_slot = pointer;
  *pointer = bias;
  return *lt2_pointer_slot;
}

uint8_t
lt2_volatile_wr6_pointer_guard (uint8_t index, uint8_t bias,
                                __xdata uint8_t *pointer)
{
  pointer += index;
  lt2_volatile_pointer_slot = pointer;
  *pointer = bias;
  return *lt2_volatile_pointer_slot;
}
#endif

#if defined (LT2_NATIVE_MOVE_RUNTIME) || \
    defined (LT2_VOLATILE_LOAD_RUNTIME) || \
    defined (LT2_POINTER_MOVE_RUNTIME) || \
    defined (LT2_REVERSE_STORE_RUNTIME) || \
    defined (LT2_REVERSE_LOAD_RUNTIME)
volatile __xdata __at (0x010100) uint8_t lt2_native_move_status;
#endif

#if defined (LT2_NATIVE_MOVE_RUNTIME)
void
main (void)
{
  lt2_remaining_immediate_iterations = 2;
  if (lt2_native_dword_load () != UINT32_C (0xf2235484) ||
      lt2_native_word_load (0x5a) != UINT16_C (0xe745) ||
      lt2_forward_wr12_offset_load (2) != UINT16_C (0x9381) ||
      lt2_stack_wr14_load (UINT32_C (0x10203040),
                           UINT32_C (0x50607080),
                           UINT32_C (0x90a0b0c0)) != UINT32_C (0xd0e0f0c0) ||
      lt2_stack_wr12_inc (UINT32_C (0x10203040),
                          UINT32_C (0x50607080),
                          UINT32_C (0x90a0b0c0)) != UINT32_C (0x6080a0c1) ||
      lt2_stack_wr12_a_reload (UINT32_C (0x10203040),
                               UINT32_C (0x50607080),
                               UINT32_C (0x90a0b0c0)) != UINT32_C (0x90a0b0c1) ||
      lt2_stack_wr14_store (UINT32_C (0x10203040),
                            UINT32_C (0x50607080),
                            UINT32_C (0x90a0b0c0)) != UINT32_C (0xf1a19080) ||
      lt2_stack_wr12_clear_store (UINT32_C (0x10203040),
                                  UINT32_C (0x50607080),
                                  UINT32_C (0x90a0b0c0)) != UINT32_C (0xf1a19080) ||
      lt2_stack_wr8_clear_store (UINT32_C (0x10203040),
                                 UINT32_C (0x50607080),
                                 UINT32_C (0x90a0b0c0)) != UINT32_C (0xf1a19080) ||
      lt2_stack_wr6_zero_store (UINT16_C (0xa1b2)) != UINT16_C (0xfbe8) ||
      lt2_stack_wr4_zero_store (UINT16_C (0xa1b2)) != UINT16_C (0x7117) ||
      lt2_stack_wr2_zero_store (UINT16_C (0xa1b2)) != UINT16_C (0x6626) ||
      lt2_volatile_stack_wr6_zero_store_guard (UINT16_C (0xa1b2)) !=
        UINT16_C (0x0000) ||
      lt2_volatile_stack_wr4_zero_store_guard (UINT16_C (0xa1b2)) !=
        UINT16_C (0x7117) ||
      lt2_volatile_stack_wr2_zero_store_guard (UINT16_C (0xa1b2)) !=
        UINT16_C (0x6626) ||
      lt2_high_immediate_init (2) != UINT16_C (0xd298) ||
      lt2_remaining_immediate_init () != UINT16_C (0xa51e) ||
      lt2_remaining_immediate_iterations != 0 ||
      lt2_wr6_explicit_load () != 0 ||
      lt2_wr6_explicit_store () != 0 ||
      lt2_wr6_explicit_values[0] != UINT16_C (0xa1b2) ||
      lt2_wr6_explicit_values[1] != UINT16_C (0xc3d4) ||
      lt2_wr6_explicit_values[2] != UINT16_C (0xe5f6) ||
      lt2_wr6_explicit_values[3] != UINT16_C (0x789a) ||
      lt2_native_dword_store (0x12) != UINT32_C (0xf1215192) ||
      lt2_dword_results[0] != UINT32_C (0x10203052) ||
      lt2_dword_results[1] != UINT32_C (0x50607092) ||
      lt2_dword_results[2] != UINT32_C (0x90a0b0ae) ||
      lt2_native_word_store (0x5a) != UINT16_C (0x1a78) ||
      lt2_word_results[0] != UINT16_C (0x4060) ||
      lt2_word_results[1] != UINT16_C (0x20e0) ||
      lt2_word_results[2] != UINT16_C (0x4160) ||
      lt2_word_results[3] != UINT16_C (0x444c) ||
      lt2_word_results[4] != UINT16_C (0xffff) ||
      lt2_word_results[5] != UINT16_C (0x3333))
    lt2_native_move_status = 0xee;
  else
    lt2_native_move_status = 0x55;

  for (;;)
    {
    }
}
#endif

#if defined (LT2_VOLATILE_LOAD_RUNTIME)
void
main (void)
{
  if (lt2_volatile_dword_load_guard () != UINT32_C (0xf2235484) ||
      lt2_volatile_word_load_guard (0x5a) != UINT16_C (0xe745) ||
      lt2_volatile_forward_wr12_offset_load_guard (2) != UINT16_C (0x9381) ||
      lt2_volatile_wr6_explicit_load_guard () != 0 ||
      lt2_volatile_wr6_explicit_store_guard () != 0 ||
      lt2_volatile_wr6_explicit_values[0] != UINT16_C (0x1357) ||
      lt2_volatile_wr6_explicit_values[1] != UINT16_C (0x2468) ||
      lt2_volatile_wr6_explicit_values[2] != UINT16_C (0xabcd) ||
      lt2_volatile_wr6_explicit_values[3] != UINT16_C (0xef01))
    lt2_native_move_status = 0xee;
  else
    lt2_native_move_status = 0x55;

  for (;;)
    {
    }
}
#endif

#if defined (LT2_REVERSE_STORE_RUNTIME)
void
main (void)
{
  if (lt2_reverse_high_store (0x12) != UINT32_C (0x204060a5) ||
      lt2_reverse_high_result != UINT32_C (0x10203053) ||
      lt2_volatile_reverse_high_store_guard (0x12) !=
        UINT32_C (0xa0c0e125) ||
      lt2_volatile_reverse_high_result != UINT32_C (0x50607093) ||
      lt2_reverse_wr14_store (2) != UINT16_C (0x1fe5) ||
      lt2_reverse_wr14_result != UINT16_C (0x436b) ||
      lt2_volatile_reverse_wr14_store_guard (2) != UINT16_C (0xc2ab) ||
      lt2_volatile_reverse_wr14_result != UINT16_C (0x9ac2) ||
      lt2_reverse_wr12_store (2) != UINT16_C (0xc099) ||
      lt2_reverse_wr12_result != UINT16_C (0xcdf7) ||
      lt2_volatile_reverse_wr12_store_guard (2) != UINT16_C (0xb507) ||
      lt2_volatile_reverse_wr12_result != UINT16_C (0xace5) ||
      lt2_reverse_wr8_store (2) != UINT16_C (0x98f4) ||
      lt2_reverse_wr8_result != UINT16_C (0x238e) ||
      lt2_volatile_reverse_wr8_store_guard (2) != UINT16_C (0xd6ed) ||
      lt2_volatile_reverse_wr8_result != UINT16_C (0x1644))
    lt2_native_move_status = 0xee;
  else
    lt2_native_move_status = 0x55;

  for (;;)
    {
    }
}
#endif

#if defined (LT2_REVERSE_LOAD_RUNTIME)
void
main (void)
{
  lt2_reverse_wr14_load (lt2_reverse_wr14_results,
                         lt2_reverse_wr14_left,
                         lt2_reverse_wr14_right, UINT16_C (4));
  lt2_volatile_reverse_wr14_load_guard (
    lt2_volatile_reverse_wr14_results, lt2_reverse_wr14_left,
    lt2_reverse_wr14_right, UINT16_C (4));

  if (lt2_reverse_dr12_load () != UINT32_C (0x102043c4) ||
      lt2_reverse_dr12_snapshot_sink != UINT32_C (0x10203040) ||
      lt2_volatile_reverse_dr12_load_guard () != UINT32_C (0x50609524) ||
      lt2_reverse_wr14_results[0] != UINT16_C (0) ||
      lt2_reverse_wr14_results[1] != UINT16_C (0) ||
      lt2_reverse_wr14_results[2] != UINT16_C (1) ||
      lt2_reverse_wr14_results[3] != UINT16_C (0) ||
      lt2_volatile_reverse_wr14_results[0] != UINT16_C (0) ||
      lt2_volatile_reverse_wr14_results[1] != UINT16_C (0) ||
      lt2_volatile_reverse_wr14_results[2] != UINT16_C (1) ||
      lt2_volatile_reverse_wr14_results[3] != UINT16_C (0) ||
      lt2_reverse_wr12_load (2) != UINT16_C (0xb47c) ||
      lt2_volatile_reverse_wr12_load_guard (2) != UINT16_C (0xabda) ||
      lt2_reverse_wr4_register_copy (4) != UINT16_C (0x3456) ||
      lt2_reverse_wr6_register_copy () != UINT16_C (0x3456) ||
      lt2_wr4_wr12_register_copy () != UINT16_C (0xe5ba) ||
      lt2_wr2_wr12_register_copy () != UINT8_C (3) ||
      lt2_wr8_wr12_register_copy (2) != UINT16_C (0x2806) ||
      lt2_wr8_wr14_register_copy (2) != UINT16_C (0x2806) ||
      lt2_wr2_wr14_register_copy (2) != UINT16_C (0x47e2) ||
      lt2_wr14_wr8_register_copy (2) != UINT16_C (0x2806) ||
      lt2_wr12_wr4_register_copy () != UINT16_C (0xc508) ||
      lt2_wr12_wr2_register_copy () != UINT16_C (0xc508) ||
      lt2_wr14_wr4_register_copy () != UINT16_C (0xc508) ||
      lt2_wr8_wr4_register_copy () != UINT16_C (0x0cb5) ||
      lt2_wr12_wr6_register_copy () != UINT16_C (0xe607) ||
      lt2_wr14_wr6_register_copy () != UINT16_C (0xc508) ||
      lt2_wr14_wr2_register_copy (0) != UINT32_C (0x10204397) ||
      lt2_wr8_wr6_register_copy (2) != UINT16_C (0xa31b) ||
      lt2_wr8_wr2_register_copy (2) != UINT16_C (0x9968) ||
      lt2_wr12_wr8_register_copy (2) != UINT16_C (0x0cb5) ||
      lt2_wr6_wr12_register_copy () != UINT16_C (0xe3c2) ||
      lt2_reverse_wr14_register_copy () != UINT16_C (46) ||
      lt2_reverse_wr8_load () != 81.75f ||
      lt2_volatile_reverse_wr8_load_guard () != 44.25f)
    lt2_native_move_status = 0xee;
  else
    lt2_native_move_status = 0x55;

  for (;;)
    {
    }
}
#endif

#if defined (LT2_POINTER_MOVE_RUNTIME)
void
main (void)
{
  if (lt2_wr6_pointer_roundtrip (1, UINT8_C (0xa5),
                                 &lt2_pointer_targets[0]) != UINT8_C (0xa5) ||
      lt2_pointer_slot != &lt2_pointer_targets[1] ||
      lt2_pointer_targets[1] != UINT8_C (0xa5) ||
      lt2_volatile_wr6_pointer_guard (2, UINT8_C (0x6d),
                                      &lt2_pointer_targets[0]) !=
        UINT8_C (0x6d) ||
      lt2_volatile_pointer_slot != &lt2_pointer_targets[2] ||
      lt2_pointer_targets[2] != UINT8_C (0x6d))
    lt2_native_move_status = 0xee;
  else
    lt2_native_move_status = 0x55;

  for (;;)
    {
    }
}
#endif
