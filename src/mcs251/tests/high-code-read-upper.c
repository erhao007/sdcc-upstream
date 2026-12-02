#include <stdint.h>
/* Linked into FF while the caller also reads FF constants from FE. */
uint8_t upper_read(const volatile uint8_t __code *p) { return *p; }
