/* Runtime test for small EJMP-vector switches. The runner checks the results
   and matches DR28 against the linked vector for the last in-range selector. */
volatile __data __at (0x30) unsigned char results[8];

static unsigned char
classify (unsigned char s)
{
  switch (s)
    {
    case 0: return 0x11;
    case 1: return 0x22;
    case 2: return 0x44;
    case 3: return 0x88;
    default: return 0xee;
    }
}

void
switch_done (void)
{
  for (;;)
    results[0] = results[0];
}

void
main (void)
{
  unsigned char i;
  for (i = 0; i < 6; i++)
    results[i] = classify (i);
  results[6] = classify (200);   /* default arm (no table dispatch) */
  __asm
    mov 0x40, dr28               ; selected vector address
    __endasm;
  results[7] = 0xa5;
  switch_done ();
}
