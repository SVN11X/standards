[Read this page in English](003-autopilot-and-hooks.md)

# 003. Autopiloto, hooks y modelos

El autopiloto permite que la inteligencia artificial (IA) trabaje un plan completo sin que estés presente. Los hooks son programas que se activan solos y frenan los errores graves.

## Cómo trabaja el autopiloto

1. La skill `repo-improve`, una guía de trabajo para la IA, escribe cada mejora como una tarea corta en `docs/improvement-plan.md`.
2. El plan se revisa. El resultado puede ser hacerlo, hacerlo con recortes o rechazarlo.
3. El dueño lo aprueba una sola vez.
4. Cada tarea pasa a un subagente, un ayudante que empieza con la conversación limpia. La sesión sigue hasta que no queda nada pendiente.
5. Lo que necesita al dueño se marca como BLOCKED (bloqueado) y se reúne para el final.
6. Al cerrar, se actualizan los supuestos, las decisiones y los objetivos. También se proponen cambios de preferencias según las correcciones del dueño.

## Qué hacen los hooks

Los hooks hacen cumplir lo que un texto no puede:

- Preguntan antes de fusionar, desplegar o borrar.
- Impiden guardar un commit, un cambio en la historia, mientras la revisión falle.
- Se detienen si alguien escribe un secreto, como una contraseña.
- Recuperan las reglas cuando la conversación se resume.
- Avisan al dueño.

## Qué modelo hace cada cosa

| Trabajo | Modelo |
| --- | --- |
| Planificar | Opus |
| Ejecutar | Sonnet |
| Pasos mecánicos | Haiku (`standard-runner`) |
| Revisiones profundas | Opus (`deep-reviewer`) |

Planificar con Opus y ejecutar con Sonnet se llama `opusplan`. `settings/claude-managed-settings.json` lo deja como opción inicial.

## Tareas para modelos gratuitos o locales

- `repo-improve` pregunta a `scripts/orchestrate.py route` quién hace cada tarea aprobada. Las de riesgo verde pasan a OpenCode u Ollama con `orchestrate.py delegate`.
- Esa orden trabaja en un worktree, una copia de trabajo aparte, y comprueba el resultado por sí misma. El detalle está en `005-verification-and-orchestration.md`, en inglés.
- Las órdenes `/next-item` y `/fix-check`, que instala `scripts/setup-opencode.ps1`, también se pueden usar a mano.
- El autopiloto de Claude Code funciona solo cuando el dueño lo pide, o en repositorios con código de trabajo o de clientes.
- En OpenCode no funciona ningún hook. Por eso su configuración pregunta antes de guardar y enviar cambios.
- Los modelos gratuitos guardan lo que envías. Úsalos solo en repositorios personales.

## Costumbres que ahorran

La IA cobra o limita por tokens, los trozos de texto que lee y escribe. Para gastar menos:

- Si una respuesta sale mal, vuelve atrás y reescribe el mensaje. En Claude Code pulsa Esc dos veces.
- Muestra una captura de pantalla en lugar de describir un problema visual.
- Usa `/clear` entre tareas que no tienen relación.
- Mantén activo el estilo breve de `settings/output-style-concise.md`.

## Por qué un agente pregunta, y qué puedes cambiar

Tres cosas distintas detienen a un agente. Solo la primera vive en este estándar.

### 1. El hook de permisos de este estándar

Es `hooks/guard.py`.

- **Pregunta antes de:** un envío forzado, `git reset --hard`, `git clean`, `git branch -D`, un borrado de carpetas completas, un despliegue y la publicación de un paquete. También ante un secreto, un borrado en la nube o en un clúster, `ollama pull` y `orchestrate.py consent`.
- **Solo se cambia aquí:** si un hook responde que hay que preguntar, se pregunta aunque una regla de la configuración permita la orden.
- **No pregunta por:** borrar dentro de una carpeta temporal o del worktree de una delegación, ni por una rama `delegate/<run>` que él creó. Tampoco por `git worktree remove` ni por `git branch -d`, que se niega a borrar una rama sin fusionar.
- **Bloquea un commit** solo por errores en los archivos de ese commit. Un archivo suelto que añadas mientras tanto ya no bloquea un cambio distinto.
- **Fusiones:** `gh pr merge` pasa a `merge_when_green.py` cuando el dueño ya permitió fusionar.

### 2. El modo automático de Claude Code

Un clasificador revisa acciones como fusionar en una rama `main` pública o cambiar el origen de Pages, el servicio de sitios web de GitHub.

- Una regla precisa en la configuración del usuario se aplica antes que el clasificador. En Windows está en `%USERPROFILE%\.claude\settings.json`.
- Una regla amplia, como `Bash(python*)`, se descarta en el modo automático.
- Copia en una regla la orden exacta que ejecutó el agente. Por ejemplo, la ruta de `merge_when_green.py` que muestra el hook.
- `autoMode.allow`, en el mismo archivo, suaviza una acción de rutina que el clasificador marca una y otra vez.
- La ventana `/permissions` muestra las reglas y de qué archivo viene cada una. Su pestaña de bloqueos recientes aprueba una acción una sola vez.

### 3. Las instrucciones del dueño

Por ejemplo: "antes de mover, renombrar o borrar archivos, muéstrame el plan y espera". Solo el dueño las cambia.

Hay una versión que conserva la seguridad. Los archivos que ya existían necesitan un plan. Los que creó la propia tarea se borran y se informa.

## Qué decide siempre el dueño

- Despliegues y secretos.
- Envíos forzados.
- Borrados de carpetas completas fuera de las temporales.
- Cambios en los workflows, las tareas automáticas de GitHub.

`python scripts/orchestrate.py consent --merge-workflows when-green` permite que `merge_when_green.py` fusione un cambio de workflow con todas las pruebas aprobadas. El cambio sigue esperando si añade una línea que llega a secretos, a permisos de escritura o a los eventos que los usan. Los archivos de despliegue y de secretos siempre esperan.

Fuentes: https://code.claude.com/docs/en/permissions y https://code.claude.com/docs/en/auto-mode-config.
