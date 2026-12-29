[Read this page in English](adapter.md)

# Adapter (adaptador)

- Estado: use (usar)
- Perfiles: software, data-ai
- Familia: estructural

## Problema que resuelve

Una fuente externa entrega los datos con una forma distinta de la que tu código espera. Esa forma se cuela por todas partes.

## Úsalo cuando

Integras una API (la puerta por la que un programa habla con otro) de terceros. También sirve con fuentes de datos de formatos distintos, o con drivers (programas que controlan un dispositivo) con interfaces distintas. En todos los casos quieres que el resto del código vea un solo formato.

## No lo uses cuando

Controlas los dos lados. En ese caso, cambia uno de ellos.

## Señales de que aún no lo necesitas

Solo hay una fuente y su formato ya es el que quieres.

## Alternativa más simple

Una función de conversión en la frontera del sistema, como la que se muestra abajo.

## Cómo se ve cuando se usa mal

Adaptadores que envuelven otros adaptadores. Adaptar tu propio código en vez de arreglarlo.

## Ejemplo mínimo

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Reading:
    sensor_id: str
    celsius: float


def from_vendor_payload(payload: dict) -> Reading:
    return Reading(sensor_id=payload["id"], celsius=(payload["tempF"] - 32) * 5 / 9)
```

## Referencias

- Original: Gamma, Helm, Johnson, Vlissides. Design Patterns. Addison-Wesley, 1994.
- Gratis: https://refactoring.guru/design-patterns/adapter
