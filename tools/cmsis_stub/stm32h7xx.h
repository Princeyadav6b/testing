/* Minimal STM32H743 CMSIS-accurate register stub for syntax checking.
 *
 * Deliberately mirrors the real STM32H7 peripheral structures that
 * the generated ForgeBot firmware uses — including the H7 naming
 * traps caught by the external g++/CMSIS audit:
 *   - EXTI has PR1/IMR1/FTSR1 (there is NO bare `PR` on H7)
 *   - the watchdog instance is IWDG1 (there is NO bare `IWDG`)
 * Compiling against this stub with -Werror proves the firmware uses
 * real H7 register names. NOT for linking or flashing.
 */
#pragma once

#include <stdint.h>

typedef struct {
  volatile uint32_t MODER;
  volatile uint32_t OTYPER;
  volatile uint32_t OSPEEDR;
  volatile uint32_t PUPDR;
  volatile uint32_t IDR;
  volatile uint32_t ODR;
  volatile uint32_t BSRR;
  volatile uint32_t LCKR;
  volatile uint32_t AFR[2];
} GPIO_TypeDef;

typedef struct {
  volatile uint32_t IMR1;
  volatile uint32_t EMR1;
  volatile uint32_t RTSR1;
  volatile uint32_t FTSR1;
  volatile uint32_t SWIER1;
  volatile uint32_t PR1;
} EXTI_TypeDef;

typedef struct {
  volatile uint32_t KR;
  volatile uint32_t SR;
  volatile uint32_t PR;
  volatile uint32_t RLR;
  volatile uint32_t WINR;
} IWDG_TypeDef;

typedef struct {
  volatile uint32_t CCCR;
  volatile uint32_t NBTP;
  volatile uint32_t TXBC;
  volatile uint32_t TXBAR;
  volatile uint32_t TXBCR;
  volatile uint32_t IR;
  volatile uint32_t IE;
} FDCAN_GlobalTypeDef;

typedef struct {
  volatile uint32_t EXTICR[4];
} SYSCFG_TypeDef;

#define EXTI ((EXTI_TypeDef *)0x58000C00u)
#define IWDG1 ((IWDG_TypeDef *)0x58003000u)
#define FDCAN1 ((FDCAN_GlobalTypeDef *)0x52000000u)
#define GPIOC ((GPIO_TypeDef *)0x58020400u)
#define SYSCFG ((SYSCFG_TypeDef *)0x58000400u)

typedef enum {
  EXTI0_IRQn = 6,
} IRQn_Type;

static inline void NVIC_EnableIRQ(IRQn_Type irqn) { (void)irqn; }
