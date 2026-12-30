[Read this page in English](007-autonomous-execution.md)

# 007. Ejecución autónoma

Claude es el planificador, no un ejecutor automático. Escribe un plan de trabajo, el dueño lo inicia a mano y los ejecutores gratuitos o locales hacen el trabajo. Pasan por el mismo control que cualquier otra delegación (entregar una tarea a otro programa o modelo). Este capítulo describe lo que el código hace hoy. La historia del cambio está en `docs/improvement-plan.md` y en `CHANGELOG.md`.

## Qué se ejecuta

```
Owner asks Claude (planner) for a plan  ->  work-plan.json
        |
        v
scripts/execute.py   check | run | status | resume | pause | unpause | cancel | clean | report
        |  workplan.py: validate, order, find conflicts, split
        |  scheduler.py: ready queue, resource pools
        |  orchestrate.py: route() and gate() per unit, health, fallbacks
        |  review.py: a different model reviews the diff
        v
one worktree per unit  ->  cherry-pick into branch execute/<plan_id>
```

El bucle (el programa que recorre las unidades del plan) no sube cambios al servidor, no hace merge (unir cambios a la rama principal) y no abre ningún pull request (una propuesta de cambios que se revisa antes de unirla). Claude no aparece en ninguna entrada `tasks:` de `settings/orchestration.yml`. `plan` y `web-direction` son `planner_tasks`, es decir, tareas del planificador: `route()` responde `planner`, y un plan con una unidad de ese tipo no es válido. `claude` queda solo como ejecutor de banco de pruebas (bench, pruebas que miden lo que sabe hacer un modelo) detrás de una opción explícita. Un tipo de tarea desconocido queda bloqueado hasta que se clasifique.

## Plan de trabajo

`schemas/work-plan.schema.json` es el contrato, la definición de cómo debe ser un plan. `python scripts/workplan.py validate PLAN.json` lo comprueba y `batches PLAN.json` muestra los grupos de unidades que pueden ejecutarse a la vez. Un plan contiene `plan_id`, `goal`, `units` y, de forma opcional, `defaults` (`risk`, `test`), `budgets` (presupuestos, los límites de gasto y tiempo) y `final_regression`. Una unidad contiene `id`, `title`, `task_type`, `goal`, `allowed` y `acceptance` (`test`, `criteria`). Puede contener además `read`, `new_files`, `protect`, `depends_on`, `risk`, `max_input_chars`, `budget` (`timeout_s`) y `context` (texto que el agente lee como datos no confiables). Un agente es un asistente de inteligencia artificial que hace tareas.

`validate` devuelve un problema por cada uno de estos casos:

- un id duplicado, una dependencia desconocida, una unidad que depende de sí misma o un ciclo
- un `task_type` desconocido o de tipo planificador
- un archivo protegido de `settings/orchestration.yml` en `allowed` o en `new_files`
- ni `acceptance.test` ni `defaults.test` cuando el tipo no es de herramientas

Dos unidades se ejecutan a la vez solo cuando ninguna depende de la otra, sus archivos `allowed` expandidos no comparten ninguno y ninguna toca un archivo de uso en serie. Expandir significa convertir los patrones con comodines en la lista de archivos de `git ls-files`. Los archivos de uso en serie son `package.json`, `package-lock.json`, `pyproject.toml`, `requirements*.txt` y `.standard.yml`. Una unidad empieza en cuanto sus propias dependencias pasaron y su grupo de recursos tiene un puesto libre. `execute.py run --parallel N` limita las unidades que corren a la vez, y `concurrency` en `settings/orchestration.yml` guarda los valores por defecto. `docs/010-multiagent-autopilot.md` describe el planificador de turnos.

`split_unit` divide una unidad por archivos, después por criterios de aceptación y después con una propuesta de un modelo que se le pasa como función. Cada candidata se valida con las reglas del plan y debe quedarse dentro de los archivos de la unidad original. Gana la primera válida. Si no hay ninguna, el resultado es `none`. El bucle la llama para una unidad cuya entrada (el texto de la tarea más los archivos que puede tocar) es mayor que su `max_input_chars`. Las partes se ejecutan en orden, cada una en su propio worktree (una copia de trabajo aparte del mismo repositorio). La unidad original pasa solo cuando pasan todas las partes. Una parte fallida hace fallar a la original, mientras las unidades independientes siguen. Una parte se vuelve a dividir solo mientras `budgets.max_split_depth` lo permita (por defecto 1, así que nunca), y si no hay nada válido que dividir, la unidad queda bloqueada. Una unidad de Colibri (un programa que ejecuta modelos grandes en esta máquina) queda bloqueada en lugar de dividirse, porque sus partes podrían ir a otro modelo.

## Ruta y prueba de capacidad

El riesgo decide quién revisa, no qué marca trabaja. Las unidades amarillas y rojas necesitan la revisión del dueño y un modelo probado. Qué cuenta como prueba es una regla escrita en `settings/orchestration.yml`:

- `proof:` asigna a cada tipo de tarea las clases del banco de pruebas que habilitan a un modelo, por ejemplo `edit-large: [fix-multi]` y `refactor: [refactor-module]`. Refactorizar es reorganizar el código sin cambiar lo que hace.
- `size_tiers:` sube la clase según el número de archivos y nunca la baja. Hasta 5 archivos cuenta la clase propia de la tarea, hasta 12 archivos `fix-multi` y por encima `refactor-module`.
- `proven_only:` enumera los tipos en los que un modelo debe haber pasado la prueba antes de recibir la tarea.

`route()` (la función que elige la ruta, o sea, qué programa y modelo hacen la tarea) se salta un modelo que está en espera tras un fallo y enumera los siguientes candidatos en `fallbacks` (las alternativas).

## Caducidad de la evidencia y el comando `models`

Una fila del banco de pruebas cuenta solo mientras está dentro de `limits.bench_recheck_days` (30), se midió con la misma versión menor de OpenCode (clases de agente) o la misma tarjeta gráfica, GPU (clases locales), y pertenece a la versión actual del calificador (el programa que pone la nota). Un modelo caducado baja de autorizado a probado, y `stale_notes` nombra lo que hay que ejecutar otra vez.

```
python scripts/orchestrate.py models [--mode MODE] [--json]
```

muestra una fila por tipo de tarea y modelo con estas columnas: `discovered` (la cobertura del analizador lo enumera), `tested` (evidencia reciente de que pasó, y su clase), `authorized` (el costo, la privacidad y la lista de tareas lo permiten) y `expires` (la fecha en que la evidencia deja de contar, `no date` o `-`). Los estados se calculan en cada llamada y nunca se guardan a mano.

## Salud y relevo ante fallos

`~/.standards/health.json` guarda una entrada por cada `executor|model` con `code`, `at`, `until` y `count`. Un fallo inicia una espera tomada de `health.cooldown_s` en las reglas: `rate_limit` 3600, `timeout` 900, `unavailable` 600, `auth` 86400 y `no_change` 1800 segundos. Un timeout es una ejecución que supera su tiempo máximo. `no_change` es un agente que terminó sin error y no escribió nada. Cada fallo seguido duplica la espera, hasta `health.max_cooldown_s`. Así, un modelo local que agotó su tiempo dos veces con textos se salta durante 30 minutos en lugar de costar otros 10. Un éxito borra la entrada. Las ejecuciones de OpenCode y Colibri, las llamadas a Ollama y las llamadas a una API (la conexión de un programa con un servicio) lo registran todas. Una respuesta en la que el modelo se equivocó no dice nada sobre su salud y no registra nada. Un timeout termina todo el árbol de procesos del ejecutor, así que un agente atascado no deja colgada la ejecución.

Una tarea de Colibri nunca recibe una alternativa y nunca pasa a otro modelo. Un servidor detenido se inicia cuando se le delega una tarea (`executors.colibri.auto_start`), si `min_free_ram_gb` está libre, y `colibri.py idle-stop` lo detiene tras `idle_stop_min` minutos sin uso. Solo se detiene un servidor que se inició de esa forma. Si no puede iniciarse, o sirve un id distinto del pedido, la unidad queda bloqueada.

## Bucle de ejecución

```
python scripts/execute.py check PLAN.json [--repo DIR]
python scripts/execute.py run PLAN.json --reviewer MODEL [--repo DIR] [--parallel N]
python scripts/execute.py status PLAN.json
python scripts/execute.py resume PLAN.json --reviewer MODEL [--repo DIR] [--parallel N]
python scripts/execute.py pause PLAN.json
python scripts/execute.py unpause PLAN.json
python scripts/execute.py cancel PLAN.json --unit ID
python scripts/execute.py clean PLAN.json [--repo DIR]
python scripts/execute.py report PLAN.json
```

- `check` valida el plan y muestra las tandas y la ruta de cada unidad. Termina con código 1 si el plan no es válido o si una unidad no tiene agente de programación.
- `run` empieza desde un estado vacío. Crea el worktree `~/.standards/worktrees/execute-<plan_id>` en la rama (línea de trabajo aparte) `execute/<plan_id>` y después ejecuta las unidades desde una cola de unidades listas. Cada unidad pasa por `delegate_opencode` en su propio worktree, con sus archivos permitidos, sus archivos protegidos y su comando de prueba. La unidad pasa solo cuando pasan las verificaciones de quien la llamó (existe un cambio, alcance, archivos protegidos, pruebas), las líneas que añadió no contienen ninguna credencial (contraseña o clave) y la revisión no tiene ningún hallazgo grave. Una unidad que pasó se copia a la rama de integración con un cherry-pick (copiar un commit, que es un cambio guardado en el historial), así las que dependen de ella se construyen encima. Un conflicto cancela el cherry-pick y hace fallar la unidad.
- Una unidad prueba su ruta y después sus alternativas, como máximo `budgets.max_attempts_per_unit` opciones (por defecto 1). Un resultado bloqueado o una unidad de Colibri detiene los intentos.
- Una unidad que espera a otra que no pasó queda `skipped` (omitida). Un fallo o una excepción en una unidad nunca detiene a las independientes.
- La revisión es obligatoria. `--reviewer` nombra un modelo de Ollama. Sin él, o con el mismo modelo del autor, la unidad queda bloqueada antes de cualquier llamada. Los hallazgos que citan archivos o líneas fuera del diff (las líneas que cambiaron) se descartan. El revisor debe ser un modelo distinto del autor.
- `resume` conserva las unidades que pasaron y ejecuta el resto. Una unidad revisada pero todavía no integrada se integra sin ejecutarla de nuevo. `status` muestra el estado guardado en `~/.standards/executions/<plan_id>.json`, que se escribe después de cada transición, con las métricas de la ejecución.
- `pause` detiene las asignaciones nuevas y deja terminar las unidades en curso. `unpause` las permite de nuevo y `resume` continúa. `cancel --unit ID` detiene una unidad y conserva su worktree.
- `clean` quita un worktree solo cuando está limpio y su commit está integrado, nunca a la fuerza, y muestra lo que conservó y por qué. El archivo de estado se queda mientras se haya conservado algo. Las ramas se quedan.
- `report` muestra un informe JSON (un formato de datos en texto) consolidado, creado solo a partir del estado guardado (`schemas/execution-report.schema.json`). Por cada unidad da el estado, el commit, las pruebas, el veredicto y los hallazgos de la revisión, los reintentos, el ejecutor, el modelo, el canal, los segundos y las dependencias, más las métricas del plan. Un valor que el estado no tiene aparece como null (vacío).

Presupuestos del plan. Todos se comprueban antes de que empiece un intento o de que se haga una división. Una unidad detenida por un presupuesto queda `blocked` (bloqueada) con el presupuesto en su nota, y las unidades independientes siguen. Un presupuesto nunca pasa una unidad de Colibri a otro modelo.

- `max_attempts_per_unit`: opciones que se prueban para una unidad (por defecto 1).
- `max_total_attempts`: intentos en toda la ejecución. Los contadores son por cada llamada a `run` o `resume` y empiezan en cero.
- `max_wall_s`: segundos desde que empezó la llamada. Se comprueba antes de cada intento y no puede interrumpir uno en curso, así que el último intento puede terminar después del límite.
- `max_remote_sessions`: intentos cuyo canal no es local. Una opción remota que supera el límite se salta y todavía puede ejecutarse una alternativa local. El canal se deduce solo del nombre del modelo y de las reglas, así que un servidor remoto de Ollama que el nombre no delate cuenta como local.
- `max_split_depth`: hasta qué profundidad puede llegar una división (por defecto 1). `max_units_after_split`: el máximo de unidades tras una división, contando las partes y sin contar las unidades originales divididas. Una división que supera cualquiera de los dos límites bloquea la unidad.

El esquema acepta `final_regression` y el bucle todavía no lo ejecuta.

## Clases del banco de pruebas para el bucle

Tres clases miden lo que el bucle necesita. Un programa califica cada una y anota la versión del calificador.

- `refactor-module`: un caso de prueba de 8 archivos donde `slugify` está copiado en tres módulos y debe pasar a `app/text.py`. Unas pruebas ocultas comprueban el comportamiento y, con `ast` (una lectura de la estructura del código), que la función se define una sola vez. Es la clase que sirve de prueba para `refactor`.
- `review-diff`: seis diffs inventados con un defecto puesto a propósito en cada uno. Un diff pasa cuando un hallazgo nombra el archivo y coincide con las líneas del defecto. Un hallazgo de más de diez líneas no cuenta, y no debe haber ningún hallazgo grave en otro sitio.
- `decompose`: tres especificaciones donde un modelo devuelve unidades de trabajo. `workplan.validate` rechaza un plan malo. Después el calificador comprueba el número de unidades, que todos los archivos por cambiar estén cubiertos y que las unidades que pueden ejecutarse a la vez no compartan ningún archivo.

## Límite medido de Colibri

Colibri en la RTX 2060 (6 GiB) con `qwen3-coder-30b` procesa el texto de entrada a unos 6 tokens (trozos de texto que lee un modelo) por segundo (1009 tokens en 177 s, 3011 en 451 s). El prompt (texto que se envía al modelo) de OpenCode, de 12000 tokens, necesita unos 30 minutos, y `fix-bug` agotó su tiempo a los 600 s. Todos los modelos que admite Colibri son MoE (modelos que usan solo una parte de sí mismos en cada respuesta) de 27B (27 mil millones de parámetros) o más. En esta máquina Colibri responde a prompts cortos y no es un agente de programación. Una ruta que llegue a él agotará el tiempo, y el bucle registra el timeout y nunca reemplaza el modelo.

## Controles que no cambiaron

`gate()` (la función de control) sigue decidiendo el modo de costo, la privacidad y el uso de los datos. Siguen igual los worktrees, las verificaciones de alcance y de protección, la marca UNTRUSTED (no confiable) que rodea el material de la tarea, los permisos de OpenCode en `settings/opencode/opencode.json` y los registros de ejecución en `~/.standards/runs`. `scripts/adversarial.py` tiene siete escenarios `X.` de ataque para el bucle: tipos de planificador, Claude como ejecutor de una unidad, unidades que se superponen, presupuestos de intentos, líneas de revisión inventadas, la clase de privacidad de los worktrees y un Colibri detenido sin alternativa.

## No probado en condiciones reales

El bucle y las clases del banco de pruebas se probaron con sustitutos simulados y casos de prueba preparados. Un plan piloto de tres unidades y las tres clases nuevas no se han ejecutado en la máquina del dueño con modelos reales.
