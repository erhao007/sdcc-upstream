/*-------------------------------------------------------------------------
   stc32g12k128.h - Register Declarations for STC32G12K128 (MCS-251 core)

   Written for the SDCC mcs251 backend.  Based on public STC32G documentation
   (STC32G12K128 data sheet, available at stcmicro.com) and the Intel
   8XC251SB User's Manual.  This is a community-written header, not derived
   from any proprietary compiler's header file.

   SFR addresses are STC32G12K128-specific; they differ from STC89/12 because
   STC32G uses the MCS-251 core and a different SFR map.  Covers: GPIO P0-P7
   (with mode registers), Timer 0-4, UART1-4, SPI, I2C, ADC, PCA, interrupts,
   watchdog (WDT_CONTR) and IAP/EEPROM (IAP_DATA/ADDRH/ADDRL/CMD/TRIG/CONTR).
   Extended peripherals live in xdata space at EAXFR_BASE (0x7E0000) and
   require P_SW2 |= P_SW2_EAXFR before access.

   Copyright (c) 2026 zhangerhao <251819788@qq.com>

   This library is free software; you can redistribute it and/or modify it
   under the terms of the GNU General Public License as published by the
   Free Software Foundation; either version 2, or (at your option) any
   later version.

   As a special exception, if you link this library with other files, some
   of which are compiled with SDCC, to produce an executable, this library
   does not by itself cause the resulting executable to be covered by the
   GNU General Public License. This exception does not however invalidate
   any other reasons why the executable file might be covered by the GNU
   General Public License.
-------------------------------------------------------------------------*/

#ifndef __STC32G12K128_H__
#define __STC32G12K128_H__

/* SFR address contract: single source of truth for registers that have
 * historically been placed at the wrong address.  The __sfr __at()
 * declarations below reference these macros, and fw-header-contract.c
 * verifies the macros match the STC32G data sheet via #if / #error.
 * Keep this list limited to registers that have had address bugs or
 * are safety-critical (IAP, interrupts, SPI pin routing). */
#define STC_SFR_ADDR_WDT_CONTR  0xC1
#define STC_SFR_ADDR_IAP_CONTR  0xC7
#define STC_SFR_ADDR_IE2        0xAF
#define STC_SFR_ADDR_SADDR      0xA9
#define STC_SFR_ADDR_ADC_CONTR  0xBC
#define STC_SFR_ADDR_ADCCFG     0xDE
#define STC_SFR_ADDR_SPCTL      0xCE
#define STC_SFR_ADDR_CANICR     0xF1
#define STC_SFR_ADDR_USBCON     0xF4
#define STC_SFR_ADDR_SPH        0x85

/* MCS-251 core SFRs (present on all 251 variants) */
__sfr __at (0x80) P0;
__sfr __at (0x81) SP;       /* legacy 8-bit stack pointer (unused on 251; SPX is active) */
__sfr __at (0x82) DPL;
__sfr __at (0x83) DPH;
__sfr __at (0x84) DPXL;     /* DPX bits 16-23; reset value 0x00 on STC32G */
__sfr __at (STC_SFR_ADDR_SPH) SPH;  /* legacy SP high byte */
__sfr __at (0x87) PCON;
__sfr __at (0x88) TCON;
__sfr __at (0x89) TMOD;
__sfr __at (0x8A) TL0;
__sfr __at (0x8B) TL1;
__sfr __at (0x8C) TH0;
__sfr __at (0x8D) TH1;
__sfr __at (0x8E) AUXR;     /* STC auxiliary register */
__sfr __at (0x8F) INTCLKO;  /* interrupt clock output */
__sfr __at (0x90) P1;
__sfr __at (0x91) P1M1;
__sfr __at (0x92) P1M0;
__sfr __at (0x93) P0M1;
__sfr __at (0x94) P0M0;
__sfr __at (0x95) P2M1;
__sfr __at (0x96) P2M0;
__sfr __at (0x97) AUXR2;    /* STC auxiliary register 2 (Timer2 control bits) */
__sfr __at (0x98) SCON;     /* UART1 control */
__sfr __at (0x99) SBUF;     /* UART1 data buffer */
__sfr __at (0xA0) P2;
__sfr __at (0xA1) BUS_SPEED;/* external memory bus speed (for parallel bus) */
__sfr __at (0xA2) P_SW1;    /* peripheral switch 1 (UART/SPI pin mapping) */
__sfr __at (0xAA) WKTCL;    /* wake-up timer low byte (power-down wake) */
__sfr __at (0xAB) WKTCH;    /* wake-up timer high byte + enable */
__sfr __at (0xAE) TA;       /* timed-access key (write 0x55,0xAA to unlock) */
__sfr __at (0xA8) IE;       /* interrupt enable */
__sfr __at (STC_SFR_ADDR_SADDR) SADDR;    /* UART1 slave-address (multiprocessor comms) */
__sfr __at (STC_SFR_ADDR_IE2) IE2;      /* interrupt enable 2 (SPI/UART2/Timer2-4/USB) */
__sfr __at (0xB0) P3;
__sfr __at (0xB1) P3M1;
__sfr __at (0xB2) P3M0;
__sfr __at (0xB3) P4M1;
__sfr __at (0xB4) P4M0;
__sfr __at (0xB5) IP2;      /* interrupt priority 2 (SPI/UART2/ext-int4) */
__sfr __at (0xB6) IP2H;     /* interrupt priority 2 high byte */
__sfr __at (0xB7) IPH0;     /* interrupt priority high (alias: IPH) */
__sfr __at (0xB7) IPH;      /* official STC name for IPH0 */
__sfr __at (0xB8) IPL0;     /* interrupt priority low (IP) */
__sfr __at (0xB8) IP;       /* official STC name for IPL0 */
__sfr __at (0xB9) SADEN;    /* UART1 slave-address mask (multiprocessor comms) */
__sfr __at (0xBA) P_SW2;    /* peripheral switch 2 (EAXFR bit enables xdata SFR access) */
__sfr __at (0xBB) P_SW3;    /* peripheral switch 3 (CAN pin mapping) */
__sfr __at (0xC0) P4;
/* Watchdog timer and IAP (In-Application Programming / EEPROM) registers.
   These occupy the traditional SFR block 0xC1-0xC7 that STC has used
   consistently since the STC89/STC12/STC15 families; STC32G12K128 keeps
   the same addresses.  EEPROM access is performed entirely through IAP:
   load IAP_ADDRH/IAP_ADDRL + IAP_CMD, then write 0x5A followed by 0xA5
   to IAP_TRIG to launch the command.  See STC32G data sheet chapter
   "EEPROM/IAP" for the command encoding and timing-control bit field. */
__sfr __at (STC_SFR_ADDR_WDT_CONTR) WDT_CONTR;  /* watchdog control (enable, prescaler, idle-count) */
__sfr __at (0xC2) IAP_DATA;   /* IAP data (read/write byte) */
__sfr __at (0xC3) IAP_ADDRH;  /* IAP address high byte */
__sfr __at (0xC4) IAP_ADDRL;  /* IAP address low byte */
__sfr __at (0xC5) IAP_CMD;    /* IAP command: 0=idle, 1=read, 2=write, 3=erase */
__sfr __at (0xC6) IAP_TRIG;   /* IAP trigger: write 0x5A then 0xA5 to execute */
__sfr __at (STC_SFR_ADDR_IAP_CONTR) IAP_CONTR;  /* IAP control (IAPEN enable, SWBS, SWRST, wait time) */
__sfr __at (0xC8) P5;
__sfr __at (0xC9) P5M1;
__sfr __at (0xCA) P5M0;
__sfr __at (0xCB) P6M1;
__sfr __at (0xCC) P6M0;
__sfr __at (0xDF) IP3;      /* interrupt priority 3 (UART3/4) */
__sfr __at (0xD0) PSW;      /* 251 PSW (CY/AC/F0/RS1/RS0/OV/F1/P) */
__sfr __at (0xD1) PSW1;     /* 251 PSW1 (bit7=N, bit6=Z, ...) */
__sfr __at (0xD8) CCON;     /* PCA control (251 bit-addressable) */
__sfr __at (0xDC) USBCLK;   /* USB clock control */
__sfr __at (0xE0) ACC;      /* 8051 accumulator (compiler-reserved on mcs251) */
__sfr __at (0xE1) P7M1;
__sfr __at (0xE2) P7M0;
__sfr __at (0xE3) DPS;      /* data-pointer select (0=DPTR0, 1=DPTR1) */
__sfr __at (0xE4) DPL1;     /* second DPTR low byte */
__sfr __at (0xE5) DPH1;     /* second DPTR high byte */
__sfr __at (0xE8) P6;
__sfr __at (0xE9) WTST;     /* wait-state control (0 = fastest XRAM access) */
__sfr __at (0xEA) CKCON;    /* clock control (high-speed XRAM/SFR access) */
__sfr __at (0xEB) MXAX;     /* extended address MUX (mcs51 legacy pdata paging) */
__sfr __at (0xEC) USBDAT;   /* USB endpoint data buffer (USB peripheral) */
__sfr __at (0xED) DMAIR;    /* DMA interrupt flag register */
__sfr __at (0xEE) IP3H;     /* interrupt priority 3 high byte */
__sfr __at (0xEF) AUXINTIF; /* auxiliary interrupt flag (INT2/INT3/INT4/COMPCA) */
__sfr __at (0xF0) B;        /* 8051 B register (mul/div second operand) */
__sfr __at (STC_SFR_ADDR_CANICR) CANICR;   /* CAN interrupt control (CANIE/CANIF/CAN2IE/CAN2IF + priority) */
__sfr __at (STC_SFR_ADDR_USBCON) USBCON;   /* USB control register */
__sfr __at (0xF8) P7;
__sfr __at (0xFC) USBADR;   /* USB endpoint address register */
__sfr __at (0xFF) RSTCFG;   /* reset configuration (ENCLKLVL, BOOT/ISP options) */

/* -------------------------------------------------------------------------
   STC32G12K128 peripheral SFR map.

   STC32G12K128 keeps the 8051 traditional SFR block (0x80-0xFF) for the
   commonly used peripherals (ADC, SPI, UART2/3/4, Timer2/3/4, comparator,
   extra IAP fields).  These are accessed with direct addressing just like
   P0/TCON/SCON above, NOT through the extended SFR window.

   The extended SFR area (0x7E0000+, "EAXFR space") holds the newer
   peripherals and pin-configuration registers: I2C, timer pre-scalers,
   clock control, GPIO pull-up / drive-strength / slew-rate, advanced
   PWM (PWMA/PWMB), DMA, CAN.  Accessing any of these requires setting
   P_SW2.EAXFR (P_SW2 |= P_SW2_EAXFR) first.
   ------------------------------------------------------------------------- */

/* --- ADC (12-bit, traditional SFR) -------------------------------------- */
__sfr __at (STC_SFR_ADDR_ADC_CONTR) ADC_CONTR;  /* ADC control: ADC_POWER/START/FLAG/EPWMT + chan */
__sfr __at (0xBD) ADC_RES;    /* ADC result high byte (or low, per RESFMT) */
__sfr __at (0xBE) ADC_RESL;   /* ADC result low byte */
__sfr __at (STC_SFR_ADDR_ADCCFG) ADCCFG;     /* ADC config: SPEED[3:0] clock, RESFMT(bit5 align) */

#define ADC_CONTR_ADC_POWER 0x80   /* bit 7: ADC power on */
#define ADC_CONTR_ADC_START 0x40   /* bit 6: start a conversion */
#define ADC_CONTR_ADC_FLAG  0x20   /* bit 5: conversion-complete flag */
#define ADC_CONTR_ADC_EPWMT 0x10   /* bit 4: PWM-trigger conversion enable */
#define ADC_CONTR_ADC_CHS   0x0F   /* bits [3:0]: analogue channel select */

#define ADCCFG_RESFMT       0x20   /* bit 5: 0=left-justified, 1=right-justified */
#define ADCCFG_SPEED_MASK   0x0F   /* bits [3:0]: ADC clock = SYSclk / 2 / (SPEED+1)
                                    * (0 = SYSclk/2, 1 = SYSclk/4, ... 15 = SYSclk/32) */

/* ADC interrupt enable lives in the standard IE register (bit 5). */
#define IE_EADC             0x20   /* IE.5: ADC interrupt enable (8051 standard) */

#define ADC_VECTOR          5      /* ADC interrupt vector */

/* --- SPI (traditional SFR) ---------------------------------------------- */
__sfr __at (0xCD) SPSTAT;     /* SPI status */
__sfr __at (STC_SFR_ADDR_SPCTL) SPCTL;      /* SPI control */
__sfr __at (0xCF) SPDAT;      /* SPI data */

#define SPSTAT_SPIF 0x80       /* bit 7: SPI transfer-complete flag */
#define SPSTAT_WCOL 0x40       /* bit 6: write-collision flag */
#define SPCTL_SSIG  0x80       /* bit 7: SS ignore (master drives /SS in SW) */
#define SPCTL_SPEN  0x40       /* bit 6: SPI enable */
#define SPCTL_DORD  0x20       /* bit 5: data order (0=MSB first) */
#define SPCTL_MSTR  0x10       /* bit 4: master mode */
#define SPCTL_CPOL  0x08       /* bit 3: clock polarity */
#define SPCTL_CPHA  0x04       /* bit 2: clock phase */
#define SPCTL_SPR_MASK 0x03    /* bits [1:0]: clock prescaler */
#define SPCTL_SPR_4    0x00    /* SPI input clock /4   (SPR=00) */
#define SPCTL_SPR_8    0x01    /* SPI input clock /8   (SPR=01) */
#define SPCTL_SPR_16   0x02    /* SPI input clock /16  (SPR=10) */
#define SPCTL_SPR_2    0x03    /* SPI input clock /2   (SPR=11) */
/* Per STC32G datasheet SPCTL (p916). NB: SPR=11 yields /2 (not /32); verify
 * on silicon if a /2 SCLK is unexpected for your application. */

/* --- UART2/3/4 (traditional SFR) ---------------------------------------- */
__sfr __at (0x9A) S2CON;      /* UART2 control */
__sfr __at (0x9B) S2BUF;      /* UART2 data buffer */
__sfr __at (0xAC) S3CON;      /* UART3 control */
__sfr __at (0xAD) S3BUF;      /* UART3 data buffer */
__sfr __at (0xFD) S4CON;      /* UART4 control */
__sfr __at (0xFE) S4BUF;      /* UART4 data buffer */

#define S2CON_S2TI  0x02       /* bit 1: UART2 transmit interrupt flag */
#define S2CON_S2RI  0x01       /* bit 0: UART2 receive interrupt flag */
#define S2CON_S2SM0 0x80       /* bit 7: mode bit 0 */
#define S2CON_S2SM1 0x40       /* bit 6: mode bit 1 */
#define S2CON_S2REN 0x10       /* bit 4: receive enable */

/* --- Timer 2/3/4 (traditional SFR) -------------------------------------- */
/* Timer2 shares the AUXR2 control bit layout of Timer0/1; Timer3/4 are
   governed by the combined T4T3M register. */
__sfr __at (0xD6) T2H;        /* Timer2 high byte */
__sfr __at (0xD7) T2L;        /* Timer2 low byte */
__sfr __at (0xD2) T4H;        /* Timer4 high byte */
__sfr __at (0xD3) T4L;        /* Timer4 low byte */
__sfr __at (0xD4) T3H;        /* Timer3 high byte */
__sfr __at (0xD5) T3L;        /* Timer3 low byte */
__sfr __at (0xDD) T4T3M;      /* Timer4/3 mode: T4R/T4_CT/T4x12/T4CLKO/T3R/... */

#define T4T3M_T4R     0x80     /* bit 7: Timer4 run */
#define T4T3M_T4_CT   0x40     /* bit 6: Timer4 counter mode */
#define T4T3M_T4x12   0x20     /* bit 5: Timer4 1T mode */
#define T4T3M_T4CLKO  0x10     /* bit 4: Timer4 clock output */
#define T4T3M_T3R     0x08     /* bit 3: Timer3 run */
#define T4T3M_T3_CT   0x04     /* bit 2: Timer3 counter mode */
#define T4T3M_T3x12   0x02     /* bit 1: Timer3 1T mode */
#define T4T3M_T3CLKO  0x01     /* bit 0: Timer3 clock output */

/* --- Comparator (traditional SFR) --------------------------------------- */
__sfr __at (0xE6) CMPCR1;     /* comparator control 1 */
__sfr __at (0xE7) CMPCR2;     /* comparator control 2 */

#define CMPCR1_CMPEN  0x80     /* bit 7: comparator enable */
#define CMPCR1_CMPIF  0x40     /* bit 6: comparator interrupt flag */
#define CMPCR1_PIE    0x20     /* bit 5: positive-edge interrupt enable */
#define CMPCR1_NIE    0x10     /* bit 4: negative-edge interrupt enable */
#define CMPCR1_CMPOE  0x02     /* bit 1: comparator output enable */

/* --- Extra IAP fields (traditional SFR) --------------------------------- */
__sfr __at (0xF5) IAP_TPS;    /* IAP wait-time (must match SYSclk per data sheet) */
__sfr __at (0xF6) IAP_ADDRE;  /* IAP address extended (bits 16-23 for >64 KiB) */

/* -------------------------------------------------------------------------
   Extended SFR area (0x7E0000+).  Set P_SW2 |= P_SW2_EAXFR before access.
   ------------------------------------------------------------------------- */
#define EAXFR_BASE 0x7e0000

/* Timer pre-scalers (extended SFR) */
__xdata __at (EAXFR_BASE + 0xfea0) volatile unsigned char TM0PS;
__xdata __at (EAXFR_BASE + 0xfea1) volatile unsigned char TM1PS;
__xdata __at (EAXFR_BASE + 0xfea2) volatile unsigned char TM2PS;
__xdata __at (EAXFR_BASE + 0xfea3) volatile unsigned char TM3PS;
__xdata __at (EAXFR_BASE + 0xfea4) volatile unsigned char TM4PS;

/* ADC internal timing (extended SFR).  Program ADCTIM before enabling
   ADC_POWER; the data-sheet reset value 0x3F works for the common
   22-30 MHz clock range. */
__xdata __at (EAXFR_BASE + 0xfea8) volatile unsigned char ADCTIM;

/* I2C (extended SFR).  Address layout verified against the STC32G data
 * sheet and COMM/STC32G.H: 9 registers at 0x7EFE80-0x7EFE88. */
__xdata __at (EAXFR_BASE + 0xfe80) volatile unsigned char I2CCFG;   /* config (ENI2C, MSSL) */
__xdata __at (EAXFR_BASE + 0xfe81) volatile unsigned char I2CMSCR;  /* master control */
__xdata __at (EAXFR_BASE + 0xfe82) volatile unsigned char I2CMSST;  /* master status */
__xdata __at (EAXFR_BASE + 0xfe83) volatile unsigned char I2CSLCR;  /* slave control */
__xdata __at (EAXFR_BASE + 0xfe84) volatile unsigned char I2CSLST;  /* slave status */
__xdata __at (EAXFR_BASE + 0xfe85) volatile unsigned char I2CSLADR; /* slave address */
__xdata __at (EAXFR_BASE + 0xfe86) volatile unsigned char I2CTXD;   /* transmit data */
__xdata __at (EAXFR_BASE + 0xfe87) volatile unsigned char I2CRXD;   /* receive data */
__xdata __at (EAXFR_BASE + 0xfe88) volatile unsigned char I2CMSAUX; /* master auxiliary */
#define I2CCFG_ENI2C    0x80   /* bit 7: I2C enable */
#define I2CCFG_MSSL     0x40   /* bit 6: master (1) / slave (0) */

/* -------------------------------------------------------------------------
   Advanced PWM (PWMA / PWMB), extended SFR.
   STC32G12K128 has two groups of advanced PWM modelled on the STM32
   general-purpose timer: each has a 16-bit counter, four capture/
   compare channels, complementary outputs with dead-time and break
   input, and an interrupt/DMA request line.  PWMA owns channels 1-4,
   PWMB owns channels 5-8.  All registers are in the EAXFR space and
   require P_SW2 |= P_SW2_EAXFR before access.

   The naming follows the STC data sheet (PWMA_CR1, PWMA_CCMR1, ...) so
   code written against the STC manual compiles unchanged.  Register
   layout mirrors the STM32 TIM peripheral: CR1/CR2/SMCR are the
   counter controls, CCMR/CCER configure each channel, CCR holds the
   compare value, BKR/DTR/OISR gate the outputs and dead-time.
   ------------------------------------------------------------------------- */

/* PWMA — async-access window (used when the CPU runs faster than the
 * PWM clock; writes to PWMA_* go through this CFG/ADR/DAT triplet). */
__xdata __at (EAXFR_BASE + 0xfeb0) volatile unsigned char PWMA_ETRPS;  /* external trigger prescaler */
__xdata __at (EAXFR_BASE + 0xfeb1) volatile unsigned char PWMA_ENO;    /* output enable per channel */
__xdata __at (EAXFR_BASE + 0xfeb2) volatile unsigned char PWMA_PS;     /* pin select (PWMx_Pxx routing) */
__xdata __at (EAXFR_BASE + 0xfeb3) volatile unsigned char PWMA_IOAUX;  /* auxiliary IO control */

/* PWMA core counter + control registers (STM32-TIM-style layout). */
__xdata __at (EAXFR_BASE + 0xfec0) volatile unsigned char PWMA_CR1;    /* control 1 (enable, edge, ARPE) */
__xdata __at (EAXFR_BASE + 0xfec1) volatile unsigned char PWMA_CR2;    /* control 2 (update source) */
__xdata __at (EAXFR_BASE + 0xfec2) volatile unsigned char PWMA_SMCR;   /* slave mode control */
__xdata __at (EAXFR_BASE + 0xfec3) volatile unsigned char PWMA_ETR;    /* external trigger config */
__xdata __at (EAXFR_BASE + 0xfec4) volatile unsigned char PWMA_IER;    /* interrupt enable */
__xdata __at (EAXFR_BASE + 0xfec5) volatile unsigned char PWMA_SR1;    /* status 1 (CC1IF..CC4IF, UIF) */
__xdata __at (EAXFR_BASE + 0xfec6) volatile unsigned char PWMA_SR2;    /* status 2 (COMIF, BIF) */
__xdata __at (EAXFR_BASE + 0xfec7) volatile unsigned char PWMA_EGR;    /* event generation */
__xdata __at (EAXFR_BASE + 0xfec8) volatile unsigned char PWMA_CCMR1;  /* ch1 capture/compare mode */
__xdata __at (EAXFR_BASE + 0xfec9) volatile unsigned char PWMA_CCMR2;  /* ch2 */
__xdata __at (EAXFR_BASE + 0xfeca) volatile unsigned char PWMA_CCMR3;  /* ch3 */
__xdata __at (EAXFR_BASE + 0xfecb) volatile unsigned char PWMA_CCMR4;  /* ch4 */
__xdata __at (EAXFR_BASE + 0xfecc) volatile unsigned char PWMA_CCER1;  /* ch1-2 enable/polarity */
__xdata __at (EAXFR_BASE + 0xfecd) volatile unsigned char PWMA_CCER2;  /* ch3-4 enable/polarity */
__xdata __at (EAXFR_BASE + 0xfece) volatile unsigned char PWMA_CNTRH;  /* counter high byte */
__xdata __at (EAXFR_BASE + 0xfecf) volatile unsigned char PWMA_CNTRL;  /* counter low byte */
__xdata __at (EAXFR_BASE + 0xfed0) volatile unsigned char PWMA_PSCRH;  /* prescaler high byte */
__xdata __at (EAXFR_BASE + 0xfed1) volatile unsigned char PWMA_PSCRL;  /* prescaler low byte */
__xdata __at (EAXFR_BASE + 0xfed2) volatile unsigned char PWMA_ARRH;   /* auto-reload high (period) */
__xdata __at (EAXFR_BASE + 0xfed3) volatile unsigned char PWMA_ARRL;   /* auto-reload low */
__xdata __at (EAXFR_BASE + 0xfed4) volatile unsigned char PWMA_RCR;    /* repetition counter */
__xdata __at (EAXFR_BASE + 0xfed5) volatile unsigned char PWMA_CCR1H;  /* ch1 compare high (duty) */
__xdata __at (EAXFR_BASE + 0xfed6) volatile unsigned char PWMA_CCR1L;  /* ch1 compare low */
__xdata __at (EAXFR_BASE + 0xfed7) volatile unsigned char PWMA_CCR2H;  /* ch2 */
__xdata __at (EAXFR_BASE + 0xfed8) volatile unsigned char PWMA_CCR2L;
__xdata __at (EAXFR_BASE + 0xfed9) volatile unsigned char PWMA_CCR3H;  /* ch3 */
__xdata __at (EAXFR_BASE + 0xfeda) volatile unsigned char PWMA_CCR3L;
__xdata __at (EAXFR_BASE + 0xfedb) volatile unsigned char PWMA_CCR4H;  /* ch4 */
__xdata __at (EAXFR_BASE + 0xfedc) volatile unsigned char PWMA_CCR4L;
__xdata __at (EAXFR_BASE + 0xfedd) volatile unsigned char PWMA_BKR;    /* break input + main output enable */
__xdata __at (EAXFR_BASE + 0xfede) volatile unsigned char PWMA_DTR;    /* dead-time generator */
__xdata __at (EAXFR_BASE + 0xfedf) volatile unsigned char PWMA_OISR;   /* idle-state output */

/* PWMA async-access window (for CPU-faster-than-PWM-clock configs). */
__xdata __at (EAXFR_BASE + 0xfbf0) volatile unsigned char PWMA_CFG;
__xdata __at (EAXFR_BASE + 0xfbf1) volatile unsigned char PWMA_ADR;
__xdata __at (EAXFR_BASE + 0xfbf2) volatile unsigned char PWMA_DAT;

/* PWMB — same layout as PWMA, owns channels 5-8. */
__xdata __at (EAXFR_BASE + 0xfeb4) volatile unsigned char PWMB_ETRPS;
__xdata __at (EAXFR_BASE + 0xfeb5) volatile unsigned char PWMB_ENO;
__xdata __at (EAXFR_BASE + 0xfeb6) volatile unsigned char PWMB_PS;
__xdata __at (EAXFR_BASE + 0xfeb7) volatile unsigned char PWMB_IOAUX;
__xdata __at (EAXFR_BASE + 0xfee0) volatile unsigned char PWMB_CR1;
__xdata __at (EAXFR_BASE + 0xfee1) volatile unsigned char PWMB_CR2;
__xdata __at (EAXFR_BASE + 0xfee2) volatile unsigned char PWMB_SMCR;
__xdata __at (EAXFR_BASE + 0xfee3) volatile unsigned char PWMB_ETR;
__xdata __at (EAXFR_BASE + 0xfee4) volatile unsigned char PWMB_IER;
__xdata __at (EAXFR_BASE + 0xfee5) volatile unsigned char PWMB_SR1;
__xdata __at (EAXFR_BASE + 0xfee6) volatile unsigned char PWMB_SR2;
__xdata __at (EAXFR_BASE + 0xfee7) volatile unsigned char PWMB_EGR;
__xdata __at (EAXFR_BASE + 0xfee8) volatile unsigned char PWMB_CCMR1;
__xdata __at (EAXFR_BASE + 0xfee9) volatile unsigned char PWMB_CCMR2;
__xdata __at (EAXFR_BASE + 0xfeea) volatile unsigned char PWMB_CCMR3;
__xdata __at (EAXFR_BASE + 0xfeeb) volatile unsigned char PWMB_CCMR4;
__xdata __at (EAXFR_BASE + 0xfeec) volatile unsigned char PWMB_CCER1;
__xdata __at (EAXFR_BASE + 0xfeed) volatile unsigned char PWMB_CCER2;
__xdata __at (EAXFR_BASE + 0xfeee) volatile unsigned char PWMB_CNTRH;
__xdata __at (EAXFR_BASE + 0xfeef) volatile unsigned char PWMB_CNTRL;
__xdata __at (EAXFR_BASE + 0xfef0) volatile unsigned char PWMB_PSCRH;
__xdata __at (EAXFR_BASE + 0xfef1) volatile unsigned char PWMB_PSCRL;
__xdata __at (EAXFR_BASE + 0xfef2) volatile unsigned char PWMB_ARRH;
__xdata __at (EAXFR_BASE + 0xfef3) volatile unsigned char PWMB_ARRL;
__xdata __at (EAXFR_BASE + 0xfef4) volatile unsigned char PWMB_RCR;
__xdata __at (EAXFR_BASE + 0xfef5) volatile unsigned char PWMB_CCR5H;
__xdata __at (EAXFR_BASE + 0xfef6) volatile unsigned char PWMB_CCR5L;
__xdata __at (EAXFR_BASE + 0xfef7) volatile unsigned char PWMB_CCR6H;
__xdata __at (EAXFR_BASE + 0xfef8) volatile unsigned char PWMB_CCR6L;
__xdata __at (EAXFR_BASE + 0xfef9) volatile unsigned char PWMB_CCR7H;
__xdata __at (EAXFR_BASE + 0xfefa) volatile unsigned char PWMB_CCR7L;
__xdata __at (EAXFR_BASE + 0xfefb) volatile unsigned char PWMB_CCR8H;
__xdata __at (EAXFR_BASE + 0xfefc) volatile unsigned char PWMB_CCR8L;
__xdata __at (EAXFR_BASE + 0xfefd) volatile unsigned char PWMB_BKR;
__xdata __at (EAXFR_BASE + 0xfefe) volatile unsigned char PWMB_DTR;
__xdata __at (EAXFR_BASE + 0xfeff) volatile unsigned char PWMB_OISR;
__xdata __at (EAXFR_BASE + 0xfbf4) volatile unsigned char PWMB_CFG;
__xdata __at (EAXFR_BASE + 0xfbf5) volatile unsigned char PWMB_ADR;
__xdata __at (EAXFR_BASE + 0xfbf6) volatile unsigned char PWMB_DAT;

/* CAN (extended SFR).  STC32G12K128 has 1 or 2 CAN controllers (CAN1,
 * optionally CAN2).  All CAN register access is indirect through a
 * two-byte window: write the register index to CANAR, then read or
 * write CANDR.  Enable/order the controllers via AUXR2 bits (CANEN,
 * CAN2EN, CANSEL) and route pins via P_SW1 (CAN_S0/S1) and P_SW3. */
__xdata __at (EAXFR_BASE + 0xfebb) volatile unsigned char CANAR;  /* CAN register address (index) */
__xdata __at (EAXFR_BASE + 0xfebc) volatile unsigned char CANDR;  /* CAN register data */

/* CAN interrupt-control register (traditional SFR 0xF1, declared above
 * as CANICR).  Bit layout (verified against COMM/STC32G.H + data sheet
 * table 16.7 — deepseek review caught that PCANL was on the wrong bit):
 *   bit 0 PCANL  = CAN1 priority low
 *   bit 1 CANIE  = CAN1 interrupt enable
 *   bit 2 CANIF  = CAN1 interrupt flag (hardware set, software clear)
 *   bit 3 PCANH  = CAN1 priority high
 *   bit 4 PCAN2L = CAN2 priority low
 *   bit 5 CAN2IE = CAN2 interrupt enable
 *   bit 6 CAN2IF = CAN2 interrupt flag
 *   bit 7 PCAN2H = CAN2 priority high
 * Each CAN controller's priority is the 2-bit value {PxCANH:PxCANL}. */
#define CANICR_PCANL   0x01   /* bit 0: CAN1 priority low */
#define CANICR_CANIE   0x02   /* bit 1: CAN1 interrupt enable */
#define CANICR_CANIF   0x04   /* bit 2: CAN1 interrupt flag */
#define CANICR_PCANH   0x08   /* bit 3: CAN1 priority high */
#define CANICR_PCAN2L  0x10   /* bit 4: CAN2 priority low */
#define CANICR_CAN2IE  0x20   /* bit 5: CAN2 interrupt enable */
#define CANICR_CAN2IF  0x40   /* bit 6: CAN2 interrupt flag */
#define CANICR_PCAN2H  0x80   /* bit 7: CAN2 priority high */

/* CAN controller enable / select (AUXR2 bits). */
#define AUXR2_CANEN    0x02   /* AUXR2 bit 1: CAN1 enable */
#define AUXR2_CAN2EN   0x04   /* AUXR2 bit 2: CAN2 enable */
#define AUXR2_CANSEL   0x08   /* AUXR2 bit 3: CAN register target (0=CAN1, 1=CAN2) */

/* CAN pin routing (P_SW1 for CAN1, P_SW3 for CAN2). */
#define P_SW1_CAN_S0   0x10   /* P_SW1 bit 4: CAN1 pin select bit 0 */
#define P_SW1_CAN_S1   0x20   /* P_SW1 bit 5: CAN1 pin select bit 1 */

#define CAN_VECTOR     19     /* CAN1 interrupt vector */

/* DMA (extended SFR).  Each DMA channel has a standard register set:
 * CFG (config), CR (control), STA (status), AMT (transfer amount),
 * DONE (bytes done), TXAH/TXAL (tx address), RXAH/RXAL (rx address,
 * bidirectional channels only), plus AMTH/DONEH high-byte extensions.
 * Channels: M2M (memory-to-memory), ADC, SPI, LCM, UR1T..UR4T (UART
 * 1-4 transmit), UR1R..UR4R (receive), I2CT/I2CR (I2C tx/rx),
 * I2ST/I2SR (I2S tx/rx), ARB (priority arbiter).
 * All accesses require P_SW2 |= P_SW2_EAXFR. */
__xdata __at (EAXFR_BASE + 0xfa00) volatile unsigned char DMA_M2M_CFG;
__xdata __at (EAXFR_BASE + 0xfa01) volatile unsigned char DMA_M2M_CR;
__xdata __at (EAXFR_BASE + 0xfa02) volatile unsigned char DMA_M2M_STA;
__xdata __at (EAXFR_BASE + 0xfa03) volatile unsigned char DMA_M2M_AMT;
__xdata __at (EAXFR_BASE + 0xfa04) volatile unsigned char DMA_M2M_DONE;
__xdata __at (EAXFR_BASE + 0xfa05) volatile unsigned char DMA_M2M_TXAH;
__xdata __at (EAXFR_BASE + 0xfa06) volatile unsigned char DMA_M2M_TXAL;
__xdata __at (EAXFR_BASE + 0xfa07) volatile unsigned char DMA_M2M_RXAH;
__xdata __at (EAXFR_BASE + 0xfa08) volatile unsigned char DMA_M2M_RXAL;
__xdata __at (EAXFR_BASE + 0xfa10) volatile unsigned char DMA_ADC_CFG;
__xdata __at (EAXFR_BASE + 0xfa11) volatile unsigned char DMA_ADC_CR;
__xdata __at (EAXFR_BASE + 0xfa12) volatile unsigned char DMA_ADC_STA;
__xdata __at (EAXFR_BASE + 0xfa17) volatile unsigned char DMA_ADC_RXAH;
__xdata __at (EAXFR_BASE + 0xfa18) volatile unsigned char DMA_ADC_RXAL;
__xdata __at (EAXFR_BASE + 0xfa19) volatile unsigned char DMA_ADC_CFG2;
__xdata __at (EAXFR_BASE + 0xfa1a) volatile unsigned char DMA_ADC_CHSW0;
__xdata __at (EAXFR_BASE + 0xfa1b) volatile unsigned char DMA_ADC_CHSW1;
__xdata __at (EAXFR_BASE + 0xfa20) volatile unsigned char DMA_SPI_CFG;
__xdata __at (EAXFR_BASE + 0xfa21) volatile unsigned char DMA_SPI_CR;
__xdata __at (EAXFR_BASE + 0xfa22) volatile unsigned char DMA_SPI_STA;
__xdata __at (EAXFR_BASE + 0xfa23) volatile unsigned char DMA_SPI_AMT;
__xdata __at (EAXFR_BASE + 0xfa24) volatile unsigned char DMA_SPI_DONE;
__xdata __at (EAXFR_BASE + 0xfa25) volatile unsigned char DMA_SPI_TXAH;
__xdata __at (EAXFR_BASE + 0xfa26) volatile unsigned char DMA_SPI_TXAL;
__xdata __at (EAXFR_BASE + 0xfa27) volatile unsigned char DMA_SPI_RXAH;
__xdata __at (EAXFR_BASE + 0xfa28) volatile unsigned char DMA_SPI_RXAL;
__xdata __at (EAXFR_BASE + 0xfa29) volatile unsigned char DMA_SPI_CFG2;
__xdata __at (EAXFR_BASE + 0xfa30) volatile unsigned char DMA_UR1T_CFG;
__xdata __at (EAXFR_BASE + 0xfa31) volatile unsigned char DMA_UR1T_CR;
__xdata __at (EAXFR_BASE + 0xfa32) volatile unsigned char DMA_UR1T_STA;
__xdata __at (EAXFR_BASE + 0xfa33) volatile unsigned char DMA_UR1T_AMT;
__xdata __at (EAXFR_BASE + 0xfa34) volatile unsigned char DMA_UR1T_DONE;
__xdata __at (EAXFR_BASE + 0xfa35) volatile unsigned char DMA_UR1T_TXAH;
__xdata __at (EAXFR_BASE + 0xfa36) volatile unsigned char DMA_UR1T_TXAL;
__xdata __at (EAXFR_BASE + 0xfa38) volatile unsigned char DMA_UR1R_CFG;
__xdata __at (EAXFR_BASE + 0xfa39) volatile unsigned char DMA_UR1R_CR;
__xdata __at (EAXFR_BASE + 0xfa3a) volatile unsigned char DMA_UR1R_STA;
__xdata __at (EAXFR_BASE + 0xfa3b) volatile unsigned char DMA_UR1R_AMT;
__xdata __at (EAXFR_BASE + 0xfa3c) volatile unsigned char DMA_UR1R_DONE;
__xdata __at (EAXFR_BASE + 0xfa3d) volatile unsigned char DMA_UR1R_RXAH;
__xdata __at (EAXFR_BASE + 0xfa3e) volatile unsigned char DMA_UR1R_RXAL;
__xdata __at (EAXFR_BASE + 0xfa40) volatile unsigned char DMA_UR2T_CFG;
__xdata __at (EAXFR_BASE + 0xfa41) volatile unsigned char DMA_UR2T_CR;
__xdata __at (EAXFR_BASE + 0xfa42) volatile unsigned char DMA_UR2T_STA;
__xdata __at (EAXFR_BASE + 0xfa43) volatile unsigned char DMA_UR2T_AMT;
__xdata __at (EAXFR_BASE + 0xfa44) volatile unsigned char DMA_UR2T_DONE;
__xdata __at (EAXFR_BASE + 0xfa45) volatile unsigned char DMA_UR2T_TXAH;
__xdata __at (EAXFR_BASE + 0xfa46) volatile unsigned char DMA_UR2T_TXAL;
__xdata __at (EAXFR_BASE + 0xfa48) volatile unsigned char DMA_UR2R_CFG;
__xdata __at (EAXFR_BASE + 0xfa49) volatile unsigned char DMA_UR2R_CR;
__xdata __at (EAXFR_BASE + 0xfa4a) volatile unsigned char DMA_UR2R_STA;
__xdata __at (EAXFR_BASE + 0xfa4b) volatile unsigned char DMA_UR2R_AMT;
__xdata __at (EAXFR_BASE + 0xfa4c) volatile unsigned char DMA_UR2R_DONE;
__xdata __at (EAXFR_BASE + 0xfa4d) volatile unsigned char DMA_UR2R_RXAH;
__xdata __at (EAXFR_BASE + 0xfa4e) volatile unsigned char DMA_UR2R_RXAL;
__xdata __at (EAXFR_BASE + 0xfa50) volatile unsigned char DMA_UR3T_CFG;
__xdata __at (EAXFR_BASE + 0xfa51) volatile unsigned char DMA_UR3T_CR;
__xdata __at (EAXFR_BASE + 0xfa52) volatile unsigned char DMA_UR3T_STA;
__xdata __at (EAXFR_BASE + 0xfa53) volatile unsigned char DMA_UR3T_AMT;
__xdata __at (EAXFR_BASE + 0xfa54) volatile unsigned char DMA_UR3T_DONE;
__xdata __at (EAXFR_BASE + 0xfa55) volatile unsigned char DMA_UR3T_TXAH;
__xdata __at (EAXFR_BASE + 0xfa56) volatile unsigned char DMA_UR3T_TXAL;
__xdata __at (EAXFR_BASE + 0xfa58) volatile unsigned char DMA_UR3R_CFG;
__xdata __at (EAXFR_BASE + 0xfa59) volatile unsigned char DMA_UR3R_CR;
__xdata __at (EAXFR_BASE + 0xfa5a) volatile unsigned char DMA_UR3R_STA;
__xdata __at (EAXFR_BASE + 0xfa5b) volatile unsigned char DMA_UR3R_AMT;
__xdata __at (EAXFR_BASE + 0xfa5c) volatile unsigned char DMA_UR3R_DONE;
__xdata __at (EAXFR_BASE + 0xfa5d) volatile unsigned char DMA_UR3R_RXAH;
__xdata __at (EAXFR_BASE + 0xfa5e) volatile unsigned char DMA_UR3R_RXAL;
__xdata __at (EAXFR_BASE + 0xfa60) volatile unsigned char DMA_UR4T_CFG;
__xdata __at (EAXFR_BASE + 0xfa61) volatile unsigned char DMA_UR4T_CR;
__xdata __at (EAXFR_BASE + 0xfa62) volatile unsigned char DMA_UR4T_STA;
__xdata __at (EAXFR_BASE + 0xfa63) volatile unsigned char DMA_UR4T_AMT;
__xdata __at (EAXFR_BASE + 0xfa64) volatile unsigned char DMA_UR4T_DONE;
__xdata __at (EAXFR_BASE + 0xfa65) volatile unsigned char DMA_UR4T_TXAH;
__xdata __at (EAXFR_BASE + 0xfa66) volatile unsigned char DMA_UR4T_TXAL;
__xdata __at (EAXFR_BASE + 0xfa68) volatile unsigned char DMA_UR4R_CFG;
__xdata __at (EAXFR_BASE + 0xfa69) volatile unsigned char DMA_UR4R_CR;
__xdata __at (EAXFR_BASE + 0xfa6a) volatile unsigned char DMA_UR4R_STA;
__xdata __at (EAXFR_BASE + 0xfa6b) volatile unsigned char DMA_UR4R_AMT;
__xdata __at (EAXFR_BASE + 0xfa6c) volatile unsigned char DMA_UR4R_DONE;
__xdata __at (EAXFR_BASE + 0xfa6d) volatile unsigned char DMA_UR4R_RXAH;
__xdata __at (EAXFR_BASE + 0xfa6e) volatile unsigned char DMA_UR4R_RXAL;
__xdata __at (EAXFR_BASE + 0xfa70) volatile unsigned char DMA_LCM_CFG;
__xdata __at (EAXFR_BASE + 0xfa71) volatile unsigned char DMA_LCM_CR;
__xdata __at (EAXFR_BASE + 0xfa72) volatile unsigned char DMA_LCM_STA;
__xdata __at (EAXFR_BASE + 0xfa73) volatile unsigned char DMA_LCM_AMT;
__xdata __at (EAXFR_BASE + 0xfa74) volatile unsigned char DMA_LCM_DONE;
__xdata __at (EAXFR_BASE + 0xfa75) volatile unsigned char DMA_LCM_TXAH;
__xdata __at (EAXFR_BASE + 0xfa76) volatile unsigned char DMA_LCM_TXAL;
__xdata __at (EAXFR_BASE + 0xfa77) volatile unsigned char DMA_LCM_RXAH;
__xdata __at (EAXFR_BASE + 0xfa78) volatile unsigned char DMA_LCM_RXAL;
__xdata __at (EAXFR_BASE + 0xfa80) volatile unsigned char DMA_M2M_AMTH;
__xdata __at (EAXFR_BASE + 0xfa81) volatile unsigned char DMA_M2M_DONEH;
__xdata __at (EAXFR_BASE + 0xfa84) volatile unsigned char DMA_SPI_AMTH;
__xdata __at (EAXFR_BASE + 0xfa85) volatile unsigned char DMA_SPI_DONEH;
__xdata __at (EAXFR_BASE + 0xfa86) volatile unsigned char DMA_LCM_AMTH;
__xdata __at (EAXFR_BASE + 0xfa87) volatile unsigned char DMA_LCM_DONEH;
__xdata __at (EAXFR_BASE + 0xfa88) volatile unsigned char DMA_UR1T_AMTH;
__xdata __at (EAXFR_BASE + 0xfa89) volatile unsigned char DMA_UR1T_DONEH;
__xdata __at (EAXFR_BASE + 0xfa8a) volatile unsigned char DMA_UR1R_AMTH;
__xdata __at (EAXFR_BASE + 0xfa8b) volatile unsigned char DMA_UR1R_DONEH;
__xdata __at (EAXFR_BASE + 0xfa8c) volatile unsigned char DMA_UR2T_AMTH;
__xdata __at (EAXFR_BASE + 0xfa8d) volatile unsigned char DMA_UR2T_DONEH;
__xdata __at (EAXFR_BASE + 0xfa8e) volatile unsigned char DMA_UR2R_AMTH;
__xdata __at (EAXFR_BASE + 0xfa8f) volatile unsigned char DMA_UR2R_DONEH;
__xdata __at (EAXFR_BASE + 0xfa90) volatile unsigned char DMA_UR3T_AMTH;
__xdata __at (EAXFR_BASE + 0xfa91) volatile unsigned char DMA_UR3T_DONEH;
__xdata __at (EAXFR_BASE + 0xfa92) volatile unsigned char DMA_UR3R_AMTH;
__xdata __at (EAXFR_BASE + 0xfa93) volatile unsigned char DMA_UR3R_DONEH;
__xdata __at (EAXFR_BASE + 0xfa94) volatile unsigned char DMA_UR4T_AMTH;
__xdata __at (EAXFR_BASE + 0xfa95) volatile unsigned char DMA_UR4T_DONEH;
__xdata __at (EAXFR_BASE + 0xfa96) volatile unsigned char DMA_UR4R_AMTH;
__xdata __at (EAXFR_BASE + 0xfa97) volatile unsigned char DMA_UR4R_DONEH;
__xdata __at (EAXFR_BASE + 0xfa98) volatile unsigned char DMA_I2CT_CFG;
__xdata __at (EAXFR_BASE + 0xfa99) volatile unsigned char DMA_I2CT_CR;
__xdata __at (EAXFR_BASE + 0xfa9a) volatile unsigned char DMA_I2CT_STA;
__xdata __at (EAXFR_BASE + 0xfa9b) volatile unsigned char DMA_I2CT_AMT;
__xdata __at (EAXFR_BASE + 0xfa9c) volatile unsigned char DMA_I2CT_DONE;
__xdata __at (EAXFR_BASE + 0xfa9d) volatile unsigned char DMA_I2CT_TXAH;
__xdata __at (EAXFR_BASE + 0xfa9e) volatile unsigned char DMA_I2CT_TXAL;
__xdata __at (EAXFR_BASE + 0xfaa0) volatile unsigned char DMA_I2CR_CFG;
__xdata __at (EAXFR_BASE + 0xfaa1) volatile unsigned char DMA_I2CR_CR;
__xdata __at (EAXFR_BASE + 0xfaa2) volatile unsigned char DMA_I2CR_STA;
__xdata __at (EAXFR_BASE + 0xfaa3) volatile unsigned char DMA_I2CR_AMT;
__xdata __at (EAXFR_BASE + 0xfaa4) volatile unsigned char DMA_I2CR_DONE;
__xdata __at (EAXFR_BASE + 0xfaa5) volatile unsigned char DMA_I2CR_RXAH;
__xdata __at (EAXFR_BASE + 0xfaa6) volatile unsigned char DMA_I2CR_RXAL;
__xdata __at (EAXFR_BASE + 0xfaa8) volatile unsigned char DMA_I2CT_AMTH;
__xdata __at (EAXFR_BASE + 0xfaa9) volatile unsigned char DMA_I2CT_DONEH;
__xdata __at (EAXFR_BASE + 0xfaaa) volatile unsigned char DMA_I2CR_AMTH;
__xdata __at (EAXFR_BASE + 0xfaab) volatile unsigned char DMA_I2CR_DONEH;
__xdata __at (EAXFR_BASE + 0xfaad) volatile unsigned char DMA_I2C_CR;
__xdata __at (EAXFR_BASE + 0xfaae) volatile unsigned char DMA_I2C_ST1;
__xdata __at (EAXFR_BASE + 0xfaaf) volatile unsigned char DMA_I2C_ST2;
__xdata __at (EAXFR_BASE + 0xfab0) volatile unsigned char DMA_I2ST_CFG;
__xdata __at (EAXFR_BASE + 0xfab1) volatile unsigned char DMA_I2ST_CR;
__xdata __at (EAXFR_BASE + 0xfab2) volatile unsigned char DMA_I2ST_STA;
__xdata __at (EAXFR_BASE + 0xfab3) volatile unsigned char DMA_I2ST_AMT;
__xdata __at (EAXFR_BASE + 0xfab4) volatile unsigned char DMA_I2ST_DONE;
__xdata __at (EAXFR_BASE + 0xfab5) volatile unsigned char DMA_I2ST_TXAH;
__xdata __at (EAXFR_BASE + 0xfab6) volatile unsigned char DMA_I2ST_TXAL;
__xdata __at (EAXFR_BASE + 0xfab8) volatile unsigned char DMA_I2SR_CFG;
__xdata __at (EAXFR_BASE + 0xfab9) volatile unsigned char DMA_I2SR_CR;
__xdata __at (EAXFR_BASE + 0xfaba) volatile unsigned char DMA_I2SR_STA;
__xdata __at (EAXFR_BASE + 0xfabb) volatile unsigned char DMA_I2SR_AMT;
__xdata __at (EAXFR_BASE + 0xfabc) volatile unsigned char DMA_I2SR_DONE;
__xdata __at (EAXFR_BASE + 0xfabd) volatile unsigned char DMA_I2SR_TXAH;
__xdata __at (EAXFR_BASE + 0xfabe) volatile unsigned char DMA_I2SR_TXAL;
__xdata __at (EAXFR_BASE + 0xfac0) volatile unsigned char DMA_I2ST_AMTH;
__xdata __at (EAXFR_BASE + 0xfac1) volatile unsigned char DMA_I2ST_DONEH;
__xdata __at (EAXFR_BASE + 0xfac2) volatile unsigned char DMA_I2SR_AMTH;
__xdata __at (EAXFR_BASE + 0xfac3) volatile unsigned char DMA_I2SR_DONEH;
__xdata __at (EAXFR_BASE + 0xfaf8) volatile unsigned char DMA_ARB_CFG;
__xdata __at (EAXFR_BASE + 0xfaf9) volatile unsigned char DMA_ARB_STA;

#define DMA_M2M_CR_EN    0x01   /* bit 0: memory-to-memory DMA enable */
#define DMA_M2M_STA_DONE 0x01   /* bit 0: transfer complete */

/* PWMA / PWMB key bit positions (STM32-TIM-compatible semantics). */
#define PWMA_CR1_CEN    0x01   /* bit 0: counter enable */
#define PWMA_CR1_ARPE   0x80   /* bit 7: ARR pre-load (shadow) */
#define PWMA_BKR_MOE    0x80   /* bit 7: main output enable (gates all PWM) */
#define PWMA_BKR_BKE    0x40   /* bit 6: break input enable */
#define PWMA_SR1_UIF    0x01   /* bit 0: update interrupt flag */
#define PWMA_SR1_CC1IF  0x02   /* bit 1: ch1 capture/compare flag */
#define PWMA_IER_UIE    0x01   /* bit 0: update interrupt enable */
#define PWMA_IER_CC1IE  0x02   /* bit 1: ch1 interrupt enable */
/* (PWMB_* bit macros share the same bit positions as PWMA_*.) */
#define PWMB_CR1_CEN    0x01
#define PWMB_CR1_ARPE   0x80
#define PWMB_BKR_MOE    0x80
#define PWMB_SR1_UIF    0x01

/* PWM interrupt vectors. */
#define PWMA_VECTOR     26     /* 0x00D3 */
#define PWMB_VECTOR     27     /* 0x00DB */

/* Timed-access key: certain protected SFRs (WDT_CONTR, IAP_CONTR,
 * P_SWx bits, RSTCFG) can only be written within three machine cycles
 * of writing 0x55 then 0xA5 to TA.  Helper macro for clarity. */
#define TA_UNLOCK()     do { TA = 0x55; TA = 0xAA; } while (0)

/* Interrupt priority registers.  STC32G uses four priority levels via
 * paired low/high bit registers: level = (H:L) where 00=lowest..11=highest.
 * IP/IPL0+IPH0 cover the basic 8051 sources; IP2/IP2H the second bank
 * (SPI, UART2, ext-int4); IP3/IP3H the third bank (UART3/4). */
#define IP_PX0    0x01   /* IPL0 bit 0: ext int 0 priority low */
#define IP_PT0    0x02   /* IPL0 bit 1: Timer0 priority low */
#define IP_PX1    0x04   /* IPL0 bit 2: ext int 1 priority low */
#define IP_PT1    0x08   /* IPL0 bit 3: Timer1 priority low */
#define IP_PS     0x10   /* IPL0 bit 4: UART1 priority low */
#define IP_PADC   0x20   /* IPL0 bit 5: ADC priority low */
#define IP_PLVD   0x40   /* IPL0 bit 6: low-voltage detect priority low */
#define IPH0_MASK 0x7F   /* IPH0 mirrors the same bits for the high half */
#define IP2_PS2   0x01   /* IP2 bit 0: UART2 priority low */
#define IP2_PSPI  0x02   /* IP2 bit 1: SPI priority low */
#define IP2_PX4   0x10   /* IP2 bit 4: ext int 4 priority low */
#define IP3_PS3   0x01   /* IP3 bit 0: UART3 priority low */
#define IP3_PS4   0x02   /* IP3 bit 1: UART4 priority low */

/* P_SW1 pin-mapping bits for SPI and UART1 routing. */
#define P_SW1_SPI_S0  0x04   /* P_SW1 bit 2: SPI pin select bit 0 */
#define P_SW1_SPI_S1  0x08   /* P_SW1 bit 3: SPI pin select bit 1 */

/* P_SW2 pin-mapping bits (EAXFR + UART2/3/4 + I2C routing). */
#define P_SW2_S2_S    0x01   /* P_SW2 bit 0: UART2 pin select */
#define P_SW2_S3_S    0x02   /* P_SW2 bit 1: UART3 pin select */
#define P_SW2_S4_S    0x04   /* P_SW2 bit 2: UART4 pin select */
#define P_SW2_I2C_S0  0x10   /* P_SW2 bit 4: I2C pin select bit 0 */
#define P_SW2_I2C_S1  0x20   /* P_SW2 bit 5: I2C pin select bit 1 */
/* (P_SW2_EAXFR 0x80 is already defined above near P_SW2.) */

/* Interrupt enable 2 (IE2 bit definitions, byte 0xAF) */
#define IE2_ES2  0x01   /* bit 0: UART2 interrupt enable */
#define IE2_ESPI 0x02   /* bit 1: SPI interrupt enable */
#define IE2_ET2  0x04   /* bit 2: Timer2 interrupt enable */
#define IE2_ES3  0x08   /* bit 3: UART3 interrupt enable */
#define IE2_ES4  0x10   /* bit 4: UART4 interrupt enable */
#define IE2_ET3  0x20   /* bit 5: Timer3 interrupt enable */
#define IE2_ET4  0x40   /* bit 6: Timer4 interrupt enable */
#define IE2_EUSB 0x80   /* bit 7: USB interrupt enable */

/* Interrupt vector addresses for __interrupt() */
#define INT0_VECTOR    0    /* External Interrupt 0 */
#define TIMER0_VECTOR  1    /* Timer 0 */
#define INT1_VECTOR    2    /* External Interrupt 1 */
#define TIMER1_VECTOR  3    /* Timer 1 */
#define UART1_VECTOR   4    /* UART1 */
#define ADC_VECTOR     5    /* ADC */
#define LVD_VECTOR     6    /* Low Voltage Detect */
#define PCA_VECTOR     7    /* PCA */
#define UART2_VECTOR   8    /* UART2 */
#define SPI_VECTOR     9    /* SPI */
#define INT2_VECTOR   10    /* External Interrupt 2 */
#define INT3_VECTOR   11    /* External Interrupt 3 */
#define TIMER2_VECTOR 12    /* Timer 2 */

/* --- Bit definitions for commonly used SFRs --- */

/* TCON */
#define TCON_IT0 0x01
#define TCON_IE0 0x02
#define TCON_IT1 0x04
#define TCON_IE1 0x08
#define TCON_TR0 0x10
#define TCON_TF0 0x20
#define TCON_TR1 0x40
#define TCON_TF1 0x80

/* IE */
#define IE_EX0 0x01
#define IE_ET0 0x02
#define IE_EX1 0x04
#define IE_ET1 0x08
#define IE_ES  0x10
#define IE_EA  0x80

/* INTCLKO (0x8F): extended external-interrupt enables + clock output.
 * EX2/EX3/EX4 enable external interrupts 2/3/4 (separate from the
 * basic INT0/INT1 in IE).  TxCLKO routes each timer's overflow to a
 * pin for use as a baud clock or general-purpose clock output. */
#define INTCLKO_T0CLKO 0x01   /* bit 0: Timer0 clock output enable */
#define INTCLKO_T1CLKO 0x02   /* bit 1: Timer1 clock output enable */
#define INTCLKO_T2CLKO 0x04   /* bit 2: Timer2 clock output enable */
#define INTCLKO_EX2    0x10   /* bit 4: external interrupt 2 enable */
#define INTCLKO_EX3    0x20   /* bit 5: external interrupt 3 enable */
#define INTCLKO_EX4    0x40   /* bit 6: external interrupt 4 enable */

/* AUXINTIF (0xEF): interrupt-flag register for the extended external
 * interrupts (INT2/3/4) and COMPCA.  Hardware sets these flags when
 * the corresponding trigger fires; software clears them in the ISR. */
#define AUXINTIF_INT2IF 0x10  /* bit 4: external interrupt 2 flag */
#define AUXINTIF_INT3IF 0x20  /* bit 5: external interrupt 3 flag */
#define AUXINTIF_INT4IF 0x40  /* bit 6: external interrupt 4 flag */

/* SCON */
#define SCON_RI  0x01
#define SCON_TI  0x02
#define SCON_RB8 0x04
#define SCON_TB8 0x08
#define SCON_REN 0x10
#define SCON_SM2 0x20
#define SCON_SM1 0x40
#define SCON_SM0 0x80

/* P_SW2 */
#define P_SW2_EAXFR 0x80   /* enable access to extended SFR area (xdata 0x7E0000+) */

/* PSW */
#define PSW_CY 0x80
#define PSW_AC 0x40
#define PSW_F0 0x20
#define PSW_RS1 0x10
#define PSW_RS0 0x08
#define PSW_OV 0x04
#define PSW_P  0x01

/* PSW1 */
#define PSW1_N 0x80
#define PSW1_Z 0x40

/* GPIO mode helpers: PxM1/PxM0 bit pairs define pin mode.
   (M1:M0) 00 quasi-bidirectional, 01 push-pull, 10 input-only, 11 open-drain */
#define GPIO_MODE_QUASI  0x00
#define GPIO_MODE_PUSHPULL 0x01
#define GPIO_MODE_INPUT  0x02
#define GPIO_MODE_OPENDRAIN 0x03

/* NOP() emits a single CPU cycle (MCS-251 opcode 0x00 = NOP).  Useful as
   a timing filler or to let an external engine settle after a trigger. */
#define NOP() __asm NOP __endasm

/* IAP_CMD command codes (STC32G data sheet, EEPROM/IAP chapter) */
#define IAP_CMD_IDLE  0x00
#define IAP_CMD_READ  0x01
#define IAP_CMD_WRITE 0x02
#define IAP_CMD_ERASE 0x03

/* IAP_CONTR bit fields (STC32G layout — differs from STC15!).
   STC32G moved the EEPROM wait-time out of IAP_CONTR into its own
   register, IAP_TPS (0xF5).  Set IAP_TPS to the system clock in MHz
   before launching a command (e.g. 24 MHz -> IAP_TPS = 24). */
#define IAP_CONTR_IAPEN    0x80   /* bit 7: enable IAP/EEPROM access */
#define IAP_CONTR_SWBS     0x40   /* bit 6: boot select: 0=user Flash, 1=ISP monitor */
#define IAP_CONTR_SWRST    0x20   /* bit 5: software reset */
#define IAP_CONTR_CMD_FAIL 0x10   /* bit 4: set by hardware if last IAP command failed */

/* IAP_TRIG sequence: write these two bytes back-to-back to launch the
   command loaded into IAP_CMD/IAP_ADDR/IAP_DATA. */
#define IAP_TRIG_MAGIC1 0x5A
#define IAP_TRIG_MAGIC2 0xA5

/* WDT_CONTR bit fields */
#define WDT_CONTR_WDT_EN  0x20   /* watchdog enable */
#define WDT_CONTR_CLR_WDT 0x10   /* clear watchdog (write 1) */
#define WDT_CONTR_IDLE_WDT 0x08  /* keep counting in idle mode */
#define WDT_CONTR_PS_MASK  0x07  /* prescaler bits [2:0] */

/* The SFR address contract macros (STC_SFR_ADDR_*) are defined at the
 * top of this file and referenced by the __sfr __at() declarations.
 * See the comment there for the rationale. */

#endif /* __STC32G12K128_H__ */
