/* LT-2: a following MOV A,source may read the old A (ACC/R11 aliases).
 * --peep-asm exercises the production optimizer with exact instruction forms.
 * String assembly retains the generator's tab-separated instruction format.
 * This is an inline-assembly C regression, not a pure-C codegen reproducer.
 */
#ifndef ACC_SOURCE
#define ACC_SOURCE "acc"
#endif

__sfr __at (0xe0) acc_alias;
volatile __data unsigned char status;
volatile __data unsigned char results[28];

unsigned char probe0 (void) __naked
{
  __asm__ (
    "mov\ta,#0x69\n"
    "push\tacc\n"
    "mov\ta,#0xa1\n"
    "push\tacc\n"
    "mov\ta,#0xb2\n"
    "push\tacc\n"
    "mov\ta,#0x69\n"
    "push\tacc\n"
    "mov\twr12,#0xdead\n"
    "mov\tr15,#0x5a\n"
    "mov\ta,#0x3c\n"
    "mov\ta,@spx-0x0001\n"
    "mov\tr13,a\n"
    "mov\ta,@spx-0x0002\n"
    "mov\tr12,a\n"
    "mov\ta," ACC_SOURCE "\n"
    "mov\tdpl,a\n"
    "mov\ta,r12\n"
    "mov\t(_results + 1),a\n"
    "mov\ta,r13\n"
    "mov\t(_results + 2),a\n"
    "mov\ta,@spx-0x0002\n"
    "mov\t(_results + 3),a\n"
    "mov\ta,@spx-0x0001\n"
    "mov\t(_results + 4),a\n"
    "mov\ta,@spx-0x0003\n"
    "mov\t(_results + 5),a\n"
    "mov\ta,@spx\n"
    "mov\t(_results + 6),a\n"
    "pop\tacc\n"
    "pop\tacc\n"
    "pop\tacc\n"
    "pop\tacc\n"
    "eret\n"
  );
}

unsigned char probe1 (void) __naked
{
  __asm__ (
    "mov\ta,#0x69\n"
    "push\tacc\n"
    "mov\ta,#0xa1\n"
    "push\tacc\n"
    "mov\ta,#0xb2\n"
    "push\tacc\n"
    "mov\ta,#0x69\n"
    "push\tacc\n"
    "mov\twr8,#0xdead\n"
    "mov\tr15,#0x5a\n"
    "mov\ta,#0x3c\n"
    "mov\ta,@spx-0x0001\n"
    "mov\tr9,a\n"
    "mov\ta,@spx-0x0002\n"
    "mov\tr8,a\n"
    "mov\ta," ACC_SOURCE "\n"
    "mov\tdpl,a\n"
    "mov\ta,r8\n"
    "mov\t(_results + 8),a\n"
    "mov\ta,r9\n"
    "mov\t(_results + 9),a\n"
    "mov\ta,@spx-0x0002\n"
    "mov\t(_results + 10),a\n"
    "mov\ta,@spx-0x0001\n"
    "mov\t(_results + 11),a\n"
    "mov\ta,@spx-0x0003\n"
    "mov\t(_results + 12),a\n"
    "mov\ta,@spx\n"
    "mov\t(_results + 13),a\n"
    "pop\tacc\n"
    "pop\tacc\n"
    "pop\tacc\n"
    "pop\tacc\n"
    "eret\n"
  );
}

unsigned char probe2 (void) __naked
{
  __asm__ (
    "mov\ta,#0x69\n"
    "push\tacc\n"
    "push\tacc\n"
    "push\tacc\n"
    "push\tacc\n"
    "mov\twr12,#0xa1b2\n"
    "mov\tr15,#0x5a\n"
    "mov\ta,#0x3c\n"
    "mov\ta,r13\n"
    "mov\t@spx-0x0001,a\n"
    "mov\ta,r12\n"
    "mov\t@spx-0x0002,a\n"
    "mov\ta," ACC_SOURCE "\n"
    "mov\tdpl,a\n"
    "mov\ta,r12\n"
    "mov\t(_results + 15),a\n"
    "mov\ta,r13\n"
    "mov\t(_results + 16),a\n"
    "mov\ta,@spx-0x0002\n"
    "mov\t(_results + 17),a\n"
    "mov\ta,@spx-0x0001\n"
    "mov\t(_results + 18),a\n"
    "mov\ta,@spx-0x0003\n"
    "mov\t(_results + 19),a\n"
    "mov\ta,@spx\n"
    "mov\t(_results + 20),a\n"
    "pop\tacc\n"
    "pop\tacc\n"
    "pop\tacc\n"
    "pop\tacc\n"
    "eret\n"
  );
}

unsigned char probe3 (void) __naked
{
  __asm__ (
    "mov\ta,#0x69\n"
    "push\tacc\n"
    "push\tacc\n"
    "push\tacc\n"
    "push\tacc\n"
    "mov\twr8,#0xa1b2\n"
    "mov\tr15,#0x5a\n"
    "mov\ta,#0x3c\n"
    "mov\ta,r9\n"
    "mov\t@spx-0x0001,a\n"
    "mov\ta,r8\n"
    "mov\t@spx-0x0002,a\n"
    "mov\ta," ACC_SOURCE "\n"
    "mov\tdpl,a\n"
    "mov\ta,r8\n"
    "mov\t(_results + 22),a\n"
    "mov\ta,r9\n"
    "mov\t(_results + 23),a\n"
    "mov\ta,@spx-0x0002\n"
    "mov\t(_results + 24),a\n"
    "mov\ta,@spx-0x0001\n"
    "mov\t(_results + 25),a\n"
    "mov\ta,@spx-0x0003\n"
    "mov\t(_results + 26),a\n"
    "mov\ta,@spx\n"
    "mov\t(_results + 27),a\n"
    "pop\tacc\n"
    "pop\tacc\n"
    "pop\tacc\n"
    "pop\tacc\n"
    "eret\n"
  );
}

void main (void)
{
  status = 0;
  results[0] = probe0 ();
  results[7] = probe1 ();
  results[14] = probe2 ();
  results[21] = probe3 ();
  status = 0x55;
  /* uCsim -m takes its exit status from DPH:DPL. */
  __asm__ (
    "mov\tdptr,#0\n"
  );
  for (;;)
    {
    }
}
