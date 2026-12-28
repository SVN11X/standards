[Read this page in English](repository.md)

# Repository (repositorio)

- Estado: use (usar)
- Perfiles: software, data-ai
- Familia: de dominio (el tema del que trata el programa)

## Problema que resuelve

La lógica del negocio está mezclada con los detalles del almacenamiento (SQL, archivos o llamadas a una API). SQL es el lenguaje de las bases de datos. Una API es la puerta por la que un programa habla con otro. Por eso no se puede probar sin una base de datos, y cambiar el almacenamiento obliga a tocar todo.

## Úsalo cuando

La lógica de dominio debe probarse sin almacenamiento real. También sirve si es probable que cambie el almacenamiento, por ejemplo de archivos CSV a una base de datos.

## No lo uses cuando

El programa es un script (programa corto) pequeño. Tampoco si es una aplicación simple de crear, leer, actualizar y borrar donde el ORM ya es la abstracción. Un ORM (mapeador objeto-relacional) es una herramienta que maneja la base de datos por ti.

## Señales de que aún no lo necesitas

Se accede al almacenamiento en un solo lugar, y no hay lógica que valga la pena probar aparte de él.

## Alternativa más simple

Un módulo (un archivo de código) con funciones para cargar y guardar cada tipo de dato.

## Cómo se ve cuando se usa mal

Un repositorio genérico que vuelve a exponer cada consulta. Un repositorio por tabla en vez de uno por agregado (un grupo de datos que cambian juntos).

## Ejemplo mínimo

```python
from typing import Protocol


class ReadingStore(Protocol):
    def save(self, reading: "Reading") -> None: ...
    def latest(self, sensor_id: str) -> "Reading | None": ...


class InMemoryReadingStore:
    def __init__(self) -> None:
        self._latest: dict[str, "Reading"] = {}

    def save(self, reading: "Reading") -> None:
        self._latest[reading.sensor_id] = reading

    def latest(self, sensor_id: str) -> "Reading | None":
        return self._latest.get(sensor_id)
```

## Referencias

- Original: Martin Fowler, Patterns of Enterprise Application Architecture. Addison-Wesley, 2002. https://martinfowler.com/eaaCatalog/repository.html
- Gratis: Eric Evans, DDD Reference (DDD, diseño guiado por el dominio). https://www.domainlanguage.com/ddd/reference/
