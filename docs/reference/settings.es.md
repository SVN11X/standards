[Read this page in English](settings.md)

# Referencia de la configuración

El detalle completo de la carpeta `settings/`. Si es tu primera vez, empieza por la introducción: [settings/README.md](../../settings/README.md).

Aquí la configuración se guarda como archivos. Así se puede revisar, repetir y aplicar igual en todos los proyectos.

## Configuración de GitHub

| Archivo | Qué guarda |
| --- | --- |
| `repository.yml` | Lo que cada repositorio recibe en GitHub además de sus archivos: funciones encendidas o apagadas, opciones de fusión, seguridad y etiquetas |
| `ruleset-main.json` | La protección de la rama principal, la versión oficial del proyecto |

- **El panel About** es el recuadro de la derecha en GitHub, con descripción, sitio web y temas. Cada repositorio lo escribe en `.standard.yml`, dentro de `github`. Allí también puede cambiar las funciones.
- **La rama principal protegida** solo recibe cambios por un pull request, una propuesta de cambio, con el trabajo `check / standard` aprobado. Nadie puede borrarla ni forzar un envío.

Para aplicar las dos cosas con tu cuenta de la GitHub CLI, el programa de GitHub para la terminal:

`python scripts/standard.py github <repo> --apply --protect`

Sin `--apply` solo muestra lo que cambiaría.

**Límites**

- Las reglas de protección y algunas funciones de seguridad son gratuitas en repositorios públicos. En los privados necesitan un plan de pago.
- No apliques la protección a los repositorios generados (standards, skills y template-*). Sus programas de publicación envían cambios directamente a la rama principal.
- Dos cosas se ajustan a mano una vez por repositorio, porque GitHub no permite hacerlo con un programa. Son la imagen para redes sociales, en Settings, y las secciones de la portada, en el engranaje junto a About: Releases, Packages y Deployments.

## OpenCode, un segundo agente

`opencode/` configura OpenCode para trabajos pequeños con modelos gratuitos. Así el uso de Claude queda para planificar y revisar.

`scripts/setup-opencode.ps1`, o su versión `.sh`, hace esto:

- Une `opencode.json` con el tuyo. Conserva tus claves y, si dos reglas chocan, deja la más estricta.
- Pregunta antes de guardar cambios, enviarlos, fusionar, desplegar o borrar, y bloquea las ediciones de `AGENTS.md`.
- Instala las reglas generales y las órdenes `/next-item`, `/fix-check`, `/who-does-what`, `/run-plan` y `/route`.
- Enlaza las skills, las guías de trabajo para la IA.

Ejecútalo otra vez cada vez que descargues una versión nueva del estándar.

**Cuidados**

- Nunca ejecutes `/init` en un repositorio, porque reescribe el archivo generado `AGENTS.md`.
- Nunca entres allí con una suscripción de Claude. Anthropic solo la permite en Claude Code y claude.ai.
- Los modelos gratuitos guardan lo que envías. Úsalos solo en repositorios personales.

## Claude Code

`claude-managed-settings.json` hace que `opusplan` sea el modelo de todas las sesiones de Claude Code en el equipo. Cópialo como administrador en la ruta de tu sistema:

| Sistema | Ruta |
| --- | --- |
| Windows | `C:\Program Files\ClaudeCode\managed-settings.json` |
| macOS | `/Library/Application Support/ClaudeCode/managed-settings.json` |
| Linux | `/etc/claude-code/managed-settings.json` |

Esta configuración gana a la del usuario y a la del proyecto. Por eso un repositorio no puede cambiar el modelo inicial a Opus. Tú sí puedes cambiar una sesión con `/model`.

`output-style-concise.md` es un estilo de respuestas cortas. Cópialo en `~/.claude/output-styles/` y elígelo en `/config`.

## Quién hace cada tarea

| Archivo | Qué decide o guarda |
| --- | --- |
| `orchestration.yml` | Quién puede hacer cada tarea, qué puede salir del equipo según su privacidad, cuánto puede costar en cada modo y quién revisa cada nivel de riesgo. También los límites de cada ejecutor y del análisis nocturno. Lo lee `scripts/orchestrate.py`. No guarda mediciones. |
| `models.yml` | Ajustes y límites de los modelos: categoría de costo, uso de los datos, capacidades declaradas, fuente, fecha y nivel de evidencia, o `blocked` si está bloqueado. No decide qué modelos existen, eso lo hace la búsqueda. Una entrada no activa nada. |
| `providers.yml` | Los proveedores remotos: dirección, variable de entorno que tiene la clave, categoría de costo, cuándo un modelo cuenta como gratuito, qué se puede enviar, uso de los datos, límites y fuentes. Nunca se escribe una clave aquí. |
| `mcp/catalog.yml` | Los servidores MCP conocidos, que conectan la IA con otras herramientas. Tienen versiones exactas y están todos apagados al principio. |

`orchestrate.py mcp config <name>` muestra la configuración para encender un servidor MCP en una tarea.

[Volver a settings](../../settings/README.md)
