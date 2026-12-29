[Read this page in English](010-multiagent-autopilot.md)

# 010. Piloto automático con varios agentes

Una instrucción en palabras sencillas se convierte en un plan validado. Varios agentes (asistentes de inteligencia artificial, IA, que hacen tareas) trabajan en él a la vez. Cada uno usa un worktree (una copia de trabajo aparte del mismo repositorio). Al final sale un solo pull request (una propuesta de cambios que se revisa antes de unirla). `standards` coordina todo como un proceso normal. A Claude se le pregunta una vez, por el plan, y ninguna sesión de Claude queda abierta mientras se hace el trabajo.

Esto amplía `docs/007-autonomous-execution.md` y `docs/009-natural-language-autopilot.md`. Todas las reglas de costo, privacidad, revisión y merge (unir los cambios a la rama principal) de esos documentos siguen vigentes.

## Dos niveles

| Nivel | Quién | Qué hace | Qué nunca hace |
| --- | --- | --- | --- |
| Planificación | Claude Haiku, Sonnet u Opus mediante una sola llamada `claude -p`, o el planificador local de Ollama | Redacta el plan en formato JSON | Editar código, ejecutar comandos, revisar unidades, consultar el estado |
| Ejecución | OpenCode con los modelos gratuitos que marcó el dueño, modelos locales de Ollama mediante OpenCode, Colibri | Edita archivos en su propio worktree | Elegir su comando de prueba, hacer commit (guardar un cambio en el historial), hacer push (subirlo), hacer merge |

Entre los dos hay código sin modelo de IA. Es el contrato del plan, el planificador de turnos, los grupos de recursos, las verificaciones, la cola de integración y el monitor.

## Roles y quién los cumple

Ningún rol recibió un modelo nuevo si un programa o una herramienta existente ya hacía el trabajo.

| Rol | Quién lo cumple | Usa un modelo |
| --- | --- | --- |
| Agente de planificación | `scripts/planner.py` elige la categoría, `scripts/plan_autopilot.py` pide el borrador | Una llamada por plan |
| Explorador del repositorio | `select_inventory` en `scripts/plan_autopilot.py` (una lista ordenada de archivos), `agents/repo-scout.md` para una pregunta dentro de Claude Code | No. El subagente (un agente auxiliar) funciona con Haiku |
| Agentes de implementación | `orchestrate.delegate_opencode`, un worktree y una rama (línea de trabajo aparte) por unidad | Sí, gratuito o local |
| Agente de pruebas | Quien llama ejecuta el comando de prueba permitido en el worktree de la unidad | No |
| Agente de revisión | `scripts/review.py`, un modelo distinto del autor | Sí, local |
| Agente de seguridad | Alcance, archivos protegidos y patrones de `hooks/secret_scan.py` sobre las líneas que añadió una unidad | No |
| Agente de integración | `Executor.take` (un cherry-pick, copiar un commit, a la vez) y `publish` en `scripts/plan_autopilot.py` | No |
| Agente de monitoreo | El registro de eventos y el archivo de estado de cada plan, leídos por `scripts/control.py` | No |

## Elegir el planificador

`scripts/planner.py` puntúa la petición con un programa. Mira su longitud, las palabras de diseño fuera de rutas de archivo, las palabras de riesgo y los puntos enumerados. También cuenta cuántas carpetas nombra. Las reconoce por una ruta, por el nombre de la carpeta o por un nombre de archivo único entre los registrados. El tamaño del repositorio no cambia la puntuación. La puntuación elige una categoría de `planning.tiers` en `settings/orchestration.yml`.

| Categoría | Modelo | Cuándo se elige |
| --- | --- | --- |
| light | Haiku | Puntuación menor que `complexity.medium_at` (3) |
| medium | Sonnet | Puntuación de 3 a 5 |
| advanced | Opus | Puntuación de `complexity.advanced_at` (6) o más |

- Una petición nunca pasa por las tres. La redacta una sola categoría.
- `--planner haiku`, `sonnet` o `local` siempre se respeta. Si la petición puntúa menos, `--planner opus` baja a la categoría de la puntuación. La excepción es que `--opus-reason "..."` dé el motivo, que se guarda en el plan.
- Un borrador que sigue sin ser válido tras su reparación sube una categoría, una sola vez (`max_escalations`). Esa subida llega a Opus solo cuando `opus_on_block` es verdadero. Ahora es falso.
- Se ejecuta una sola llamada de planificación con Opus a la vez (`opus_max_concurrent`, un archivo de bloqueo en `~/.standards`).
- Claude pasa por el mismo control que cualquier otra petición. Una carpeta `work` necesita el consentimiento del dueño. Una carpeta `restricted` y los modos de costo `local-only` y `free-strict` nunca llegan a Claude. En esos casos redacta el plan el planificador local de Ollama.
- La llamada usa la suscripción de Claude Code. `ANTHROPIC_API_KEY` se quita de su entorno, así que una clave que esté definida nunca genera cobros. La herramienta de línea de comandos muestra un costo, que se anota como `reported_cost_usd`. Es el precio de la llamada en la API, no un cobro.

`python scripts/planner.py doctor` muestra la versión instalada de Claude Code y qué opciones adicionales ofrece. Solo se usan las que aparecen en esa lista.

## Un solo contrato para el plan

`scripts/plan_contract.py` es la única fuente para el prompt (el texto que se envía a la IA). También lo es para el lector, el normalizador, el validador y el control de reparación. El prompt enumera los tipos de tarea, los límites y las rutas protegidas que el validador hace cumplir.

1. `parse` corrige solo la sintaxis: un bloque de código, texto alrededor del objeto, comas finales. Una respuesta cortada es un problema, nunca se adivina.
2. `normalize` revisa en una sola pasada todos los campos de cada unidad e informa todos los problemas juntos.
3. El programa aplica, sin llamar a ningún modelo, las correcciones que no pueden ampliar nada:

| Problema | Corrección |
| --- | --- |
| `risk` no es verde, amarillo ni rojo | Una palabra conocida pasa a su nivel (`low`, `medium`, `high`). Cualquier otra cosa pasa a `red` |
| Un texto donde va una lista (`allowed`, `criteria`, `depends_on`) | Una lista de un elemento |
| `criteria` bajo `acceptance`, entradas vacías, entradas de más de 500 caracteres | Se suben de nivel, se quitan, se recortan |
| `task_type` con otras mayúsculas o con `_` | Se normaliza. `fix` y `docs` pasan a `fix-test` y `docs-small` |
| Ruta con `\` o con `./` al inicio, una ruta repetida | Se reescribe, se quita |
| Una entrada de `new_files` que falta en `allowed` | Se añade. El alcance de una unidad son las dos listas, así que no se mueve ningún límite |
| Falta `title` | La primera línea del objetivo |
| `depends_on` se nombra a sí misma o a una unidad desconocida | Se quita |
| Falta `depends_on` | La unidad espera a la anterior |
| Un ciclo | Se quita su enlace hacia una unidad posterior. Gana el orden del plan |
| Claves que el contrato no conoce (`test`, `budgets`) | Nunca se copian. La prueba y los presupuestos vienen del programa |

4. Lo que queda va a un modelo una sola vez, en un mensaje que nombra todos los problemas. Haiku repara un borrador de Claude y el modelo local repara el suyo. Opus nunca repara una estructura.
5. `guard` rechaza el borrador reparado si cambió un campo que no se había nombrado, se añadió una ruta o cambió el número de unidades.
6. El borrador se rechaza antes de cualquier reparación si tiene una ruta insegura (`..`, absoluta, `.git`, oculta, un patrón con comodines). También si tiene más de 8 unidades o más de 5 archivos por unidad.
7. Un plan que sigue sin ser válido no ejecuta nada.

`python scripts/plan_contract.py check DRAFT.json` muestra las correcciones y los problemas pendientes de un borrador.

## Orden de ejecución

`scripts/scheduler.py` mantiene una cola de unidades listas en lugar de tandas.

- Una unidad empieza cuando pasaron sus dependencias, hay un puesto libre en su grupo y ninguna unidad en curso comparte un archivo con ella. No espera al resto de una tanda.
- Una unidad cuya dependencia no pasó se omite. Las unidades independientes siguen.
- `concurrency` en `settings/orchestration.yml` guarda los límites. Son `max_parallel` (5), `pools.remote_free` (2), `pools.local` (1) y `tests` (1). El primero es también el número de agentes que una sesión debe iniciar a la vez. `--parallel N` cambia ese primer límite para una sola ejecución.
- Un grupo pierde un puesto cuando una unidad alcanza un límite de uso del proveedor. Lo recupera después de que pasen `grow_after` unidades seguidas.
- Una unidad lista que no consigue puesto en `stall_s` queda bloqueada con ese motivo.

## Esta máquina

Los límites se ajustan a un procesador de 4 núcleos, 64 GiB de memoria RAM y una tarjeta gráfica de 6 GiB.

- Un solo modelo local a la vez (`pools.local: 1`), para que dos modelos nunca compitan por la tarjeta.
- Antes de que empiece una unidad local, `scripts/resources.py` mide la memoria gráfica libre. Si está por debajo de `local_min_free_vram_mib` y Ollama no tiene ya cargado ese modelo, la unidad espera.
- Una unidad en espera pasa a un modelo remoto gratuito solo si `route()` puso uno como alternativa. `route()` solo enumera lo que pasó el control de costo y privacidad, y `delegate_opencode` vuelve a consultar ese control. El código de trabajo y el restringido se quedan en local y esperan.
- Una sola batería de pruebas a la vez (`tests: 1`), para que una batería pesada no compita con un modelo local por el procesador.
- Una unidad de Colibri nunca pasa a otro modelo y no se descarga nada.

## Worktrees, conflictos y recuperación

- Cada unidad trabaja en su propia rama y worktree. La rama de integración `execute/<plan_id>` recibe un cherry-pick a la vez.
- Solo se hace commit de los archivos que cambió el agente. Los archivos que dejan las pruebas no se incluyen.
- Un conflicto en el cherry-pick hace fallar esa unidad, se cuenta en `metrics.collisions` y conserva su rama y su worktree.
- El estado se guarda después de cada transición. Una unidad revisada y con commit se guarda como `reviewed` antes de integrarse. Así, un reinicio la integra sin ejecutar otra vez el agente. Una unidad que quedó en `running` se ejecuta de nuevo y su worktree anterior aparece en `orphans`.
- `execute.py clean` quita un worktree solo si está limpio y su commit está integrado, y nunca con `--force`. Todo lo demás se conserva y se nombra. En este código no existe `reset --hard`, `git clean` ni push forzado.
- `execute.py pause` detiene las asignaciones nuevas y deja terminar las unidades en curso. `unpause` y `resume` continúan. `cancel --unit ID` detiene una unidad y conserva su worktree.

## Pull request y verificaciones

`publish --publish pr` sube la rama de integración y abre un pull request con las secciones que exige su contrato. Después sigue las verificaciones con `gh pr checks`.

- Una verificación fallida recibe como máximo `budgets.max_ci_fix_attempts` (1) unidades de corrección. Una unidad de corrección solo puede cambiar los archivos que declaró el plan, con el riesgo más alto del plan. Lee el registro del fallo como datos no confiables. Su commit va al mismo pull request.
- Si las verificaciones siguen fallando, el pull request queda abierto y sin unir.
- `--publish auto-merge` es el merge automático propio de GitHub. Necesita unidades en verde, una revisión `pass` de cada una, verificaciones obligatorias estrictas y una rama base que no haya cambiado. Nunca usa `--admin`.
- `--no-watch-ci` termina en cuanto existe el pull request.

## Standards AI Control

`python scripts/control.py serve` tiene una vista Autopilot.

- Muestra los agentes activos y, de cada unidad, el modelo, el proveedor, el estado y el tiempo transcurrido. También de qué depende y qué espera, los límites de los grupos y el trabajo hecho y pendiente. Además, las métricas, el pull request con sus verificaciones y lo que necesita al dueño.
- Permite crear un plan a partir de texto con el planificador elegido, e iniciarlo o reanudarlo. También iniciarlo y abrir un pull request, pausar y permitir nuevas asignaciones y cancelar una unidad. La página no ofrece el merge automático.
- Los registros y los eventos aparecen plegados por defecto.
- Una unidad cuenta como terminada solo cuando su estado dice `passed`. Un agente que dejó de responder sigue en `running`.
- Leer la página no consulta a ningún modelo. Lee `~/.standards/plans`, `~/.standards/executions/<plan_id>.json` y `<plan_id>.events.jsonl`.

## Comandos en Windows PowerShell

Ejecútalos en el repositorio de destino, en un `main` limpio.

```powershell
python C:\my_drive\Portafolio\standards\scripts\plan_autopilot.py plan --repo . --instruction "Add a median function to mathutil.py with a test"
```

```powershell
python C:\my_drive\Portafolio\standards\scripts\plan_autopilot.py go --repo . --instruction "Add a median function to mathutil.py with a test" --publish pr --detach
```

```powershell
python C:\my_drive\Portafolio\standards\scripts\execute.py status "$HOME\.standards\plans\auto-EXAMPLE.json"
```

```powershell
python C:\my_drive\Portafolio\standards\scripts\plan_autopilot.py run "$HOME\.standards\plans\auto-EXAMPLE.json" --repo . --publish pr
```

`go --detach` regresa de inmediato con el id del proceso y la ruta del registro. La misma petición sobre el mismo commit reutiliza el plan guardado y no vuelve a consultar al planificador.

## Qué se registra

Por unidad, en el estado y en `execute.py report`: modelo, ejecutor, canal, estado, intentos y código de fallo. También segundos totales, del agente, de pruebas y de espera del puesto de pruebas. Además, verificaciones, revisión y commit.

Por plan, bajo `metrics`: segundos totales, unidades a la vez (límite y máximo) y máximos y cambios de los grupos. También segundos esperando puestos y de integración, conflictos y reintentos. Además, memoria RAM y gráfica antes y después.

Por llamada de planificación, en el plan y en `~/.standards/telemetry.jsonl`: modelo y segundos. También tokens (trozos de texto que procesa la IA) de entrada y de salida, tokens por segundo y costo informado.

Un valor que nadie informó queda en null. OpenCode no informa el tiempo de preparación de la entrada ni los tokens de un agente de programación, así que no se registran.

## Mediciones

Las dos ejecuciones se hicieron el 2026-11-15 en un contenedor Linux en la nube con 4 procesadores, Python 3.13 y Claude Code 2.1.325. Repítelas en tu máquina con los comandos que se muestran.

### Planificador de turnos, secuencial frente a paralelo

`python scripts/bench_parallel.py --units 6 --latency 2.0 --test-s 0.3 --levels 1 2 3 4`

Seis unidades, cinco independientes y una que espera a la primera. Los agentes son simulados: un proceso que espera 2 s y edita su archivo. Los worktrees, las verificaciones, el comando de prueba, el paso de revisión y la integración usan el código real.

| Unidades a la vez | Total s | Aceleración | Fallidas | Conflictos | Reintentos | Espera del puesto de pruebas s |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 15.37 | 1.00 | 0 | 0 | 0 | 0.00 |
| 2 | 8.05 | 1.91 | 0 | 0 | 0 | 0.31 |
| 3 | 5.86 | 2.62 | 0 | 0 | 0 | 0.95 |
| 4 | 5.51 | 2.79 | 0 | 0 | 0 | 1.92 |

El cuarto puesto aporta poco: se duplica el tiempo de espera del único puesto de pruebas. Esto mide el planificador de turnos con una demora fija de los agentes. No dice nada sobre la velocidad de un modelo, la cuota de un proveedor ni una tarjeta gráfica real.

### De principio a fin con un planificador real

1. `plan_autopilot.py plan` sobre un repositorio pequeño con dos módulos, dos pruebas y un documento. `auto` puntuó la petición como light e hizo una llamada a Haiku: 8.05 s, 836 tokens de salida y 103.85 tokens por segundo. No hizo falta ninguna corrección ni reparación. El plan tenía tres unidades: dos de código independientes y una de documentación que depende de ambas.
2. `bench_parallel.py --plan PLAN.json --repo DIR --levels 1 2` ejecutó ese plan con agentes simulados de 2 s.

| Unidades a la vez | Total s | Aceleración | Aprobadas | Conflictos |
| --- | --- | --- | --- | --- |
| 1 | 6.93 | 1.00 | 3 de 3 | 0 |
| 2 | 4.74 | 1.46 | 3 de 3 | 0 |

En la primera ejecución en paralelo de este plan falló una unidad por un conflicto en el cherry-pick. Las dos unidades habían hecho commit del mismo archivo `__pycache__` que crearon sus pruebas. Ahora `delegate_opencode` hace commit solo de los archivos que cambió el agente, y una prueba lo mantiene así.

Una segunda petición, sobre un clon de este repositorio, nombraba archivos de cuatro carpetas y un esquema. Puntuó medium e hizo una llamada a Sonnet: 14.05 s, 1387 tokens de salida y 98.72 tokens por segundo. Salieron cuatro unidades con sus dependencias, sin correcciones ni reparaciones.

Esa ejecución mostró dos defectos, ambos corregidos con una prueba. Cada palabra de una petición que aparecía en cualquier ruta contaba su carpeta, así que un repositorio grande subía todas las puntuaciones. Además, los tokens de entrada no incluían la parte del prompt guardada en caché (memoria temporal).

### Panel en un navegador

`node tests/web/control.test.mjs` arranca el servidor real con un estado preparado y maneja la vista Autopilot en Chromium mediante Playwright. Pasan doce comprobaciones. Revisan las unidades con estado, modelo, proveedor y dependencias, y los agentes activos. Revisan el pull request y sus verificaciones, el texto mostrado como texto y los eventos plegados. También pausar y permitir, cancelar, y un plan y una ejecución iniciados desde la página. Además, el token (clave de acceso) de la página y todas las vistas sin errores de script. Por último, que no haya desplazamiento lateral a 360 px.

`verify.py` lo ejecuta como `S.control-page` donde existen Node y Playwright.

Su primera ejecución encontró tres defectos, ya corregidos. La página buscaba `plan_autopilot.py` dentro del repositorio que un plan modifica. Abrir un registro impedía que la vista siguiera el estado. La tabla del plan hacía que la página se desplazara de lado en una pantalla estrecha.

## Lo que no se probó aquí

- Agentes de programación reales. El contenedor no tiene OpenCode, Ollama ni Colibri, así que las unidades se ejecutaron con agentes simulados. Todavía falta una ejecución en Windows con los modelos gratuitos y locales del dueño.
- Las llamadas reales a `gh` de `publish`. La creación del pull request, la lectura de verificaciones y la unidad de corrección se probaron con un `gh` falso.
- Windows. Los grupos de procesos, `taskkill` y los lanzadores `.cmd` siguen el código existente, pero solo se ejecutaron en Linux.
- Una llamada a Opus. Se probó su selección, y solo se llamó a Haiku y Sonnet.
- El panel con un plan en vivo. La prueba del navegador lo maneja con un estado preparado, y sus botones de inicio solo se siguieron hasta una ejecución rechazada.

## Funciones de Claude Code que se revisaron

| Función | Se usa | Por qué |
| --- | --- | --- |
| `claude -p` con `--model` y `--output-format json` | Sí | Una llamada, respuesta estructurada con el consumo, termina sola |
| `--tools ""`, `--no-session-persistence` | Cuando la versión instalada las ofrece | El planificador no necesita herramientas y no deja sesión |
| `--max-turns`, `--max-budget-usd`, `--json-schema` | Solo `--max-turns`, cuando aparece en la lista | La versión 2.1.325 ofrece las dos últimas. Una llamada con suscripción no tiene presupuesto que limitar, y el contrato ya valida el JSON |
| Subagentes propios | `agents/repo-scout.md` en Haiku, junto a los que ya existían | Para una pregunta dentro de una sesión de Claude Code. El piloto automático no lo necesita |
| Subagentes y sesiones en segundo plano (`--bg`) | No | El bucle que ejecuta ya es un proceso propio |
| Agent Teams | No | Es experimental y mantendría sesiones de Claude abiertas como trabajadores |

## Verificaciones

```powershell
python -m unittest discover -s tests
```

```powershell
python scripts\verify.py --level standard
```
