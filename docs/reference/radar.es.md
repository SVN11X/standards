[Read this page in English](radar.md)

# Referencia del radar

El detalle completo de la carpeta `radar/`. Si es tu primera vez, empieza por la introducción: [radar/README.md](../../radar/README.md).

El radar es una lista de herramientas, librerías y skills ya evaluadas para el estándar. Una skill es una guía de trabajo para la inteligencia artificial (IA). La idea viene del Technology Radar de Thoughtworks.

Las skills consultan esta lista antes de añadir a un repositorio algo hecho por terceros. Si una herramienta no aparece, primero se evalúa con la skill `tool-radar`.

## Estados

| Estado | Qué significa |
| --- | --- |
| `adopt` | Úsala cuando aparezca el problema que resuelve. Anota la decisión en el repositorio. |
| `trial` | Pruébala en un solo repositorio y mide. Después pasa a adopt o a hold. |
| `assess` | Lee sobre ella y aprende. Todavía no la instales. |
| `hold` | No la uses en trabajo nuevo. |

## Qué datos tiene cada herramienta

Cada entrada de `radar.yml` tiene estos campos:

| Campo | Qué guarda |
| --- | --- |
| `name` | El nombre |
| `url` | La dirección web |
| `status` | Uno de los cuatro estados |
| `profiles` | Los tipos de proyecto donde sirve |
| `kind` | La clase: librería, skill, complemento, herramienta, aplicación o referencia |
| `license` | La licencia, que dice qué está permitido hacer con ella |
| `cost` | El costo |
| `privacy` | Qué información sale de tu equipo |
| `expression` | Solo en herramientas de interfaz: los niveles de expresión de `DESIGN.md` donde encaja, que son sobrio, equilibrado o expresivo |
| `notes` | Las notas |
| `evaluated` | La fecha de la evaluación |

## Criterios para entrar

Una entrada necesita pruebas, no fama:

- El repositorio existe y su README dice qué hace.
- La licencia permite el uso.
- El costo cumple la condición de herramientas gratuitas cuando un repositorio la exige.
- Sirve a un objetivo escrito en `docs/goals.md` del repositorio.

Los prototipos y los proyectos que mantiene una sola persona empiezan en `assess` o en `trial`.

Una herramienta que nadie ha abierto todavía puede entrar en `assess`. Lleva `not verified`, que significa sin comprobar, en los datos que faltan. En `notes` se escribe qué comprobación decide si pasa a prueba.

[Volver a radar](../../radar/README.md)
