/* LT-2 high-byte-first WR12 <- WR0 register-copy fixture. */

#include <stdint.h>

static unsigned long int lt2_high_first_wr12_wr0_textsize;
static int lt2_high_first_wr12_wr0_error;
static void *lt2_high_first_wr12_wr0_infile;
static void *lt2_high_first_wr12_wr0_outfile;

int lt2_high_first_wr12_wr0_fp (int, void *);

int __attribute__ ((noinline))
lt2_high_first_wr12_wr0_fg (void *fp)
{
  volatile int i = 1;
  (void) fp;
  return i;
}

static void __attribute__ ((noinline))
lt2_high_first_wr12_wr0_error_report (const char *message)
{
  (void) message;
  lt2_high_first_wr12_wr0_error++;
}

static int __attribute__ ((noinline))
lt2_high_first_wr12_wr0_decode_char (void)
{
  volatile int i = 255;
  return i;
}

static void __attribute__ ((noinline))
lt2_high_first_wr12_wr0 (void)
{
  int j, k, c;
  unsigned long int count;

  lt2_high_first_wr12_wr0_textsize =
    lt2_high_first_wr12_wr0_fg (lt2_high_first_wr12_wr0_infile);
  for (count = 0; count < lt2_high_first_wr12_wr0_textsize; )
    {
      c = lt2_high_first_wr12_wr0_decode_char ();
      if (c < 256)
        {
          if (lt2_high_first_wr12_wr0_fp (
                c, lt2_high_first_wr12_wr0_outfile) == -1)
            lt2_high_first_wr12_wr0_error_report ("");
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

#if defined (LT2_HIGH_FIRST_WR12_WR0_RUNTIME)
int __attribute__ ((noinline))
lt2_high_first_wr12_wr0_fp (int c, void *fp)
{
  (void) c;
  (void) fp;
  return -1;
}

volatile __xdata __at (0x010100) uint8_t
  lt2_high_first_wr12_wr0_status;

void
main (void)
{
  lt2_high_first_wr12_wr0_error = 0;
  lt2_high_first_wr12_wr0 ();
  lt2_high_first_wr12_wr0_status =
    lt2_high_first_wr12_wr0_error == 1 ? 0x55 : 0xee;
  for (;;)
    {
    }
}
#endif
