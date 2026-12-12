/* LT-2 direct tail-call fail-closed codegen fixture.

   This file is compiled to assembly only.  Every wrapper below exercises a
   guard that must keep ECALL and the caller epilogue instead of selecting the
   ordinary frame-free direct-call EJMP optimization. */

#include <stdint.h>

typedef struct tail_pair
{
  uint16_t low;
  uint16_t high;
} tail_pair;

extern uint32_t tail_target (uint32_t, uint8_t);
extern uint32_t bank_target (uint32_t) __using (1);
extern uint32_t stack_target (uint32_t, uint32_t, uint32_t, uint32_t,
                              uint32_t) __reentrant;
extern __bit bit_target (__bit);
extern tail_pair aggregate_target (uint16_t);
extern uint32_t longjmp (uint32_t, uint8_t);
extern void void_target (void);
extern uint8_t (*tail_indirect_target) (uint8_t);

uint32_t
critical_forward (uint32_t value) __critical
{
  return tail_target (value, 1);
}

uint32_t
bank_forward (uint32_t value)
{
  return bank_target (value);
}

uint32_t
stack_arg_forward (uint32_t value)
{
  return stack_target (1, 2, 3, 4, value);
}

uint8_t
indirect_forward (uint8_t value)
{
  return tail_indirect_target (value);
}

__bit
bit_forward (__bit value)
{
  return bit_target (value);
}

tail_pair
aggregate_forward (uint16_t value)
{
  return aggregate_target (value);
}

uint32_t
longjmp_name_forward (uint32_t value)
{
  return longjmp (value, 1);
}

void
isr_forward (void) __interrupt (1)
{
  void_target ();
}
