/* APP-03/E4: physical Flash reads are linear across FE/FF, including XINIT. */
#include <stdint.h>
#include <string.h>

const volatile uint8_t __code __at(0xFE8000) low_bytes[4] = {0x53,0x54,0x43,0x32};
const volatile uint8_t __code __at(0xFF8000) high_bytes[4] = {0x91,0x27,0xB4,0x6D};
const volatile uint8_t __code __at(0xFEFFFE) crossing[4] = {0x11,0x22,0x33,0x44};
const volatile uint16_t __code __at(0xFF8100) high_word = 0xA1B2u;
const volatile uint32_t __code __at(0xFE8100) low_dword = 0x89ABCDEFUL;
const volatile uint8_t __code __at(0xFF1020) same_offset_code = 0x3Cu;
struct Fields { unsigned int a:3; unsigned int b:5; unsigned int c:8; };
const volatile struct Fields __code __at(0xFF8200) fields = {5u,17u,0xA6u};

volatile uint32_t __xdata initialized = 0x12345678UL;
volatile uint8_t __xdata __at(0x011020) same_offset_data;
volatile uint8_t __xdata __at(0x000B00) edata_probe;
volatile uint8_t __xdata __at(0xF800) verdict[8];
static uint16_t checks, failure;
static uint8_t __xdata copied[4];
#define CHECK(x) do { checks++; if (!(x) && !failure) failure=__LINE__; } while (0)

uint8_t upper_read(const volatile uint8_t __code *p);
uint8_t code_byte(const volatile uint8_t __code *p) { return *p; }
uint16_t code_word(const volatile uint16_t __code *p) { return *p; }
uint32_t code_dword(const volatile uint32_t __code *p) { return *p; }
uint8_t mapped_byte(const volatile uint8_t __xdata *p) { return *p; }
uint8_t generic_byte(const volatile uint8_t *p) { return *p; }
void high_code_done(void) { for (;;) verdict[0]=verdict[0]; }

void main(void)
{
    uint8_t i;
    const volatile uint8_t __code *p;
    CHECK(initialized==0x12345678UL);
    same_offset_data=0xA5u; edata_probe=0x6Bu;
    CHECK(code_byte(low_bytes)==0x53u);
    CHECK(code_byte(high_bytes)==0x91u);
    CHECK(upper_read(low_bytes+3)==0x32u);
    CHECK(upper_read(high_bytes+3)==0x6Du);
    CHECK(code_word(&high_word)==0xA1B2u);
    CHECK(code_dword(&low_dword)==0x89ABCDEFUL);
    CHECK((uint16_t)code_dword(&low_dword)==0xCDEFu);
    CHECK(fields.a==5u); CHECK(fields.b==17u); CHECK(fields.c==0xA6u);
    p=crossing;
    CHECK(*p++==0x11u); CHECK(*p++==0x22u); CHECK(*p++==0x33u); CHECK(*p==0x44u);
    CHECK((uint32_t)p==0xFF0001UL);
    CHECK(mapped_byte((const volatile uint8_t __xdata *)low_bytes)==0x53u);
    CHECK(mapped_byte((const volatile uint8_t __xdata *)high_bytes)==0x91u);
    CHECK(generic_byte((const volatile uint8_t *)low_bytes)==0x53u);
    CHECK(generic_byte((const volatile uint8_t *)high_bytes)==0x91u);
    memcpy(copied,(const void *)high_bytes,4u);
    CHECK(copied[0]==0x91u); CHECK(copied[1]==0x27u);
    CHECK(copied[2]==0xB4u); CHECK(copied[3]==0x6Du);
    CHECK(code_byte(&same_offset_code)==0x3Cu);
    CHECK(same_offset_data==0xA5u);
    CHECK(edata_probe==0x6Bu);
    for (i=0u;i<4u;i++) CHECK(mapped_byte((const volatile uint8_t __xdata *)(crossing+i))==(uint8_t)(0x11u*(i+1u)));
    verdict[0]='H';verdict[1]='C';verdict[2]=(uint8_t)checks;verdict[3]=checks>>8;
    verdict[4]=(uint8_t)failure;verdict[5]=failure>>8;verdict[6]=0xA5u;verdict[7]=0x5Au;
    high_code_done();
}
