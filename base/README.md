[Read this page in English](README.en.md)

# base

Lo que todos los proyectos comparten, sea cual sea su tipo.

![La carpeta base guarda lo común, el programa lo copia y cada proyecto nuevo empieza con ello.](../docs/images/base.es.svg)

## La idea en un minuto

Una página web y un circuito electrónico son proyectos muy distintos. Aun así, los dos necesitan un README, una licencia y la regla de no publicar contraseñas.

Eso que se repite vive aquí una sola vez. Cuando creas un proyecto, el programa lo copia. Lo propio de cada tipo está en [profiles](../profiles/README.md).

## Qué hay aquí

| Elemento | Para qué sirve |
| --- | --- |
| `base.yml` | La versión del estándar, las reglas comunes y los límites de la revisión |
| `files/` | Los archivos que recibe cada proyecto nuevo |
| `optional/` | Archivos que solo se copian si el tipo de proyecto los pide |
| `licenses/` | Los textos de las licencias, tomados de GitHub |
| `agents.md.tmpl` | El modelo de las instrucciones para la IA |
| `part-agents.md.tmpl` | Lo mismo, para una parte de un proyecto mixto |

Un archivo que termina en `.tmpl` es una plantilla: tiene huecos, como `{{name}}`, que el programa completa con los datos del proyecto.

## Para profundizar

| Si quieres | Lee |
| --- | --- |
| Ver el recorrido completo | [Cómo funciona](../docs/how-it-works.md) |

Las guías enlazadas están en inglés. [Volver al inicio](../README.md)
