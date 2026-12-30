[Read this page in English](scripts.md)

# Referencia de los programas

El detalle completo de la carpeta `scripts/`. Si es tu primera vez, empieza por la introducción: [scripts/README.md](../../scripts/README.md).

Un script es un programa que se ejecuta desde la terminal, la ventana donde se dan órdenes con texto. Los que terminan en `.ps1` son para Windows PowerShell y los que terminan en `.sh` son para bash.

## Crear y revisar repositorios

| Programa | Qué hace |
| --- | --- |
| `standard.py` | Es el motor del estándar. `python scripts/standard.py --help` muestra sus órdenes. Necesita PyYAML (`pip install pyyaml`). |
| `guardrails.py` | Comprueba los textos prohibidos y los límites entre módulos que declara un repositorio. Lo aplica `standard.py check`. |
| `protect-repo.sh` y `protect-repo.ps1` | Aplican `settings/ruleset-main.json` a un repositorio. Desde entonces, cada cambio necesita un pull request, una propuesta de cambio, que apruebe la revisión del estándar. |

## Comprobar que todo funciona

| Programa | Qué hace |
| --- | --- |
| `verify.py` | Es el verificador independiente. `python scripts/verify.py --level deep --live` comprueba todo de una vez y escribe un informe en JSON y Markdown. `verify-all.ps1` y `verify-all.sh` lo ejecutan desde cada terminal. |
| `adversarial.py` | Intenta romper los controles del estándar con ejecutores falsos y datos inventados. Tiene tres niveles: rápido, estándar y profundo. |
| `evidence.py` | Contiene el formato de resultados y el generador de informes que comparten los demás programas. |
| `skill_eval.py` | Ejecuta varias veces los casos del `evals.yml` de una skill, una guía de trabajo para la IA. Un programa califica cada respuesta y señala los pasos que la mayoría omite. |

## Repartir el trabajo entre modelos

| Programa | Qué hace |
| --- | --- |
| `orchestrate.py` | Encuentra los ejecutores del equipo y elige uno por tarea según las reglas de costo y privacidad. Delega en OpenCode u Ollama y comprueba el resultado. También mide modelos, guarda permisos y el modo de costo, une la configuración de OpenCode y muestra la de los servidores MCP. |
| `router.py` | Dice de qué repositorio, carpeta, receta y herramientas trata una petición (`route`, `tasks`, `done`, `check`). |
| `repo_fingerprint.py` | Averigua qué es una carpeta a partir de sus archivos y dice qué archivo respalda cada señal. |
| `providers.py` | Conecta con proveedores que usan una API compatible con OpenAI (`status`, `models`, `check`). Una API es la puerta por la que un programa habla con otro. Las claves vienen del entorno, y nunca se guardan ni se muestran. |
| `colibri.py` y `ecosystem.py` | Manejan el servidor local Colibri, e instalan, diagnostican, reparan, actualizan y comprueban toda la IA local. Se usan con `standards.ps1`. Una delegación enciende Colibri si está apagado, y se apaga después de un tiempo sin uso. |
| `setup-opencode.sh` y `setup-opencode.ps1` | Configuran OpenCode para todos los repositorios desde `settings/opencode/`. Primero guardan una copia de tu configuración y luego la unen con las reglas del estándar. Tus claves se conservan y gana la regla más estricta. |

## Trabajar sin supervisión

| Programa | Qué hace |
| --- | --- |
| `plan_autopilot.py` | Convierte una instrucción en un plan, lo ejecuta y publica un pull request (`plan`, `go`, `run`, `publish`). |
| `planner.py` | Elige quién planifica: Claude Haiku, Sonnet, Opus o el planificador local. |
| `plan_contract.py` | Es el único contrato que corrige, repara y valida un borrador de plan. |
| `execute.py` | Es el ciclo que ejecuta el plan (`check`, `run`, `status`, `resume`, `pause`, `unpause`, `cancel`, `clean`, `report`). |
| `scheduler.py` | Lleva la cola de tareas listas y reparte los recursos. |
| `resources.py` | Lee la memoria libre. |
| `workplan.py` | Valida un plan y encuentra tareas que chocan por usar los mismos archivos. |
| `control.py` y `control_jobs.py` | Son el panel local y los trabajos limitados que puede iniciar. |

## Medir modelos

| Programa | Qué hace |
| --- | --- |
| `analyze.py` | Encuentra los modelos del equipo y de cada proveedor, prueba de noche los permitidos y escribe el informe (`prepare`, `plan`, `run`, `report`). Nunca descarga un modelo. `analyze-models.ps1` y `analyze-models.sh` lo ejecutan. |
| `bench_tasks.py` | Contiene las tareas de prueba inventadas y el código que las califica. Ningún modelo califica a otro. |
| `bench_parallel.py` | Mide el ciclo de ejecución con varios niveles de tareas a la vez, sobre el mismo plan y con agentes simulados. |

## Proteger datos y cambios

| Programa | Qué hace |
| --- | --- |
| `preserve.py` | Guarda el estado de los datos protegidos, lo compara después y dice qué falta en una extracción. |
| `safe_patch.py` | Crea un parche para git am, un archivo con un cambio listo para aplicar. Demuestra que se aplica sobre su base y que allí pasan las pruebas. |
| `skill_audit.py` | Dice qué puede hacer una skill, un complemento o un servidor MCP de terceros, sin ejecutarlo. Guarda el veredicto que consulta `hooks/install_gate.py`. También busca ataques conocidos en las skills ya instaladas. |

## Recordar y compartir trabajo

| Programa | Qué hace |
| --- | --- |
| `memory.py` | Es una memoria técnica local en SQLite FTS5, fuera de todos los repositorios. Permite exportar, y las pistas de los agentes caducan. Crea vectores de significado con el Ollama local (`index`), busca por palabras y por significado con referencias (`find`) y compara resultados con preguntas del dueño (`eval`). |
| `learnings.py` | Guarda lo aprendido en todos los repositorios en `~/.standards/learnings.sqlite` (`record`, `harvest`, `list`, `digest`, `promote`, `apply`, `dismiss`). Al iniciar, los hooks devuelven a `standards` los errores repetidos, los saltos de las reglas de modelos, los servidores MCP que faltan y los huecos del flujo de trabajo. |
| `workqueue.py` | Es una cola entre la máquina virtual remota del dueño y su portátil, por SSH, una conexión segura. Las reservas caducan y cada tarea tiene un solo resultado. Revisa la privacidad antes de aceptar una tarea, y permite copia de seguridad y restauración. |

## Revisar textos, preguntas e imágenes

| Programa | Qué hace |
| --- | --- |
| `learning_check.py` | Revisa un banco de preguntas: respuestas, explicaciones, posición de la correcta, longitud de las opciones, temas y fuentes. Cada regla cita su estudio. |
| `text_check.py` | Mide si un texto es claro y fácil de leer (`check`). También prepara la prueba de comprensión con lectores (`protocol`, `evidence`). |
| `slow_links.py` | Revisa los enlaces a un sitio que a menudo no responde. Avisa si el sitio está caído y falla si una página no existe. |
| `icons.py` | Busca el icono de un producto en los repositorios de iconos descargados junto a este (`find`) y copia uno oficial de SAP o Google Cloud con su origen (`add`). |
| `diagrams.py` | Dibuja las imágenes de `docs/images/` con un solo estilo (`build`) y encuentra las que se salen de él (`check`). |
| `media.py` | Busca imágenes con licencia abierta y su autor (`search`), guarda una con su descripción y su crédito (`attach`) y revisa las imágenes y vídeos de un repositorio (`audit`). |

## Publicar

| Programa | Qué hace |
| --- | --- |
| `release.ps1` y `release.sh` | Publican una versión del estándar en un paso: prueba propia, commit, etiquetas, envío y publicación de skills y plantillas. |
| `publish-templates.sh` y `publish-templates.ps1` | Crean un repositorio de plantilla por perfil y lo envían a GitHub. Necesitan Python con PyYAML y la GitHub CLI (`gh`) con la sesión iniciada. |
| `publish-skills.sh` y `publish-skills.ps1` | Crean el repositorio público `skills` desde `skills/` y lo publican con una versión que contiene los archivos ZIP. |

## Si Windows bloquea un programa

Windows bloquea al principio los programas sin firma. Ejecuta esta orden en la misma ventana antes de usar un archivo de PowerShell:

`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force`

[Volver a scripts](../../scripts/README.md)
