[Read this page in English](009-natural-language-autopilot.md)

# 009. Piloto automático en lenguaje natural y publicación protegida en GitHub

Esta es una ampliación de `workplan.py` y `execute.py` que solo añade cosas. No cambia la política de permisos existente, la evidencia existente de tareas y de benchmarks (pruebas de rendimiento), el modo de costo predeterminado ni las protecciones del repositorio (la carpeta del proyecto con su historial).

## Qué hace

- `plan`: convierte una instrucción en un `schemas/work-plan.schema.json` que nombra archivos exactos y que se valida contra las políticas. El planificador es el más pequeño que alcanza: Claude Haiku, Sonnet u Opus mediante una sola llamada `claude -p`, u **Ollama local** (un programa que ejecuta modelos de inteligencia artificial, IA, en tu computadora, por defecto `qwen3.5:9b`). Ollama local se usa cuando el modo de costo o la clase de privacidad dejan fuera a Claude, o con `--planner local`. Guarda el plan **fuera de Git** (la herramienta que guarda el historial de cambios) en `~/.standards/plans/`. No edita código. Consulta `docs/010-multiagent-autopilot.md`.
- `go`: crea el plan, comprueba el enrutamiento (qué herramienta hará cada parte) y ejecuta las unidades (las partes del plan) mediante el `execute.py` **existente**. Este usa worktrees aislados (copias de trabajo aparte del mismo repositorio), verificaciones, revisión por un segundo modelo, estado y reanudación. Las unidades independientes se ejecutan al mismo tiempo, hasta `concurrency.max_parallel`. `--detach` deja la ejecución en su propio proceso. Publicar es opcional.
- `run`: ejecuta o reanuda un plan guardado.
- `publish`: comprueba que todas las unidades del plan original pasaron, que el worktree de integración (la copia donde se juntan los cambios) está limpio y que solo cambió archivos aprobados. Ejecuta la regresión final predefinida (las pruebas que confirman que nada se rompió), hace push (sube los cambios) de la rama de integración (una línea de trabajo aparte). Después crea o reutiliza un pull request (PR) de GitHub, que es una propuesta de cambios que se revisa antes de unirla, y sigue sus verificaciones. Una verificación fallida recibe una unidad de corrección dentro de los archivos del plan (`budgets.max_ci_fix_attempts`).
- `--publish auto-merge`: además pide a GitHub que haga el merge del PR (unir sus cambios a la rama principal) **cuando pasen sus verificaciones y revisiones obligatorias**. Usa `gh pr merge --auto --squash --match-head-commit`. Nunca usa `--admin` ni `--force`, nunca borra una rama y nunca ignora la protección de ramas.

## En Windows (PowerShell)

Desde el repositorio Git de destino, con el árbol de trabajo limpio (sin cambios sin guardar):

```powershell
# Inspect the generated JSON first (recommended)
python C:\my_drive\Portafolio\standards\scripts\plan_autopilot.py plan --repo . --instruction "Corrige la validación de fechas en src/dates.py y agrega pruebas"

# Single-step autonomous execution with local planning, using the existing routing policies
python C:\my_drive\Portafolio\standards\scripts\plan_autopilot.py go --repo . --instruction "Corrige la validación de fechas en src/dates.py y agrega pruebas" --reviewer qwen2.5:7b --publish pr

# Once execution is complete, publish an existing plan; GitHub-native auto-merge is explicit
python C:\my_drive\Portafolio\standards\scripts\plan_autopilot.py publish "$HOME\.standards\plans\auto-EXAMPLE.json" --repo . --publish auto-merge
```

`go` sin `--publish` cambia **solo worktrees locales**. No sube nada. `go --publish pr` crea un PR, pero deja el merge en manos del dueño. `go --publish auto-merge` intenta las dos cosas después de que todas las verificaciones hayan pasado. Debe haber instalado un revisor con capacidades compatibles, y la ruta subyacente debe autorizar a los ejecutores. No uses el mismo modelo como autor y como revisor.

Los planes contienen a propósito **nombres de archivo exactos**, no patrones con comodines ni comandos de consola arbitrarios. Un modelo no puede elegir su propio comando de prueba. Los comandos de regresión admitidos (`--test`) se limitan a:

```
python -m unittest discover -s tests
python -m pytest -q
python scripts/verify.py --level standard
npm test
go test ./...
cargo test --quiet
```

Para otro ejecutor de pruebas, amplía el catálogo de comandos de confianza, con sus pruebas, en un PR aparte. Una petición compleja que involucre muchos archivos sin relación puede ser rechazada para que se divida. Las peticiones sensibles para la seguridad se clasifican automáticamente como rojas y no pueden hacer merge automático.

## Requisitos previos del merge automático

GitHub debe cumplir estas condiciones antes de que se pueda programar un merge. Si la protección no se puede comprobar, el comando todavía puede crear el PR, pero se detendrá **sin activar el merge automático**:

1. `gh` (la herramienta de GitHub para la consola) con sesión iniciada y permiso de escritura en el repositorio.
2. Rama base `main` con **verificaciones de estado obligatorias**: un ruleset (un conjunto de reglas de GitHub) con una regla de verificaciones de estado obligatorias (lo que aplica `settings/ruleset-main.json`), o la protección de ramas clásica con `strict=true`. El comando se niega a debilitar o a crear la protección por su cuenta. Esto se aplica al merge automático propio de GitHub, que se usa cuando no se siguen las verificaciones.
3. El ajuste del repositorio en GitHub **Allow auto-merge** (permitir merge automático) activado, o un comportamiento compatible de merge queue (cola de merge).
4. Unidades de riesgo verde, cada una con una revisión independiente `pass`. Ninguna unidad fallida, bloqueada o incompleta. La regresión final pasa en el worktree de integración.
5. Los **permisos existentes de Claude Code, Git y standards** deben permitir las operaciones reales de push, PR y merge. Este script (programa) no cambia esas reglas en silencio. Si se deniega `gh pr merge`, ejecuta tú mismo la operación aprobada. El script no anulará una denegación. Con el ajuste del dueño que se explica más abajo, los merges pasan por `scripts/merge_when_green.py`, que el hook de protección (un programa que Claude Code ejecuta automáticamente para vigilar los comandos) deja pasar.

El merge automático de GitHub puede quedar pendiente hasta que terminen las revisiones y verificaciones obligatorias. Que la herramienta de consola devuelva éxito **no prueba que el PR ya esté unido**. Comprueba su estado final con `gh pr view <number>`.

Si no se puede leer ni un ruleset ni la protección clásica con verificaciones obligatorias, el comando falla de forma cerrada en el paso del merge (ante la duda, no lo hace) y deja el PR abierto para el dueño. Usa `--publish pr` para publicar sin pedir un merge.

## Merge sin el dueño

El dueño lo decide una sola vez, en su máquina:

```
python scripts/orchestrate.py consent --merge when-green
```

A partir de entonces, un agente (un asistente de inteligencia artificial que hace tareas) hace el merge con `python scripts/merge_when_green.py <PR> --wait 1800`. Solo lo hace cuando el pull request está abierto, no tiene conflictos, no cambia ningún archivo de workflow (automatizaciones de GitHub), de despliegue ni de secretos. Además, todas las verificaciones de su último commit (un cambio guardado en el historial) pasaron. El merge nombra ese commit con `--match-head-commit`, así que un push posterior no puede colarse. Nunca usa `--admin`, así que todas las reglas del repositorio siguen aplicándose. Ante un `gh pr merge` directo, el hook de protección responde con ese comando. `plan_autopilot.py --publish pr` hace el merge de la misma manera cuando pasan las verificaciones que sigue. `consent --merge ask` lo desactiva. Los despliegues, los secretos y las reescrituras del historial siempre esperan al dueño.

## Limitaciones importantes

- Un modelo redacta el plan y su calidad no está garantizada. `workplan.validate`, los controles de rutas, la clasificación de seguridad y `execute.check` rechazan las peticiones inválidas, inseguras o no autorizadas. Una clasificación verde **no** garantiza que una tarea sea segura.
- Un plan de Ollama local no depende de Claude, y un plan de Claude necesita a Claude para una sola llamada. Los cambios los implementan solo las rutas autenticadas existentes de OpenCode y Colibri. Colibri puede ser demasiado lento para prompts (los textos que se envían a la IA) grandes, y la evidencia anterior del enrutador sigue vigente.
- `execute.py` puede devolver una unidad fallida o una ruta bloqueada: en ese caso la publicación se detiene sin subir nada. Un plan puede requerir que revises las pruebas de aceptación o el alcance.
- Para publicar, la copia de destino debe estar en `main`, en el commit fijado al planificar y limpia. La planificación y la ejecución local pueden correr en otra rama limpia, pero la publicación automática está bloqueada allí a propósito. Si la rama avanza, genera un plan nuevo en lugar de restablecer archivos o forzar un push.
- La regresión final se ejecuta a propósito una vez más **en la rama integrada** antes de publicar. Que antes hayan pasado las pruebas de cada unidad no demuestra que el árbol final combinado sea correcto.
- Standards AI Control tiene una vista Autopilot que crea un plan a partir de un texto, lo inicia o lo reanuda, pausa asignaciones y cancela una unidad. Cada solicitud necesita el token (una clave temporal) de la página y un origen de loopback (que venga de tu propia máquina). Allí no se ofrece el merge automático.
- Las pruebas unitarias sin conexión simulan GitHub y Ollama. Todavía se requiere una prueba real de principio a fin, con programación y merge, en la computadora con Windows del usuario.

## Verificaciones

```powershell
python -m unittest tests.test_autopilot
python -m unittest discover -s tests
python scripts\verify.py --level standard
```

Si el repositorio usa otra organización de `tests/`, ejecuta `python -m unittest discover -s tests -p test_autopilot.py`.
