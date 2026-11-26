/* The two physical pointers use the same offset in different Flash banks. */
#include <stdint.h>

const volatile uint8_t __code __at(0xFE8000) fe_byte = 0x32;
const volatile uint8_t __code __at(0xFF8000) ff_byte = 0x6D;
volatile uint8_t __xdata __at(0xF800) verdict[4];

uint8_t upper_read(const volatile uint8_t __code *p);
void high_code_link_done(void) { for (;;) verdict[0] = verdict[0]; }

void main(void)
{
    verdict[0] = upper_read(&fe_byte);
    verdict[1] = upper_read(&ff_byte);
    /* Exercise the current TU as well as upper_read's separately linked TU. */
    verdict[2] = fe_byte;
    verdict[3] = ff_byte;
    high_code_link_done();
}
