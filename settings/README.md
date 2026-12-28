[Read this page in English](README.en.md)

# settings

Los ajustes de GitHub y de las herramientas de inteligencia artificial (IA), guardados en archivos.

![Un archivo guarda los ajustes, una orden los aplica y los proyectos quedan configurados igual.](../docs/images/settings.es.svg)

## La idea en un minuto

Quieres que nadie pueda borrar la versión principal de tus proyectos. En GitHub eso se activa con varios clics, y habría que repetirlos en cada uno.

Aquí ese ajuste está escrito en un archivo. Una orden lo aplica, y si algo cambia, se ve en la historia del archivo.

## Qué se ajusta aquí

| Archivo | Qué decide |
| --- | --- |
| 🐙 `repository.yml` | Qué funciones y etiquetas tiene cada proyecto en GitHub |
| 🛡️ `ruleset-main.json` | Que los cambios pasen una revisión antes de aceptarse |
| 🔀 `orchestration.yml` | Qué modelo de IA hace cada tarea y qué datos puede recibir |
| 🧠 `models.yml` y `providers.yml` | Datos y límites de los modelos y de sus servicios |
| 🧾 `recipes.yml` | Qué herramientas se usan para cada tipo de petición |
| 🧩 `opencode/` y `mcp/` | Ajustes de otras herramientas de IA |

Aquí no se guarda ninguna contraseña. Cuando un servicio necesita una clave, el archivo solo dice cómo se llama la variable que la contiene en tu equipo.

## Cómo se aplican los de GitHub

Necesitas el programa [GitHub CLI](https://cli.github.com/) con tu sesión iniciada. La primera orden solo muestra qué cambiaría. La segunda lo aplica:

```bash
python scripts/standard.py github ../my-site
python scripts/standard.py github ../my-site --apply --protect
```

Algunas protecciones solo funcionan en proyectos públicos o con un plan de pago.

## Para profundizar

| Si quieres | Lee |
| --- | --- |
| Ver cada archivo con su detalle | [Referencia de ajustes](../docs/reference/settings.md) |

Las guías enlazadas están en inglés. [Volver al inicio](../README.md)
