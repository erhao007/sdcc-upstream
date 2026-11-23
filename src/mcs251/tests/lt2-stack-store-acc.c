/* LT-2 stack-store folds must preserve the live accumulator and stack bytes.
 * --peep-asm feeds the exact generated instruction forms through the production
 * optimizer.  WR immediates isolate the store from byte-MOV setup rules.
 * LT2_RELOAD probes aliases and real overwrites; LT2_RESTART also exercises
 * interactions with later rules that restart the shared peephole pass.
 */

__sfr __at (0xe0) acc_alias;
volatile __data unsigned char status;
volatile __data unsigned char values[6];
volatile __data unsigned char stack_bytes[24];
volatile __data unsigned char restart_bytes[2];

unsigned char probe0 (void) __naked
{
  __asm
    mov r15,#0x5a
    mov a,#0x69
    push acc
    push acc
    push acc
    push acc
    mov wr0,#0xa0b0
    mov a,r1
    mov @spx-0x0002,a
    mov a,r0
    mov @spx-0x0003,a
#ifdef LT2_RELOAD
    mov a,LT2_RELOAD
#endif
    mov dpl,a
#ifdef LT2_RESTART
    /* A later high-bank rule restarts the optimizer.  Its writes keep the
       sequence live; the saved DPL and original stack remain unchanged. */
    mov a,@spx-0x0002
    mov r13,a
    mov a,@spx-0x0003
    mov r12,a
    mov a,#0x5a
    mov _restart_bytes,r12
    mov (_restart_bytes + 1),r13
#endif
    mov a,@spx-0x0003
    mov (_stack_bytes + 0),a
    mov a,@spx-0x0002
    mov (_stack_bytes + 1),a
    mov a,@spx-0x0001
    mov (_stack_bytes + 2),a
    mov a,@spx
    mov (_stack_bytes + 3),a
    pop acc
    pop acc
    pop acc
    pop acc
    eret
  __endasm;
}

unsigned char probe1 (void) __naked
{
  __asm
    mov r15,#0x5a
    mov a,#0x69
    push acc
    push acc
    push acc
    push acc
    mov wr2,#0xa2b2
    mov a,r3
    mov @spx-0x0002,a
    mov a,r2
    mov @spx-0x0003,a
#ifdef LT2_RELOAD
    mov a,LT2_RELOAD
#endif
    mov dpl,a
#ifdef LT2_RESTART
    /* A later high-bank rule restarts the optimizer.  Its writes keep the
       sequence live; the saved DPL and original stack remain unchanged. */
    mov a,@spx-0x0002
    mov r13,a
    mov a,@spx-0x0003
    mov r12,a
    mov a,#0x5a
    mov _restart_bytes,r12
    mov (_restart_bytes + 1),r13
#endif
    mov a,@spx-0x0003
    mov (_stack_bytes + 4),a
    mov a,@spx-0x0002
    mov (_stack_bytes + 5),a
    mov a,@spx-0x0001
    mov (_stack_bytes + 6),a
    mov a,@spx
    mov (_stack_bytes + 7),a
    pop acc
    pop acc
    pop acc
    pop acc
    eret
  __endasm;
}

unsigned char probe2 (void) __naked
{
  __asm
    mov r15,#0x5a
    mov a,#0x69
    push acc
    push acc
    push acc
    push acc
    mov wr4,#0xa4b4
    mov a,r5
    mov @spx-0x0002,a
    mov a,r4
    mov @spx-0x0003,a
#ifdef LT2_RELOAD
    mov a,LT2_RELOAD
#endif
    mov dpl,a
#ifdef LT2_RESTART
    /* A later high-bank rule restarts the optimizer.  Its writes keep the
       sequence live; the saved DPL and original stack remain unchanged. */
    mov a,@spx-0x0002
    mov r13,a
    mov a,@spx-0x0003
    mov r12,a
    mov a,#0x5a
    mov _restart_bytes,r12
    mov (_restart_bytes + 1),r13
#endif
    mov a,@spx-0x0003
    mov (_stack_bytes + 8),a
    mov a,@spx-0x0002
    mov (_stack_bytes + 9),a
    mov a,@spx-0x0001
    mov (_stack_bytes + 10),a
    mov a,@spx
    mov (_stack_bytes + 11),a
    pop acc
    pop acc
    pop acc
    pop acc
    eret
  __endasm;
}

unsigned char probe3 (void) __naked
{
  __asm
    mov r15,#0x5a
    mov a,#0x69
    push acc
    push acc
    push acc
    push acc
    mov wr6,#0xa6b6
    mov a,r7
    mov @spx-0x0002,a
    mov a,r6
    mov @spx-0x0003,a
#ifdef LT2_RELOAD
    mov a,LT2_RELOAD
#endif
    mov dpl,a
#ifdef LT2_RESTART
    /* A later high-bank rule restarts the optimizer.  Its writes keep the
       sequence live; the saved DPL and original stack remain unchanged. */
    mov a,@spx-0x0002
    mov r13,a
    mov a,@spx-0x0003
    mov r12,a
    mov a,#0x5a
    mov _restart_bytes,r12
    mov (_restart_bytes + 1),r13
#endif
    mov a,@spx-0x0003
    mov (_stack_bytes + 12),a
    mov a,@spx-0x0002
    mov (_stack_bytes + 13),a
    mov a,@spx-0x0001
    mov (_stack_bytes + 14),a
    mov a,@spx
    mov (_stack_bytes + 15),a
    pop acc
    pop acc
    pop acc
    pop acc
    eret
  __endasm;
}

unsigned char probe4 (void) __naked
{
  __asm
    mov r15,#0x5a
    mov a,#0x69
    push acc
    push acc
    push acc
    push acc
    mov wr2,#0xa2b2
    mov a,r3
    mov @spx,a
    mov a,r2
    mov @spx-0x0001,a
#ifdef LT2_RELOAD
    mov a,LT2_RELOAD
#endif
    mov dpl,a
#ifdef LT2_RESTART
    /* A later high-bank rule restarts the optimizer.  Its writes keep the
       sequence live; the saved DPL and original stack remain unchanged. */
    mov a,@spx-0x0002
    mov r13,a
    mov a,@spx-0x0003
    mov r12,a
    mov a,#0x5a
    mov _restart_bytes,r12
    mov (_restart_bytes + 1),r13
#endif
    mov a,@spx-0x0001
    mov (_stack_bytes + 16),a
    mov a,@spx
    mov (_stack_bytes + 17),a
    mov a,@spx-0x0003
    mov (_stack_bytes + 18),a
    mov a,@spx-0x0002
    mov (_stack_bytes + 19),a
    pop acc
    pop acc
    pop acc
    pop acc
    eret
  __endasm;
}

unsigned char probe5 (void) __naked
{
  __asm
    mov r15,#0x5a
    mov a,#0x69
    push acc
    push acc
    push acc
    push acc
    mov wr4,#0xa4b4
    mov a,r5
    mov @spx,a
    mov a,r4
    mov @spx-0x0001,a
#ifdef LT2_RELOAD
    mov a,LT2_RELOAD
#endif
    mov dpl,a
#ifdef LT2_RESTART
    /* A later high-bank rule restarts the optimizer.  Its writes keep the
       sequence live; the saved DPL and original stack remain unchanged. */
    mov a,@spx-0x0002
    mov r13,a
    mov a,@spx-0x0003
    mov r12,a
    mov a,#0x5a
    mov _restart_bytes,r12
    mov (_restart_bytes + 1),r13
#endif
    mov a,@spx-0x0001
    mov (_stack_bytes + 20),a
    mov a,@spx
    mov (_stack_bytes + 21),a
    mov a,@spx-0x0003
    mov (_stack_bytes + 22),a
    mov a,@spx-0x0002
    mov (_stack_bytes + 23),a
    pop acc
    pop acc
    pop acc
    pop acc
    eret
  __endasm;
}

void main (void)
{
  status = 0;
  values[0] = probe0 ();
  values[1] = probe1 ();
  values[2] = probe2 ();
  values[3] = probe3 ();
  values[4] = probe4 ();
  values[5] = probe5 ();
  status = 0x55;
  /* uCsim -m derives its exit code from DPH:DPL. */
  __asm
    mov dptr,#0
  __endasm;
  for (;;)
    {
    }
}
