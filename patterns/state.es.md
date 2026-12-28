[Read this page in English](state.md)

# State (estado)

- Estado: use (usar)
- Perfiles: web, software, hardware
- Familia: de comportamiento

## Problema que resuelve

El comportamiento depende de un modo, y el código se llena de condicionales sobre indicadores de estado. Nada impide un salto inválido, como pasar de "idle" (en reposo) directamente a "done" (terminado).

## Úsalo cuando

Hay tres o más modos con comportamiento distinto y reglas sobre qué transiciones (cambios de un modo a otro) se permiten. Son casos típicos los modos de un robot, los formularios de varios pasos y el ciclo de vida de una conexión. También los estados de energía de un aparato.

## No lo uses cuando

Solo hay dos modos que se diferencian en un lugar. Un booleano (un valor verdadero o falso) y un if (condición) son más claros.

## Señales de que aún no lo necesitas

Los modos comparten todo su comportamiento, o desde cualquier modo se puede ir a cualquier otro.

## Alternativa más simple

Un enum (una lista cerrada de valores) más una tabla de transiciones permitidas, como se muestra abajo. Pasa a una clase por estado solo cuando cada estado tenga mucho comportamiento propio.

## Cómo se ve cuando se usa mal

Una clase por estado donde cada método (función de una clase) tiene una sola línea. Transiciones escondidas dentro de código que no tiene relación. Estados que llaman a las partes internas de otros.

## Ejemplo mínimo

```python
from enum import Enum


class Mode(Enum):
    IDLE = "idle"
    NAVIGATING = "navigating"
    STOPPED = "stopped"


ALLOWED = {
    Mode.IDLE: {Mode.NAVIGATING},
    Mode.NAVIGATING: {Mode.STOPPED, Mode.IDLE},
    Mode.STOPPED: {Mode.IDLE},
}


def transition(current: Mode, target: Mode) -> Mode:
    if target not in ALLOWED[current]:
        raise ValueError(f"{current.value} to {target.value} is not allowed")
    return target
```

## Referencias

- Original: Gamma, Helm, Johnson, Vlissides. Design Patterns. Addison-Wesley, 1994.
- Gratis: https://refactoring.guru/design-patterns/state
- Gratis: https://gameprogrammingpatterns.com/state.html
