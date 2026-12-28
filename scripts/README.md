[Read this page in English](README.en.md)

# scripts

Los programas que hacen el trabajo del estándar: crear, revisar, repartir y publicar.

![Cuatro grupos de programas: crear un proyecto, revisar si cumple, repartir tareas entre modelos de IA y publicar una versión.](../docs/images/scripts.es.svg)

## La idea en un minuto

Acabas de cambiar varios archivos y quieres saber si todo sigue en orden. Mirarlos uno por uno toma tiempo y algo se escapa.

Un script es un programa corto que hace ese trabajo con una sola orden. El principal es `standard.py`.

## Los que más se usan

| Si quieres | Programa |
| --- | --- |
| 🏗️ Crear o revisar un proyecto | `standard.py` |
| 🔬 Comprobar este repositorio completo | `verify.py` |
| 🔀 Saber qué modelo de IA conviene para una tarea | `orchestrate.py` |
| 📖 Medir si un texto es fácil de leer | `text_check.py` |
| 🖼️ Buscar imágenes con licencia abierta | `media.py` |
| 💾 Proteger datos antes de un cambio | `preserve.py` |
| 🚀 Publicar una versión del estándar | `release.ps1` o `release.sh` |

## Pruébalo

Necesitas Python 3.11. Escribe estas líneas en una terminal, en la carpeta principal del repositorio:

```bash
pip install pyyaml
python scripts/standard.py --help
python scripts/text_check.py check README.md
```

La segunda muestra todo lo que sabe hacer `standard.py`. La tercera dice qué tan fácil es leer el README.

Los archivos `.ps1` son para Windows PowerShell y los `.sh` para bash, la terminal habitual de Linux y macOS.

## Para profundizar

| Si quieres | Lee |
| --- | --- |
| Ver todos los programas | [Referencia de scripts](../docs/reference/scripts.md) |
| Ver los comandos en contexto | [Uso del estándar](../docs/017-using-the-standard.md) |

Las guías enlazadas están en inglés. [Volver al inicio](../README.md)
