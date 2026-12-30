[Read this page in English](015-antigravity.md)

# 015. Aplicación y CLI de Antigravity

SVN11X/standards funciona de forma nativa en la Antigravity Desktop App (la aplicación de escritorio de Antigravity) y en la Antigravity CLI (su herramienta de línea de comandos, `agy`) mediante un paquete de plugin (un complemento que añade funciones) propio, generado por `python scripts/standard.py antigravity-plugin <out_dir>`. El plugin, los hooks (programas que se ejecutan solos en ciertos momentos), los agentes (asistentes de inteligencia artificial, IA, que hacen tareas) y el orquestador (el programa que reparte el trabajo) de Claude Code quedan sin cambios.

## Límite de cumplimiento

Antigravity se integra estrictamente como una superficie de cliente nativa (su propia aplicación, que tú usas) a través de su plugin. Nunca configures Claude Code, `scripts/orchestrate.py`, `scripts/plan_autopilot.py` ni ninguna herramienta de terceros para que invoque `agy -p` sobre el OAuth (inicio de sesión que autoriza sin compartir la contraseña) personal de Google AI Pro.

Cuando OpenCode u `orchestrate.py delegate api` necesiten Gemini, deben usar el proveedor `gemini` de `settings/providers.yml` con `GEMINI_API_KEY` o Vertex AI. `scripts/verify.py` comprueba que `antigravity` nunca aparezca en las tareas ni en los ejecutores de `settings/orchestration.yml`, y que toda entrada de Antigravity en `settings/models.yml` declare `cost: subscription` (costo por suscripción) y `scope: antigravity-native` (uso solo dentro de Antigravity).

## Lo que incluye el plugin

`python scripts/standard.py antigravity-plugin <out_dir>` escribe un paquete autónomo (trae todo lo que necesita):

- `plugin.json`: el manifiesto (el archivo que describe el plugin), que cumple `https://antigravity.google/schemas/v1/plugin.json` (`name`, `displayName`, `version`, `description`, `suggestedPrompts`, `author`, `homepage`, `repository`, `license`, `keywords`).
- `hooks.json`: colocado en la raíz del plugin como se exige a los plugins nativos, invoca `python hooks/antigravity_hook.py <event>` con rutas relativas.
- `hooks/`: `antigravity_hook.py` más los módulos compartidos (`guard.py`, `secret_scan.py`, `session_probe.py`, `route_prompt.py`, `shift_notice.py`, `autopilot.py`, `style.py`, `context_log.py`, `reinject.py`, `model_gate.py`, `learn_capture.py`, `install_gate.py`).
- `skills/`: todos los skills (guías de pasos que el asistente carga para una tarea) incluidos más `/assigned-tasks`, también `repo-setup/standard/` con los scripts (programas), schemas (reglas de formato de los datos), perfiles y ajustes incluidos.
- `agents/`: copias traducidas de `agents/*.md` que usan el frontmatter (los datos de cabecera del archivo) de Antigravity y los nombres exactos de sus herramientas (`view_file`, `find_by_name`, `list_dir`, `grep_search`, `run_command`, `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `send_message`).
- `README.md` y `LICENSE`.

## Hooks

`hooks/antigravity_hook.py` traduce los payloads (paquetes de datos) de Antigravity, escritos en camelCase (nombres unidos con mayúsculas intermedias), a la lógica de los hooks que ya existen, sin duplicar reglas. En la tabla, `allow` significa permitir, `deny` denegar, `force_ask` obligar a preguntar y `continue` continuar. El matcher es el filtro que dice a qué herramientas se aplica el evento.

| Evento | Matcher | Módulo que hay detrás | Salida |
| --- | --- | --- | --- |
| `SessionStart` | ninguno | `session_probe.py`, `model_gate.py`, `learnings.py`, `style.py` | `injectSteps` con `systemMessage` (ejecutores, rutas de modelos disponibles en ese momento, aprendizajes compartidos entre repositorios) |
| `PreToolUse` | `run_command` | `guard.py` | `allow`, `force_ask` o `deny` |
| `PreToolUse` | `invoke_subagent` | `model_gate.py` | `deny` cuando un subagente (agente auxiliar) genérico hereda el modelo principal más potente, si no `allow` |
| `PreToolUse` | herramientas de escritura y edición | `guard.py`, `secret_scan.py`, `model_gate.py` | `deny` ante un bloqueo de SDD (desarrollo guiado por especificaciones), una coincidencia con un secreto (claves o contraseñas), o la primera edición pequeña sin enrutar cuando hay un ejecutor gratuito o local disponible, si no `allow` |
| `PostToolUse` | herramientas de lectura, escritura y edición | `shift_notice.py` (`shift.db`) | Registra las lecturas y los cambios y devuelve `{}` |
| `PostToolUse` | `run_command` | `learn_capture.py` (`learnings.sqlite`) | Marca la delegación activa y captura patrones de errores de comandos que se repiten |
| `PreInvocation` | ninguno | `route_prompt.py`, `model_gate.py`, `shift_notice.py`, `style.py` | Enruta una vez por cada `lastUserInput` que cambió, con `client="antigravity"`, actualiza las rutas de modelos si Ollama despierta, y entrega mediante `injectSteps` los avisos pendientes de `shift.db` y de `peerbox` (el buzón de mensajes entre sesiones) |
| `Stop` | ninguno | `autopilot.py`, `learn_capture.py` | `continue` cuando `fullyIdle` es true, `terminationReason` es `NO_TOOL_CALL` o `model_stop`, `continuationActive` es false y el autopiloto tiene puntos pendientes. En otro caso recoge las ejecuciones nuevas y los fallos de caché (texto reutilizable que hubo que volver a procesar) y devuelve `allow` |

## Modelos (Google AI Pro, `agy 1.5.14`)

Todos los ID (identificadores) nativos están documentados en `settings/models.yml` con `executor: antigravity`, `cost: subscription` y `scope: antigravity-native`.

| Tarea | Modelos recomendados | Notas |
| --- | --- | --- |
| Trabajo diario con varios archivos (planificar y ejecutar) | `gemini-pro-orchestrator-neon` (predeterminado), `gemini-pro-orchestrator-g1-pro` | Planifica con Neon y ejecuta y prueba con Hydrogen para ahorrar cuota (el límite de uso). |
| Razonamiento profundo, arquitectura, revisión crítica | `gemini-4-neon-xhigh`, `gemini-4-neon-high`, `gemini-4-neon-medium`, `gemini-4-neon-low`, `gemini-4-argon-high`, `gemini-4-argon-medium`, `gemini-4-argon-low` | Usa `neon-high` o `neon-xhigh` para planes, auditorías de seguridad y errores difíciles. |
| Ejecución rápida, tareas verdes (de bajo riesgo), pruebas, documentos | `gemini-4-hydrogen-xhigh`, `gemini-4-hydrogen-high`, `gemini-4-hydrogen-medium`, `gemini-4-hydrogen-low`, `gemini-3.8-flash-high`, `gemini-3.8-flash-medium`, `gemini-3.8-flash-low` | Usa `hydrogen-medium` para ediciones rápidas y `3.8-flash-*` como alternativa ligera. |
| Segunda opinión y revisión con otra familia de modelos | `claude-opus-5-5-high`, `claude-opus-5-5-medium`, `claude-opus-5-5-low`, `claude-sonnet-5-5-high`, `claude-sonnet-5-5-medium`, `claude-sonnet-5-5-low`, `gpt-oss-120b-medium` | Útiles para una revisión de código que busca fallos a propósito y para comprobar planes de forma independiente dentro de Antigravity. |

## Niveles de subagentes y `/swarm`

El frontmatter de un subagente de Antigravity solo acepta `model: inherit | flash_lite | flash | pro`, no identificadores de modelo literales. El generador convierte `agents/*.md` así:

- `haiku` (`repo-scout`, `standard-runner`, `delegate-runner`) -> `flash`
- `sonnet` (`item-worker`, `ci-fixer`, `content-auditor`, `web-tester`, `desktop-tester`) -> `pro`
- `opus` (`deep-reviewer`) -> `inherit` (conserva el modelo Neon u Opus de la sesión principal en vez de bajar de nivel)

Cuando una revisión o tarea necesite un identificador literal concreto, como `gemini-4-neon-high` o `gpt-oss-120b-medium`, ejecútala con `/swarm` y fija el modelo ahí.

`delegate-runner` sigue disponible en Antigravity estrictamente para delegar tareas verdes a ejecutores externos locales o gratuitos que admite `scripts/orchestrate.py` (Ollama, OpenCode, Colibri), nunca a `agy`.

## Convivencia con Claude Code

Claude Code y Antigravity pueden trabajar en el mismo repositorio a la vez:

- Los dos leen el `AGENTS.md` generado (`.gemini/settings.json` incluye `"AGENTS.md"`).
- Los dos comparten `~/.standards/shift.db`. Las sesiones de Antigravity guardan su identificador con el prefijo `antigravity-`, así que cada cliente ve las ediciones del otro entre worktrees (copias de trabajo aparte del mismo repositorio).
- Los dos comparten `~/.standards/peerbox.sqlite` en el grupo `@<folder>` del repositorio, registrados como `claude-<folder>-<id6>` y `antigravity-<folder>-<id6>`.
- Los dos comparten `~/.standards/router/tasks` y `~/.standards/style/`.
- En `scripts/router.py`, `client="antigravity"` mantiene `owner="session"`, así que Antigravity nunca intenta lanzar `plan_autopilot.py` (que llama a `claude -p`). En su lugar, `SessionStart`, `PreInvocation` y `reinject` indican a Antigravity que ejecute de inmediato sin preguntar, con subagentes en paralelo (`item-worker` con `workspace: share`, `repo-scout`, `delegate-runner`, hasta `concurrency.max_parallel` a la vez) e IA local mediante `orchestrate.py` (`route --all`, `parallel`, `delegate`, `review.py`) de principio a fin.

## Traspaso de Claude Code a Antigravity

Por política del dueño, Claude Code es el coordinador que planifica y asigna el trabajo, y Antigravity obedece las tareas puestas en cola en `~/.standards/handoff.sqlite` mediante `scripts/handoff.py`:

1. En Claude Code, pon en cola tareas para Antigravity automáticamente y sin preguntar (sin invocar nunca `agy`):

   ```bash
   python <standards>/scripts/handoff.py add --repo . --title "<title>" --task "<details>" --allow "<globs>" --verify "<check>"
   ```
2. Cuando abres Antigravity en ese repositorio, `SessionStart` resume las tareas asignadas pendientes sin ejecutarlas por su cuenta.
3. Inicia la ejecución con `/assigned-tasks` o `"continuar con las tareas asignadas"`. `PreInvocation` carga en orden las tareas abiertas, y Antigravity ejecuta cada una respetando las protecciones de seguridad (`guard`, `secret_scan` y el semáforo de `AGENTS.md`, las reglas que dicen qué se puede hacer sin permiso). El hook `Stop` continúa automáticamente mientras queden tareas abiertas para esa sesión (se detiene tras 2 turnos inactivos seguidos sin avance en la cola), y cada tarea actualiza su estado con:
   - `python <standards>/scripts/handoff.py start <id>`
   - `python <standards>/scripts/handoff.py done <id> --commit <sha> --summary "<result>"`
   - `python <standards>/scripts/handoff.py block <id> --reason "<question>"`
4. Desde tu propia terminal (ventana de comandos), inicia una ejecución interactiva de la CLI directamente con `agy -i "/assigned-tasks"`, o ejecuta el wrapper (un script que envuelve otro comando) reservado al dueño, que termina sin iniciar `agy` cuando no hay tareas en cola:

   ```powershell
   .\scripts\agy-assigned.ps1
   ```
   ```bash
   scripts/agy-assigned.sh
   ```
5. De vuelta en Claude Code, `handoff.py list --repo . --state all` (y el siguiente `SessionStart`) muestra las tareas completadas y las bloqueadas.

## Construir, validar e instalar en Windows

```powershell
.\scripts\install-antigravity.ps1
```
O paso a paso:

```powershell
python scripts\standard.py antigravity-plugin $env:TEMP\standards-antigravity
agy plugin validate --strict $env:TEMP\standards-antigravity
agy plugin install $env:TEMP\standards-antigravity
```
En Linux o macOS, ejecuta `scripts/install-antigravity.sh`. En Windows, si `agy plugin install` falla con `Access is denied` (acceso denegado) mientras la Antigravity Desktop App bloquea un archivo durante el cambio de nombre de la carpeta temporal, `scripts/install-antigravity.ps1` copia el paquete ya validado directamente en `~/.gemini/config/plugins/standards` y lo vuelve a validar ahí. Tanto `scripts/release.ps1` como `scripts/release.sh` actualizan automáticamente el plugin local de Antigravity cuando `agy` está en el `PATH` (la lista de carpetas donde el sistema busca programas), sin impedir la publicación si no está.
