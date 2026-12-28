[Read this page in English](how-it-works.md)

# Cómo funciona

Este repositorio es el estándar: las reglas guardadas como datos, el programa que las aplica y las herramientas que lo acompañan. Esta página cumple la misma regla que pide a los demás repositorios.

![Las reglas se convierten en instrucciones, una persona o una IA hace un cambio y la revisión lo acepta o lo devuelve para corregirlo.](images/check-flow.es.svg)

## De principio a fin

El caso principal es un repositorio que adopta el estándar y lo sigue cumpliendo.

1. **Crear.** El dueño ejecuta `scripts/standard.py` con `init` y el nombre de un perfil, el tipo de proyecto. El programa lee las reglas comunes de `base/base.yml` y el perfil en `profiles/`, y hace las preguntas iniciales. Después escribe en el repositorio nuevo `.standard.yml`, las carpetas, los archivos de `base/files/` y el `AGENTS.md`.
2. **Leer.** Una herramienta de inteligencia artificial (IA) abre el repositorio y lee `AGENTS.md`. En Claude Code también se activan los hooks de `hooks/`, programas que se ejecutan solos. Preguntan antes de lo que no se puede deshacer, buscan secretos y dicen qué ejecutores tiene el equipo.
3. **Repartir.** `scripts/orchestrate.py` lee `settings/orchestration.yml`, `settings/models.yml` y `settings/providers.yml`, y responde quién puede hacer la tarea. Puede ser un programa sin IA, un modelo local, un modelo remoto gratuito o Claude. El remoto llega por un agente de código o por la API de un proveedor, la puerta por la que un programa habla con otro. Antes de enviar algo se revisan el costo y la privacidad. La respuesta puede ser que está bloqueada.
4. **Comprobar.** El agente trabaja en un worktree, una copia de trabajo aparte. Después `orchestrate.py` revisa los cambios, los archivos permitidos, los protegidos y las pruebas. Solo se guarda, en su propia rama, un resultado que aprueba.
5. **Revisar en GitHub.** Cada envío y cada pull request, una propuesta de cambio, llama a `.github/workflows/check.yml` de aquí. Ese archivo ejecuta `scripts/standard.py` con `check`: estructura, intención, archivos generados y contenido.
6. **Actualizar.** El dueño cambia el estándar aquí, sube la versión en `base/base.yml` y publica. Cada repositorio recibe el cambio con la etiqueta de versión que tiene fijada.

```mermaid
flowchart LR
  rules[base y perfiles] --> engine[standard.py]
  engine -->|init, agents| repo[Un repositorio con AGENTS.md]
  repo --> agent[Herramienta de IA]
  agent --> router[orchestrate.py]
  router --> work[Programa, modelo local, modelo gratuito o Claude]
  work --> checks[Cambios, alcance y pruebas, revisados por quien delega]
  repo -->|envío| ci[check.yml ejecuta standard.py check]
```

## Partes

### Reglas

- `base/base.yml`: reglas y archivos obligatorios que comparten todos los perfiles. `base/files/` guarda los archivos que recibe cada repositorio, y `base/agents.md.tmpl` es la plantilla del `AGENTS.md`.
- `profiles/`: una carpeta por perfil con su `profile.yml`: carpetas, reglas fijas, técnicas que necesitan un motivo y preguntas iniciales. `profiles/web/subprofiles.yml` describe los cinco subperfiles web.
- `patterns/`: una ficha por patrón de diseño, una solución conocida a un problema de código.
- `radar/radar.yml`: las herramientas evaluadas y su estado.

### Motor y revisión

- `scripts/standard.py`: el motor. Crea, actualiza, revisa y ordena repositorios, y empaqueta las skills, las guías de trabajo para la IA. `scripts/guardrails.py` revisa los textos prohibidos y los límites entre módulos.
- `scripts/verify.py` con `scripts/evidence.py`: el verificador independiente y su formato de informe. `scripts/adversarial.py` ataca los controles a propósito.
- `scripts/learning_check.py`, `scripts/text_check.py` y `scripts/media.py`: comprueban si un banco de preguntas enseña, si un texto ayuda a su lector y si las imágenes y los vídeos llegan a todos con su crédito.
- `tests/`: pruebas de los programas, con ejecutores falsos en `tests/fakes.py`.

### Reparto y ejecución del trabajo

- `scripts/orchestrate.py`: reparto, delegación, mediciones, permisos y el control por el que pasa toda llamada a un modelo.
- `scripts/router.py`, `scripts/repo_fingerprint.py` y `settings/recipes.yml`: deciden, antes de empezar, a qué repositorio y carpeta se refiere una petición. También eligen la receta y la herramienta del equipo para cada capacidad. En Claude Code, `hooks/route_prompt.py` añade la decisión a la petición.
- `scripts/plan_autopilot.py`, `scripts/planner.py` y `scripts/plan_contract.py`: convierten una instrucción en un plan válido. Planifica el modelo de Claude más pequeño que baste, o uno local. Un único contrato corrige, repara y valida el borrador.
- `scripts/execute.py`, `scripts/scheduler.py`, `scripts/resources.py` y `scripts/workplan.py`: el ciclo de ejecución. Varias tareas avanzan a la vez en sus propios worktrees, con límites de recursos. Los resultados se unen de uno en uno.
- `scripts/control.py`: el panel local que muestra y dirige ese trabajo.
- `scripts/workqueue.py`: la cola entre la máquina virtual remota del dueño y su portátil. Allí se hace el trabajo de procesador y aquí el de tarjeta gráfica.

### Modelos y consumo

- `scripts/usage.py`: los tokens, los trozos de texto que procesa un modelo, de cada llamada en un mismo formato. También el costo completo de cada tarea, con intentos y revisiones. Más detalle en `docs/014-token-use.md`, en inglés.
- `scripts/bench_tasks.py`: las tareas de prueba inventadas y el código que las califica.
- `scripts/providers.py`: una sola conexión para proveedores con una API compatible con OpenAI. Lista modelos, revisa la cuenta, envía peticiones y nombra cada fallo.
- `scripts/analyze.py`: el análisis nocturno. Encuentra los modelos del equipo y de cada proveedor, prueba los permitidos y escribe el informe.

### Datos, configuración y textos

- `scripts/preserve.py`, `scripts/safe_patch.py`, `scripts/memory.py`, `scripts/recall.py` y `scripts/learnings.py`: protección de datos, parches comprobados, memoria local que busca por palabras y por significado, notas recordadas y aprendizaje automático que vuelve a `standards` desde todos los repositorios.
- `settings/`: las decisiones guardadas como datos. `settings/orchestration.yml` tiene el reparto, la privacidad y el costo, `settings/models.yml` los ajustes y límites de los modelos y `settings/providers.yml` los proveedores remotos. `settings/mcp/catalog.yml` tiene los servidores MCP, que conectan la IA con otras herramientas, y `settings/opencode/` la configuración de OpenCode.
- `skills/`: el original de las skills. `agents/` y `hooks/` se publican con ellas.
- `prompts/`: textos para herramientas de IA que no tienen skills.
- `docs/`: el estándar explicado en orden de lectura.

## Por dónde empezar a leer

Empieza por `README.md` y sigue con `docs/000-philosophy.md`, que tiene [versión en español](000-philosophy.es.md).

Para el código, abre `scripts/standard.py` en `main` y sigue la orden `check` hasta `run_check`. Allí están todas las reglas que se comprueban, en el orden en que se ejecutan.

Para el reparto del trabajo, lee `gate` y `route` en `scripts/orchestrate.py` junto a `settings/orchestration.yml`.

## Ejecutarlo y comprobarlo

```
pip install pyyaml
python scripts/standard.py selftest
python -m unittest discover -s tests
python scripts/verify.py --level standard
```

- `selftest` crea un repositorio por perfil y lo revisa.
- Las pruebas de `tests` cubren los programas.
- `verify.py` ejecuta las dos cosas, los ataques de prueba y los revisores de código que encuentre, y escribe un informe. Añade `--level deep --live` para probar también los ejecutores del equipo.

## Qué no cubre

- El estándar no construye ni despliega un proyecto. Comprueba la estructura, la intención y lo que debe contener un pull request.
- Los hooks y los subagentes, los ayudantes que abre la IA, funcionan en Claude Code (`hooks/hooks.json`) y en Antigravity (`hooks/antigravity_hook.py`, con `standard.py antigravity-plugin`). En ambos, los agentes en paralelo y la IA local se usan de principio a fin sin preguntar. En OpenCode, las comprobaciones son órdenes que ejecuta el agente.
- Un worktree separa los archivos de un agente delegado, pero no lo aísla del sistema. El agente aún puede llegar a la red y a otras carpetas del usuario.
- Ninguna conexión con un proveedor se probó contra su servicio real. Se probaron contra un servidor falso.
- La planificación, la revisión profunda y la dirección visual no tienen todavía una prueba para medir modelos. Por eso ningún modelo gratuito puede ganarse esas tareas.
