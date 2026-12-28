[Read this page in English](hooks.md)

# Referencia de hooks

El detalle completo de la carpeta `hooks/`. Si es tu primera vez, empieza por la introducción: [hooks/README.md](../../hooks/README.md).

![Tres momentos: antes de una orden riesgosa pregunta, al guardar un archivo busca contraseñas y cuando te necesita suena un aviso.](../images/hooks.es.svg)

Un hook es un pequeño programa que Claude Code ejecuta en momentos fijos. Por eso sus reglas se cumplen aunque el agente, el asistente de inteligencia artificial (IA), las olvide. Estos hooks se publican con el complemento de skills, que son guías de trabajo para la IA.

## Palabras que vas a encontrar

| Palabra | Qué significa |
| --- | --- |
| Sesión | Una conversación con la IA, desde que se abre hasta que se cierra |
| Subagente | Un ayudante que la IA abre para hacer una parte del trabajo |
| Delegar | Pasar una tarea a otro modelo, gratuito o instalado en tu equipo |
| Commit | Un cambio guardado en la historia del proyecto |
| Compactación | El resumen que hace la IA cuando la conversación ya no cabe en su memoria |
| Caché | Texto que el proveedor ya procesó y que cuesta menos volver a usar |
| Worktree | Una copia de trabajo aparte del mismo repositorio |

## Al empezar una sesión

### `session_probe.py`: qué hay en este equipo

- **Cuándo:** al abrir una sesión en un repositorio con `.standard.yml` o en el repositorio del propio estándar.
- **Qué hace:** dice qué programas y modelos pueden trabajar en este equipo, y cómo repartirles tareas. Solo mira, y tarda alrededor de un segundo.
- **Además:** inicia `scripts/free_models.py renew --if-due` en segundo plano. Ese programa renueva la revisión de los modelos gratuitos con la página oficial de OpenCode.
- **Para apagar esa renovación:** `STANDARDS_NO_RENEW=1`.

## Con cada mensaje tuyo

### `route_prompt.py`: por dónde empezar

- **Cuándo:** con cada mensaje. Actúa si pides trabajo, una revisión, una configuración o una publicación dentro de un repositorio.
- **Qué hace:** añade la carpeta, la receta de trabajo, la herramienta para cada capacidad, la forma de comprobar el resultado y el permiso necesario. A una pregunta no le añade nada, y nunca bloquea un mensaje.
- **Si escribes "Continúa", "sigue" o "retoma":** inicia una pasada de `scripts/supervisor.py` en segundo plano. Solo retoma planes que ya habían empezado.
- **Para apagar esa pasada:** `STANDARDS_NO_SUPERVISOR=1`.
- **Más detalle, en inglés:** `docs/011-request-router.md`.

### `cache_notice.py`: aviso de costo

- **Cuándo:** antes de un mensaje y cuando el agente se detiene.
- **Qué hace:** avisa si el mensaje empieza con la caché vencida. También dice la causa probable cuando la caché no se aprovechó. Usa el consumo que el proveedor anota en el registro local de la conversación.
- **Cuánto dura la caché:** lo lee del registro. Es una hora si las respuestas recientes guardaron entradas de una hora, y 5 minutos en otro caso. `STANDARDS_CACHE_TTL_MIN` fija otro valor.
- **Qué no cuenta:** los mensajes `<synthetic>` del propio Claude Code, como el aviso de límite de uso.
- **Origen de la idea:** el monitor de caché de jcode.

## Antes de una acción

### `guard.py`: pide permiso

- **Cuándo:** antes de cada orden de `Bash` o `PowerShell`, las dos terminales.
- **Pregunta antes de:** desplegar, forzar un envío a GitHub, reescribir la historia, borrar en masa fuera de las carpetas temporales, publicar paquetes y cambiar secretos. También antes de borrar o publicar modelos locales, y de cambiar el permiso de privacidad o de OpenCode.
- **Fusiones, es decir, aceptar un cambio en el proyecto:** pregunta si `when-green` está apagado. Si las permitiste con `orchestrate.py consent --merge when-green`, desvía `gh pr merge` a `scripts/merge_when_green.py`.
- **No pregunta por:** instalaciones locales de rutina, `ollama pull` ni borrar una rama `delegate/<run id>` que tiene su registro en `~/.standards/runs`.
- **Bloquea:** `git commit` mientras la revisión del estándar falle en ese repositorio.

### `install_gate.py`: revisa antes de instalar

- **Cuándo:** antes de cada orden de `Bash` o `PowerShell`.
- **Impide:** instalar una skill de terceros desde internet, o desde una carpeta sin una auditoría guardada.
- **Pregunta:** al instalar la carpeta ya auditada, y al añadir un complemento o un servidor MCP, que conecta la IA con otra herramienta.
- **Deja pasar:** los repositorios del dueño.
- **Qué órdenes cubre:** `npx skills`, `claude plugin`, `claude mcp`, `gemini extensions`, `git clone`, y las copias, enlaces y descargas hacia carpetas de agentes.
- **Límite:** lee órdenes. No ve un programa que instala por su cuenta ni un archivo escrito con las herramientas de edición.

### `model_gate.py`: evita gastar de más

- **Cuándo:** antes de abrir un subagente (`Agent`/`Task`/`invoke_subagent`) y antes de escribir archivos directamente. Funciona en Claude Code y en Antigravity.
- **Qué hace con los subagentes:** si uno genérico no indica modelo, en Claude Code le asigna Haiku o Sonnet. Si pide el modelo principal (Opus o Neon), lo bloquea y propone un nivel de modelo explícito o un agente más barato: `repo-scout`, `delegate-runner`, `standard-runner` o `item-worker`.
- **Qué hace con las tareas pequeñas:** cuando a `docs-small` o `edit-small` le corresponde OpenCode, Colibri u Ollama, sugiere delegar una vez por ventana de sesión. Da la orden exacta de `orchestrate.py delegate`.
- **Por qué no atasca el trabajo:** el segundo intento siempre pasa. Así no se traban una delegación fallida ni un cambio de riesgo amarillo o rojo.
- **Para apagarlo:** `STANDARDS_MODEL_GATE=0`.

### `skill_gate.py`: usa la guía adecuada

- **Cuándo:** con cada mensaje, a través de `route_prompt.py`. También antes y después de escribir archivos, después de `Skill` y `Agent`, y en `Stop`, cuando el agente va a terminar.
- **Qué hace:** consigue que se usen la skill y el agente de pruebas adecuados sin que los nombres. Dice qué skill corresponde y detiene la primera edición directa hasta que se cargue.
- **Si cambió una página o una ventana:** pide una vez usar `web-tester` o `desktop-tester`.
- **Límite:** un segundo intento siempre pasa, porque un hook no puede iniciar una skill ni juzgar si es la adecuada.
- **Para apagarlo:** `STANDARDS_SKILL_GATE=0`.
- **Fuente:** https://code.claude.com/docs/en/hooks.

## Después de una acción

### `secret_scan.py`: busca contraseñas

- **Cuándo:** después de escribir un archivo.
- **Qué hace:** detiene al agente si el archivo contiene ahora una credencial, como una contraseña o una clave. Así la mueve a una variable de entorno, un valor que se guarda fuera del código.

### `shift_notice.py`: avisa si otro cambió el archivo

- **Cuándo:** después de leer o escribir un archivo.
- **Qué hace:** recuerda en `~/.standards/shift.db` qué archivos leyó cada sesión. Si otra sesión cambia uno después, avisa a la primera. Sirve en la misma carpeta de trabajo y entre worktrees del repositorio.
- **Para apagarlo:** `STANDARDS_SHIFT_NOTICE=0`.
- **Origen de la idea:** el grupo de agentes de jcode.

### `learn_capture.py`: aprende de los errores

- **Cuándo:** después de `Bash`/`PowerShell`/`run_command` y en `Stop`. También cuando el reparto de peticiones detecta que falta una capacidad.
- **Qué guarda:** en `~/.standards/learnings.sqlite` anota los errores que se repiten y las herramientas que faltan, sean servidores MCP o proveedores de una receta.
- **Al terminar:** recoge poco a poco las ejecuciones fallidas y las pérdidas grandes de caché.
- **Además:** registra las delegaciones activas para `model_gate.py`.
- **Para apagarlo:** `STANDARDS_AUTO_LEARN=0`.

## Cuando la conversación se resume

### `reinject.py`: recuerda las reglas

- **Cuándo:** después de una compactación.
- **Qué hace:** vuelve a poner en la conversación las reglas clave de `AGENTS.md` y el estado del plan.

### `context_log.py`: mide lo que se añade

- **Cuándo:** lo usan `route_prompt.py` y `reinject.py`.
- **Qué hace:** anota en `~/.standards/context.jsonl` cuántos caracteres añade cada hook.
- **Cómo ahorra:** si la sesión ya tiene una decisión, la resume en una línea corta. Tampoco repite una nota ya vista. Esto dura hasta una compactación o seis horas.
- **Para ver la suma:** `python scripts/usage.py context`.
- **Más detalle, en inglés:** `docs/014-token-use.md`.

## Cuando te necesita o va a terminar

### `notify.py`: te llama

- **Cuándo:** cuando Claude Code te necesita.
- **Qué hace:** reproduce un sonido corto.

### `autopilot.py`: sigue hasta acabar el plan

- **Cuándo:** cuando el agente está a punto de detenerse.
- **Qué hace:** mientras exista el archivo `standard-autopilot` en la carpeta de git, la sesión sigue trabajando en `docs/improvement-plan.md`.
- **Dónde está ese archivo:** lo dice `git rev-parse --git-path standard-autopilot`, también en worktrees enlazados.
- **Para apagarlo:** borra ese archivo.

## Límites conocidos

- **Sesiones que abre otra sesión.** En Claude Desktop con Claude Code 2.1.326, si una sesión abre otra con `start_session`, la nueva carga las skills pero no ejecuta ningún hook. No recibe contexto al empezar ni con su primer mensaje, y tampoco con los mensajes de otras sesiones.
- **Cómo se comprobó.** Se vio el 2026-11-18. Esa sesión no dejó registro en `~/.standards/router/tasks`. En la misma carpeta, `claude -p` sí ejecutó `session_probe.py` y `route_prompt.py`.
- **Qué falta comprobar.** No se revisó si allí funcionan los hooks de las herramientas: `guard.py`, `secret_scan.py` y `shift_notice.py`.
- **Sesiones que abres tú.** Si tú la abres y escribes en ella, los hooks sí se ejecutan.
- **Qué hacer.** La sesión que abre otra debe incluir en el encargo lo que añadirían los hooks: la decisión de `python scripts/router.py route "REQUEST" --cwd DIR` y las reglas de `AGENTS.md` que importan para la tarea.

[Volver a hooks](../../hooks/README.md)
