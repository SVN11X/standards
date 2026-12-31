[Read this page in English](skills.md)

# Referencia de las skills

El detalle completo de la carpeta `skills/`. Si es tu primera vez, empieza por la introducción: [skills/README.md](../../skills/README.md).

Una skill es una guía de trabajo que la inteligencia artificial (IA) lee cuando la tarea lo pide. Aquí está el original de cada una. Sirven para Claude y para toda herramienta que lea el formato abierto Agent Skills.

## Algunas skills

La lista completa está en la [introducción](../../skills/README.md).

| Skill | Para qué sirve |
| --- | --- |
| `repo-setup` | Crea un repositorio o adapta uno que ya existe al estándar |
| `code-review` | Revisa código o un pull request, una propuesta de cambio, con el estándar. Tiene un modo profundo |
| `web-improve` | Audita y mejora un sitio web, para el perfil web |
| `docs-review` | Revisa documentos y documentación, para el perfil docs |
| `audit-before-install` | Audita una skill, un complemento o un servidor MCP de terceros antes de instalarlo. Guarda el veredicto que consulta el control de instalaciones |
| `gcp-tutor` | Enseña Google Cloud Platform (GCP) y el examen Professional Data Engineer (PDE), con bloques visuales, tablas para decidir, comprobación oficial por MCP y preguntas de repaso obligatorias |

`published-readme.md.tmpl` y `published-readme.en.md.tmpl` son el README del repositorio público de skills en español y en inglés, y `published-reference.md.tmpl` es su referencia.

## Cómo se prueba una skill

Una skill puede llevar un archivo `evals.yml`. Contiene casos de prueba: un repositorio inventado, una tarea y los criterios para aprobar.

`python scripts/skill_eval.py run code-review --executor claude --runs 3`

Esa orden hace lo siguiente:

1. Ejecuta cada caso varias veces, siempre sobre una copia nueva.
2. Un programa califica cada respuesta, nunca otro modelo de IA.
3. Si la mitad de las ejecuciones o más omite un paso, lo marca como un hueco de la skill. Lo único que comparten las ejecuciones es la instrucción.
4. Entonces corriges `SKILL.md` y repites la prueba.

Otras dos órdenes ayudan:

- `skill_eval.py grade` vuelve a calificar respuestas guardadas cuando cambian los criterios.
- `skill_eval.py check` valida todos los `evals.yml`.

La idea viene de las evaluaciones de Lauren Tan, según las describió ConquerAI el 2026-11-16.

## Cómo se publican

No instales estas carpetas directamente. `scripts/publish-skills.ps1`, o `publish-skills.sh`, hace tres cosas:

1. Une cada skill con una copia del estándar fijada en la versión actual.
2. Las publica en el repositorio `skills`.
3. Añade los archivos ZIP a una versión publicada allí.

Una skill nunca descarga el estándar mientras trabaja.

[Volver a skills](../../skills/README.md)
