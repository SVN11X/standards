[Read this page in English](011-request-router.md)

# 011. Enrutador de peticiones

Una petición en palabras sencillas recibe una decisión antes de que empiece cualquier trabajo. La decisión dice de qué repositorio (la carpeta del proyecto con su historial) y de qué carpeta trata, qué tipo de petición es, qué receta le corresponde y qué herramienta de esta máquina aporta cada capacidad. Lo decide un programa. No se consulta a ningún modelo de inteligencia artificial (IA).

Responde al vacío que dejó `docs/010-multiagent-autopilot.md`: el orquestador (el programa que coordina el trabajo) podía ejecutar un plan, pero nada conectaba la frase que escribe el dueño con el repositorio, el objetivo y las herramientas.

## Partes

| Archivo | Qué hace |
| --- | --- |
| `scripts/repo_fingerprint.py` | Lee `.standard.yml`, los manifiestos (archivos que describen el proyecto) y los nombres de archivo de una carpeta. Cada señal nombra el archivo que la muestra. |
| `settings/recipes.yml` | Recetas (de señales y palabras a capacidades) y, por cada capacidad, sus proveedores en orden de preferencia. |
| `scripts/router.py` | Clasifica la petición, elige la carpeta, la receta y los proveedores, abre o actualiza una tarea e imprime la decisión. |
| `schemas/route-decision.schema.json` | La forma que tiene una decisión. |
| `hooks/route_prompt.py` | El hook (un programa que se ejecuta automáticamente ante un evento) `UserPromptSubmit` de Claude Code. Añade la decisión como contexto a una petición de trabajo. "Continúa", "sigue" o "retoma" además inicia en segundo plano una pasada del supervisor, que solo reanuda planes ya empezados. |
| `settings/opencode/commands/route.md` | El comando `/route` para OpenCode, que no tiene un hook así. |

## Qué es una petición

`router.classify` lee la primera frase.

| Tipo | Se reconoce por | Ejemplo | Qué ocurre |
| --- | --- | --- | --- |
| work (trabajo) | Un verbo de cambio en las primeras palabras, también después de "please" o "can you" | "Corrige esta página", "Can you add a dark mode?" | Se abre una tarea |
| query (consulta) | Primero una palabra interrogativa, o "explain", "describe" | "¿Qué cambiarías?", "Explícame por qué se duplica" | Sin tarea y sin contexto: la respuesta es una explicación |
| review (revisión) | "revisa", "review", "audit" sin verbo de cambio, o una pregunta sobre si un PR (pull request, una propuesta de cambios), un cambio o una rama (línea de trabajo aparte) está listo para hacer merge (unirlo a la rama principal) | "Revisa este PR", "¿Está listo el PR 42 para fusionar?" | Se abre una tarea, de solo lectura. Una pregunta sobre si está listo añade `merge-readiness`, que ejecuta `readiness.py` |
| control | "pausa", "cancela", "reanuda", el estado del trabajo, o por qué se detuvo | "Pausa el plan", "¿Por qué no puedes hacerlo?" | Solo los archivos de control del plan, mediante `execute.py` y `blockers.py` |
| message (mensaje) | "manda", "dile", "avisa", "send" junto con una sesión, un agente (un asistente de IA que hace tareas) u OpenCode | "Manda un mensaje a la otra sesión de OpenTutor" | No se edita nada. El contexto da el comando `peerbox.py send`, el nombre peerbox de la sesión y los grupos de esta máquina |
| setup (incorporación) | "incorpora", "adopta", "set up" junto con "repository" | "Incorpora este repositorio al estándar" | Se abre una tarea |
| publish (publicación) | "sube", "publica", "push", "deploy" sin verbo de cambio | "Sube los cambios" | Decide el permiso que configuró el dueño |
| other (otro) | Nada de lo anterior | "gracias", "The build fails on CI" | Nada, o un seguimiento de la tarea abierta |

Un verbo en español cuenta solo si está en forma verbal, así que el sustantivo "cambios" no es una orden. Un verbo en inglés cuenta solo como primera palabra, porque "build" y "release" son sustantivos en cualquier otra posición. Una afirmación como "The build fails on CI" (la compilación falla en CI, la integración continua) no se enruta. Empiézala con un verbo para convertirla en una orden.

## Qué carpeta

En este orden: la carpeta en la que está la sesión, la carpeta que nombra la petición, el único proyecto que podría recibir la petición, el proyecto cuyas palabras de tema usa la petición. En cualquier otro caso se hace una pregunta y no se abre ninguna tarea. Un ejemplo es un problema de sonido en un repositorio con una aplicación web y una aplicación de escritorio.

## Qué herramientas

Una receta nombra capacidades, nunca herramientas. Para cada capacidad, el enrutador toma el primer proveedor que pasa todos los filtros:

- su estado no es `hold`. El estado viene de `radar/radar.yml` o de `settings/mcp/catalog.yml`. Un proveedor en `assess` se ofrece y se marca como todavía no probado
- este cliente puede usarlo (`claude`, `opencode` o `coordinator`)
- la carpeta tiene su lenguaje, en el caso de un servidor de lenguaje (un programa que entiende el código)
- no es un servidor de terceros mientras el modo de costo sea `local-only` o la carpeta sea `work` o `restricted`
- se ve: una señal del proyecto, un programa en el PATH (la lista de carpetas donde el sistema busca programas), un servidor en `.mcp.json` u `opencode.json`, una skill (una guía de tareas para la IA) de este estándar

Un proveedor que no se puede ver desde aquí, como un plugin (complemento) de Claude Code, se ofrece como "not checked" (no comprobado). Cuando no queda ningún proveedor, la decisión nombra lo que falta y no se instala nada.

Las primeras recetas:

| Receta | Corresponde a | Capacidades | Terminado significa |
| --- | --- | --- | --- |
| `web-create` | Una petición para crear un sitio o una página, también en una carpeta vacía | visual-design, browser-test, accessibility | El dueño eligió entre dos diseños y la acción principal funciona en un teléfono y en una computadora de escritorio |
| `desktop-create` | Una petición para crear una aplicación de escritorio, también en una carpeta vacía | unit-test, native-ui-test, desktop-ux, usability-test | Una persona hace la tarea principal en el ejecutable en funcionamiento |
| `web-experience` | Una carpeta web y palabras sobre el diseño, la página o la atención | visual-design, browser-test, accessibility, unit-test | La actividad principal funciona en un teléfono y en una computadora de escritorio, con el teclado |
| `web-fix` | Una carpeta web y un verbo de corrección | code-navigation, browser-test, unit-test | Una prueba que falla sin el cambio pasa con él |
| `windows-app` | Código de Windows o de escritorio | code-navigation, unit-test, native-ui-test | La falla está corregida en la ventana del ejecutable, en Windows |
| `data-pipeline` | Un scraper (programa que extrae datos de páginas web), un cliente HTTP (el protocolo de la web), un notebook (cuaderno de código) o una base de datos | code-navigation, unit-test, data-integrity | El cursor (la posición donde va la extracción), los ids y los recursos son los mismos después de una interrupción |
| `docs-academic` | LaTeX y una bibliografía | docs-review | El documento se compila y todas las referencias se resuelven |
| `pr-review` | Una petición de revisión | code-review, github, unit-test | Cada hallazgo nombra una línea del diff (la lista de líneas cambiadas) |
| `repo-onboarding` | Una petición de incorporación | repo-setup, unit-test | Quedan registrados el perfil, las restricciones y un comando que verifica |
| `general-code` | Cualquier otra carpeta de código | code-navigation, unit-test | Una prueba que falla sin el cambio pasa con él |

Diez recetas que solo se activan si se piden de forma explícita amplían el enrutador sin afectar a las sesiones normales:

- `web-motion-upgrade`, `video-explainer`, `repo-launch-video`, `technical-explainer`, `scene-3d-web`, `scene-3d-blender`, `media-asset-prep`, `external-web-audit-stealth`, `sdd-feature` y `perf-hotpath-rust`.
- Control contra usos fuera de su tema: cada receta nueva fija `require_explicit: true`. `perf-hotpath-rust` prohíbe `docs` e `infra` y exige `fast-anything` o `rust` + términos como hotspot (parte del código que consume más tiempo), bottleneck (cuello de botella), port (portar) o benchmark (nunca se activa solo con "fast" o "profile"). `external-web-audit-stealth` rechaza `localhost`, `file://`, `*.local` y las redes privadas que define el documento RFC 1918.
- La composición en una sola pasada (`steps`), los MCP (servidores que dan herramientas extra a la IA) condicionales y a demanda (`mcp_required`: `blender-mcp`, `penpot-mcp`, `comfyui`, `cloakbrowser`, `fast-anything`) y el `tier` de `.standard.yml` (con `standard` como valor predeterminado). Todo eso se emite solo cuando son pertinentes, de modo que no añade ninguna carga fuera de su tema.

`library-docs` se añade a cualquier receta cuando la petición habla de una versión, una actualización o una migración. Primero va el lockfile (archivo que fija las versiones) y la documentación del propio proyecto, y después Context7.

## La decisión

`python scripts/router.py route "REQUEST" --cwd DIR --json` la imprime. Registra el repositorio, la carpeta y la revisión, el tipo de petición y el motivo, el perfil y la experiencia web con su origen y las señales con sus archivos. También registra la receta junto con las otras que coincidieron y el proveedor de cada capacidad junto con los descartados y el motivo. Registra además el permiso que necesita la petición, qué sale de la máquina, cómo se verifica el resultado, qué se reutilizó y cualquier pregunta abierta. No se da un porcentaje de confianza: en su lugar se enumera la evidencia.

El `.standard.yml` del dueño prevalece sobre la receta en cuanto al perfil y la experiencia. A un repositorio que no lo tiene se le avisa. El repositorio del propio estándar, que contiene `base/base.yml` y `profiles/`, cuenta como software. Una vez conocido el perfil, una receta de otro perfil se elige solo cuando la petición nombra sus palabras.

El hook del prompt (el texto que se le escribe a la IA) enruta solo las palabras del dueño. Quita los bloques `<system-reminder>` que añade un cliente y, en una sesión iniciada por otra sesión, quita el texto de antecedentes y la línea de notas compartidas que rodean la tarea.

## Tareas

Una petición de trabajo, revisión, incorporación o publicación abre una tarea en `~/.standards/router/tasks`, con una clave y un estado. En la misma sesión y el mismo repositorio:

- una respuesta corta, o una que empiece con "también", "además", "mejor", "also" o "instead", actualiza la tarea abierta
- una orden nueva cierra la tarea anterior como reemplazada y abre otra
- `python scripts/router.py done KEY` cierra una tarea. Una tarea sin novedades durante `routing.task_ttl_h` horas (12) deja de seguirse

A una sesión nueva en el mismo repositorio se le informa de la tarea que dejó una sesión anterior, así que el trabajo se vuelve a encontrar después de un reinicio.

## En Claude Code

El hook `UserPromptSubmit` del plugin se ejecuta con cada prompt, en cerca de un cuarto de segundo en un repositorio pequeño. Añade contexto solo a una petición de trabajo, revisión, incorporación o publicación dentro de un repositorio git (la herramienta que guarda el historial de cambios). Una pregunta no recibe nada. Nunca bloquea un prompt: ante cualquier error no imprime nada. El contexto es una lista de hechos, de como máximo `routing.max_context_chars` caracteres (2400). Cuando es más largo, primero se quitan las notas, después líneas desde el final, y la línea que cierra la tarea siempre se queda.

Por defecto, `settings/orchestration.yml` fija `routing.owner: coordinator`, `auto_parallel: true`, `auto_local_ai: true` y `ask_before_orchestrate: false`. En el modo coordinador, Claude Code lanza `plan_autopilot.py go --detach` de inmediato y sin preguntar, ejecuta las unidades (las partes del plan) en paralelo con OpenCode, Ollama o Colibri, y cierra con una revisión local por un modelo distinto (`review.py`). Cuando se fija `routing.owner: session` (o en Antigravity, que permanece en modo sesión), el enrutador indica a la sesión que actúe de inmediato sin preguntar. La sesión debe ejecutar `orchestrate.py route --all --repo .` y `orchestrate.py parallel`. Debe repartir las partes independientes entre agentes `item-worker` (hasta `concurrency.max_parallel` a la vez), las búsquedas a `repo-scout` y cada parte de IA local o gratuita a `delegate-runner` o `orchestrate.py delegate`. Debe cerrar con pruebas, `review.py` local y `ci-fixer` si fallan las verificaciones. Una receta de aprendizaje o de documentación nombra además a `content-auditor`, y una receta web o una carpeta web nombra a `web-tester`. `agents/README.md` enumera cada agente con su modelo.

Para entregar en cambio cada orden de trabajo al coordinador, el dueño ejecuta:

```
python scripts/orchestrate.py consent --route coordinator
```

Escribe `router: {owner: coordinator}` en `~/.standards/local.yml`. `consent --route session` lo desactiva. A partir de ahí, el contexto dice que la sesión no edita ningún archivo y nombra el comando `plan_autopilot.py go --detach` que inicia la ejecución. Un solo responsable por tarea evita que la sesión y el coordinador editen los mismos archivos.

`plan_autopilot.py` también guarda la decisión del enrutador en el plan (`route`), así que una ejecución muestra por qué se eligieron sus herramientas.

## Plugin empaquetado

El paquete que construye `standard.py skills-repo` ahora incluye el bucle de ejecución, el planificador y el enrutador. Antes, sus `verify.py` y `adversarial.py` fallaban al arrancar con `No module named 'execute'`. La autoprueba (selftest) arranca cada script empaquetado y envía una petición de trabajo y una pregunta a través del hook empaquetado.

## Medido en los repositorios del dueño

El 2026-11-15, en clones superficiales (copias con poco historial) de cuatro repositorios públicos del dueño, con las peticiones de la guía del dueño. Cada decisión tardó de 0,22 a 0,23 s. No se editó nada y no se abrió ninguna tarea (`--dry`).

| Repositorio | Petición | Carpeta | Receta | Verificación |
| --- | --- | --- | --- | --- |
| GCP_Data_Engineer_Fieldnotes | Improve this page so someone with little time understands why to study the topic (mejora esta página para que alguien con poco tiempo entienda por qué estudiar el tema) | la raíz | web-experience, perfil web según `.standard.yml` | `npm test` |
| foco_local_desktop | Fix the focus of the active window when it is minimized (corrige el foco de la ventana activa cuando está minimizada) | la raíz | windows-app | `go test ./...` y una ejecución del ejecutable en Windows |
| extractor_exambase | Fix why questions are doubled when the extraction resumes (corrige por qué las preguntas se duplican cuando la extracción se reanuda) | la raíz | data-pipeline | `python -m unittest discover -s tests` |
| oratoria_lab | Fix the audio problem (corrige el problema de audio) | `packages/audio`, nombrada por la petición | general-code | `pnpm test` en la raíz |

La primera ejecución se equivocó en tres de ellas, y cada error se convirtió en una prueba. El `src/index.html` de Fieldnotes contaba como un segundo proyecto junto a su `package.json` de la raíz, y un sitio construido con Node pero sin framework (biblioteca base para construir aplicaciones) no contaba como web. Las pruebas del extractor usan `unittest`, que ningún archivo de requisitos nombra. En el workspace (varios paquetes en un mismo repositorio) de oratoria_lab todas las pruebas se ejecutan desde la raíz, así que el paquete de audio no mostraba ninguna prueba.

## Añadir una herramienta o un tipo de proyecto

1. Añade la herramienta a `radar/radar.yml` con su estado, o a `settings/mcp/catalog.yml` si es un servidor MCP.
2. Añádela como proveedor de una capacidad en `settings/recipes.yml`: `id`, `kind`, `runs`, `clients`, `leaves_machine`, cómo se detecta, y `radar` o `mcp` para saber de dónde leer su estado.
3. Para un tipo nuevo de proyecto, añade sus señales de archivo a `scripts/repo_fingerprint.py`, una receta y dos pruebas que muestren qué peticiones toma.
4. Ejecuta `python scripts/router.py check`. `verify.py` lo ejecuta como `S.recipes`.

## Pendiente

- Todas las familias de la guía del dueño del 2026-11-15 ya tienen sus proveedores, y también las herramientas visuales, de aprendizaje y de escritura de `docs/012-learning-visuals-writing.md`. Las que no se probaron aquí siguen en `assess`.
- El formato MCP de OpenCode se comprobó en el código fuente de OpenCode. Consulta `docs/012-learning-visuals-writing.md`.
- Los tres pilotos (pruebas iniciales) de la guía (un sitio de estudio, una aplicación nativa de Windows y un extractor de datos) necesitan los repositorios del dueño y una máquina con Windows.
- No se hizo ningún cambio en los otros repositorios, en `SVN11X/skills` ni en las plantillas. Publicar el plugin es el paso de lanzamiento.
- Desde un hook no se puede ver si un plugin de Claude Code está instalado, así que un proveedor así siempre queda como "not checked".

## Verificaciones

```powershell
python -m unittest tests.test_router tests.test_fingerprint
```

```powershell
python scripts\router.py check
```

```powershell
python scripts\router.py route "Mejora esta página" --cwd . --dry
```
