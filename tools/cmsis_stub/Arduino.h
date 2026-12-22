/* Minimal Arduino.h stub for g++ syntax checking of the generated
 * STM32H743 firmware (see stm32h7xx.h in this directory).
 * NOT for linking or flashing. */
#pragma once

#include <stddef.h>
#include <stdint.h>
#include <string.h>

#ifndef LED_BUILTIN
#define LED_BUILTIN 13
#endif
#define INPUT 0
#define OUTPUT 1

void pinMode(int pin, int mode);
void digitalWrite(int pin, int value);
unsigned long millis(void);
