/* CODE and XDATA are separate at the same low logical address. */
#include <stdint.h>

const volatile uint8_t __code __at(0x011020) code_byte = 0x3C;
volatile uint8_t __xdata __at(0x011020) data_byte;
volatile uint8_t __xdata __at(0xF800) verdict[2];

uint8_t upper_read(const volatile uint8_t __code *p);
void high_code_link_done(void) { for (;;) verdict[0] = verdict[0]; }

void main(void)
{
    data_byte = 0xA5;
    verdict[0] = upper_read(&code_byte);
    verdict[1] = data_byte;
    high_code_link_done();
}
