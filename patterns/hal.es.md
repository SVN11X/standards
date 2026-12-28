[Read this page in English](hal.md)

# Hardware abstraction layer (HAL)

- Estado: use (usar)
- Perfiles: hardware
- Familia: sistemas embebidos (computadores dentro de un aparato)

## Problema que resuelve

La HAL es una capa de abstracción del hardware, es decir, un código intermedio que esconde los detalles de la placa. Resuelve este problema: la lógica de la aplicación llama directamente a los registros del chip o a las bibliotecas del fabricante. Entonces, cambiar de placa rompe todo y nada se puede probar en una computadora.

## Úsalo cuando

El firmware (el programa que vive dentro del aparato) puede correr en más de una placa. También sirve si quieres probar la lógica en una computadora con una placa falsa.

## No lo uses cuando

El prototipo corre en una sola placa y se va a desechar.

## Señales de que aún no lo necesitas

Hay una sola placa, no hay pruebas, y cada llamada al hardware ya vive en un solo archivo.

## Alternativa más simple

Pon todas las llamadas al hardware en un solo archivo, como board.c, detrás de funciones sencillas.

## Cómo se ve cuando se usa mal

Una abstracción sobre cada registro. Una capa que copia una por una las funciones del fabricante y no agrega nada.

## Ejemplo mínimo

```c
/* board.h: the only header that knows which pins and peripherals exist. */
#include <stdbool.h>

float board_read_temperature_c(void);
void board_set_fan(bool on);

/* app.c: plain logic that a fake board.c can test on a computer. */
void app_tick(void) {
    board_set_fan(board_read_temperature_c() > 30.0f);
}
```

## Referencias

- Original: Elecia White, Making Embedded Systems, 2nd edition. O'Reilly, 2024. https://www.oreilly.com/library/view/making-embedded-systems/9781098151539/
- Gratis, relacionado: las máquinas de estados que suelen ir encima de una HAL. https://gameprogrammingpatterns.com/state.html
