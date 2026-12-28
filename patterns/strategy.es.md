[Read this page in English](strategy.md)

# Strategy (estrategia)

- Estado: use (usar)
- Perfiles: software, data-ai
- Familia: de comportamiento

## Problema que resuelve

Hay varias formas intercambiables de hacer un mismo trabajo, se eligen mientras el programa corre, y la lista de opciones sigue creciendo. Por ejemplo, un parser (lector que extrae datos) por sitio web o un planificador de rutas por modo del robot. Otro ejemplo es una regla de precios por tipo de cliente.

## Úsalo cuando

Tres o más variantes comparten las mismas entradas y salidas, y siguen apareciendo variantes nuevas.

## No lo uses cuando

Hay dos variantes que casi no cambian. Un if (condición) es más claro.

## Señales de que aún no lo necesitas

Solo existe una variante, o cada variante necesita entradas distintas.

## Alternativa más simple

Pasa una función, o guarda un diccionario (una tabla) que asocie cada nombre con una función. En la mayoría de los lenguajes, eso ya es el patrón Strategy sin clases.

## Cómo se ve cuando se usa mal

Una jerarquía de clases donde bastarían funciones simples. Estrategias que se meten en las partes internas de quien las llama.

## Ejemplo mínimo

```python
def parse_site_a(html: str) -> list[dict]:
    ...


def parse_site_b(html: str) -> list[dict]:
    ...


PARSERS = {"site-a": parse_site_a, "site-b": parse_site_b}


def parse(site: str, html: str) -> list[dict]:
    return PARSERS[site](html)
```

## Referencias

- Original: Gamma, Helm, Johnson, Vlissides. Design Patterns. Addison-Wesley, 1994.
- Gratis: https://refactoring.guru/design-patterns/strategy
