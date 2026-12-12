/*
   loop-15.c from the execute part of the gcc torture tests.
 */

#include <stdint.h>

static int lt2_low_first_wr0_wr14_error;

#ifdef __SDCC
#pragma std_c99
#endif

/* Bombed with a segfault on powerpc-linux.  doloop.c generated wrong
   loop count.  */
void
foo (unsigned long *start, unsigned long *end)
{
  unsigned long *temp = end - 1;

  while (end > start)
    *end-- = *temp--;
}

void
lt2_low_first_wr0_wr14 (void)
{
#ifndef __SDCC_pdk14 // Lack of memory
  unsigned long a[5];
  int start, end, k;

  for (start = 0; start < 5; start++)
    for (end = 0; end < 5; end++)
      {
	for (k = 0; k < 5; k++)
	  a[k] = k;

	foo (a + start, a + end);

	for (k = 0; k <= start; k++)
	  if (a[k] != k)
	    lt2_low_first_wr0_wr14_error = 1;

	for (k = start + 1; k <= end; k++)
	  if (a[k] != k - 1)
	    lt2_low_first_wr0_wr14_error = 1;

	for (k = end + 1; k < 5; k++)
	  if (a[k] != k)
	    lt2_low_first_wr0_wr14_error = 1;
      }
#endif
  return;
}

#if defined(LT2_LOW_FIRST_WR0_WR14_RUNTIME)
volatile __xdata __at (0x010100) uint8_t lt2_low_first_wr0_wr14_status;
void main(void) {
  lt2_low_first_wr0_wr14_error = 0;
  lt2_low_first_wr0_wr14();
  lt2_low_first_wr0_wr14_status = lt2_low_first_wr0_wr14_error == 0 ? 0x55 : 0xee;
  for (;;) {}
}
#endif
