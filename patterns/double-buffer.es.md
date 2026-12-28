[Read this page in English](double-buffer.md)

# Double buffer (doble búfer)

- Estado: use (usar)
- Perfiles: hardware, software
- Familia: orientado a datos

## Problema que resuelve

Un lector ve un estado escrito a medias. Por ejemplo, la imagen de la pantalla sale cortada, o una lista de sensores se lee en mitad de una actualización. Un búfer es un espacio de memoria donde se guardan datos.

## Úsalo cuando

Un lado escribe un estado completo mientras otro lado lo lee. Pasa con los cuadros de una pantalla, los pasos de una simulación y las transferencias DMA (acceso directo a memoria).

## No lo uses cuando

Las actualizaciones son pequeñas y atómicas (ocurren enteras, de una sola vez). Un bloqueo (lock) o una cola es más simple.

## Señales de que aún no lo necesitas

No has visto lecturas cortadas o incoherentes.

## Alternativa más simple

Una cola, o un bloqueo alrededor de un solo búfer.

## Cómo se ve cuando se usa mal

Copiar búferes grandes en vez de intercambiar referencias (direcciones que apuntan a los datos). Un intercambio que no está sincronizado con el lector.

## Ejemplo mínimo

```python
class DoubleBuffer:
    def __init__(self, size: int) -> None:
        self._front = [0.0] * size
        self._back = [0.0] * size

    def write(self, index: int, value: float) -> None:
        self._back[index] = value

    def swap(self) -> None:
        self._front, self._back = self._back, self._front

    def read(self) -> list[float]:
        return self._front
```

## Referencias

- Libro: Robert Nystrom, Game Programming Patterns. Genever Benning, 2014. Capítulo Double Buffer.
- Gratis: el mismo capítulo en internet. https://gameprogrammingpatterns.com/double-buffer.html
