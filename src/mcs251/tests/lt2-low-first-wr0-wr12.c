/* LT-2 low-byte-first WR0 <- WR12 register-copy fixture. */

#include <stdint.h>

static unsigned long int lt2_low_first_wr0_wr12_textsize;
static int lt2_low_first_wr0_wr12_error;
static void *lt2_low_first_wr0_wr12_infile;
static void *lt2_low_first_wr0_wr12_outfile;

int lt2_low_first_wr0_wr12_fp (int, void *);

int __attribute__ ((noinline))
lt2_low_first_wr0_wr12_fg (void *fp)
{
  volatile int i = 1;
  (void) fp;
  return i;
}

static void __attribute__ ((noinline))
lt2_low_first_wr0_wr12_error_report (const char *message)
{
  (void) message;
  lt2_low_first_wr0_wr12_error++;
}

static int __attribute__ ((noinline))
lt2_low_first_wr0_wr12_decode_char (void)
{
  volatile int i = 255;
  return i;
}

static void __attribute__ ((noinline))
lt2_low_first_wr0_wr12 (void)
{
  int j, k, c;
  unsigned long int count;

  lt2_low_first_wr0_wr12_textsize =
    lt2_low_first_wr0_wr12_fg (lt2_low_first_wr0_wr12_infile);
  for (count = 0; count < lt2_low_first_wr0_wr12_textsize; )
    {
      c = lt2_low_first_wr0_wr12_decode_char ();
      if (c < 256)
        {
          if (lt2_low_first_wr0_wr12_fp (
                c, lt2_low_first_wr0_wr12_outfile) == -1)
            lt2_low_first_wr0_wr12_error_report ("");
          count++;
        }
      else
        {
          j = c - 255 + 2;
          for (k = 0; k < j; k++)
            count++;
        }
    }
}

#if defined (LT2_LOW_FIRST_WR0_WR12_RUNTIME)
int __attribute__ ((noinline))
lt2_low_first_wr0_wr12_fp (int c, void *fp)
{
  (void) c;
  (void) fp;
  return -1;
}

volatile __xdata __at (0x010100) uint8_t
  lt2_low_first_wr0_wr12_status;

void
main (void)
{
  lt2_low_first_wr0_wr12_error = 0;
  lt2_low_first_wr0_wr12 ();
  lt2_low_first_wr0_wr12_status =
    lt2_low_first_wr0_wr12_error == 1 ? 0x55 : 0xee;
  for (;;)
    {
    }
}
#endif
