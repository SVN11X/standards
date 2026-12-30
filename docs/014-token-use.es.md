[Read this page in English](014-token-use.md)

# 014. Uso de tokens

Gastar menos tokens (los trozos de texto que lee y escribe un modelo de inteligencia artificial, IA, y en los que se mide su uso) solo vale la pena si el resultado sigue siendo igual de bueno. Este archivo dice cómo mide el estándar lo que cuesta cada tarea, dónde ahorra tokens y cómo se demuestra que un cambio no baja la calidad. El dueño lo pidió el 2026-11-22.

## Lo que cuesta una tarea

Cada llamada a un modelo añade una fila a `telemetry.jsonl` (el registro de mediciones) dentro de `STANDARDS_HOME`. `scripts/usage.py` da a la fila una sola forma para todos los ejecutores (las herramientas o servicios que hacen el trabajo):

| Campo | Significado |
| --- | --- |
| `input_tokens` | Tokens del prompt (el texto que se envía al modelo) que la caché (memoria donde se guarda texto ya enviado para reutilizarlo) no tenía |
| `cache_read_tokens` | Tokens del prompt leídos de la caché |
| `cache_write_tokens` | Tokens del prompt escritos en la caché |
| `output_tokens` | Todos los tokens generados, incluido el razonamiento |
| `reasoning_tokens` | La parte de razonamiento de la salida, cuando la herramienta la informa aparte |

Una fila también nombra su tarea, su plan, su tipo (`plan`, `execute`, `review`, `bench`, es decir, planificar, ejecutar, revisar o prueba comparativa) y su número de intento. Un valor que la herramienta no informó queda como null (vacío). Nunca se estima a partir de los caracteres, y `usage_source` dice de dónde salieron los números. Cuando termina una unidad (una de las partes) de un plan, el bucle ejecutor añade una fila de resultado: aceptada o no, intentos, pruebas, revisión y duración. `python scripts/usage.py tasks --plan ID` une ambas, así que el costo de una tarea incluye sus intentos fallidos, sus revisiones y las llamadas de planificación de su plan (tarea `<plan id>/plan`).

| Ejecutor | De dónde salen los números |
| --- | --- |
| Claude Code (`claude -p --output-format json`) | `modelUsage`, que también cuenta los subagentes (agentes auxiliares) y las llamadas en segundo plano, y después `usage` ([cost tracking](https://code.claude.com/docs/en/agent-sdk/cost-tracking)) |
| OpenCode | los eventos `step_finish` de `opencode run --format json`, sumados a lo largo de los pasos de la ejecución. La opción solo se añade cuando `opencode run --help` la muestra |
| Ollama | `prompt_eval_count` y `eval_count`. Ollama no informa de ninguna caché |
| Proveedores con una API (forma de que un programa llame a un servicio) compatible con OpenAI | `usage`, con `prompt_tokens_details.cached_tokens` restado de la entrada nueva |

Dos costos se mantienen separados. `reported_cost_usd` es el precio que imprime una herramienta, como el precio en la API que Claude Code muestra para una llamada hecha con una suscripción. El propio Claude Code lo llama una estimación del lado del cliente. `extra_charge_usd` es el dinero cobrado además de lo que ya está pagado: 0 para un modelo local y para una llamada de Claude Code (el planificador quita todas las claves de API, así que la llamada va a la suscripción), la cifra del propio proveedor cuando informa de un cobro, y null cuando nada lo dice. La electricidad no se cuenta.

Las filas de bench (las pruebas comparativas de modelos) llevan el mismo bloque de uso. Así dos modelos se pueden comparar por los tokens que necesitan para un resultado verificado, no solo por su porcentaje de aciertos.

## Lo que los hooks añaden a una sesión

`hooks/route_prompt.py` añade a cada petición de trabajo la decisión del enrutador (el programa que decide cómo atenderla) y las notas recuperadas de la memoria. Los hooks son programas que se ejecutan solos en ciertos momentos de una sesión (una conversación de trabajo con el asistente). El enrutador ya reduce a una línea un seguimiento de la misma tarea. Las notas recuperadas volvían enteras en cada mensaje. Además, cada mensaje se queda en la conversación, así que cada turno posterior lo vuelve a leer, en el mejor de los casos desde la caché.

Ahora `hooks/context_log.py` guarda, por sesión, una huella (un código corto que identifica un texto) de cada bloque que añadió. Un enrutamiento que la sesión ya tiene se sustituye por una línea que lo dice, y una nota recuperada que la sesión ya vio se deja fuera. Así un seguimiento añade solo lo nuevo. La guía de Anthropic pide tener en el contexto (todo el texto que el modelo tiene presente) "the smallest possible set of high-signal tokens" (el conjunto más pequeño posible de tokens con información útil) y cargar el resto cuando se necesite ([context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)). Dejar algo fuera solo es seguro mientras la copia anterior siga en el contexto, así que:

- una compactación (el resumen de una conversación larga para liberar espacio) (`reinject.py`) olvida la sesión y el siguiente mensaje lo recibe todo de nuevo,
- una conversación borrada tiene otra transcripción (el archivo con lo conversado) y empieza vacía,
- una entrada con más de seis horas se envía de nuevo,
- la línea de estilo, los mensajes de peerbox (el buzón de mensajes entre sesiones) y el aviso del supervisor se envían siempre.

Cada inyección (texto que un hook añade a la conversación) se anota en `context.jsonl` con el tamaño de cada bloque y los caracteres que se dejaron fuera. `python scripts/usage.py context` lo suma. El registro cuenta caracteres, porque un hook no ve tokens. Las llamadas del planificador anotan los caracteres de su prompt junto a los tokens que informó la CLI (la herramienta de línea de comandos).

## Revisiones por partes

Un revisor local (un modelo que corre en tu propia computadora) funciona con `num_ctx` 4096, que es el tamaño de su contexto. Ollama recorta un prompt más largo en vez de fallar, así que un diff (la lista de líneas cambiadas) largo se juzgaba sobre lo que quedaba de él. Ahora `scripts/review.py` envía en cada llamada una parte de como máximo `review.part_chars` caracteres (6000 si no se indica otra cosa). Una parte contiene archivos enteros cuando caben y corta un archivo solo entre hunks (bloques de cambios seguidos), o dentro de un hunk más largo que una parte. Un hunk cortado recibe su propia línea `@@` con los números de línea del archivo, así que un hallazgo se sigue comprobando contra las líneas que cita. Cada parte de un diff largo nombra todos los archivos del cambio. Los modelos aprovechan mejor lo que está al principio o al final de un contexto largo que lo que está en el medio ([Liu et al.](https://arxiv.org/abs/2307.03172)). Esa es una razón más para que cada parte sea corta.

- Un error en cualquier parte termina la revisión como error. Un diff con una parte que nadie juzgó no puede aprobar.
- Un diff de más de `review.max_diff_chars` (100000 si no se indica otra cosa) se rechaza antes de cualquier llamada. La unidad queda bloqueada con la salida indicada: dividirla.
- Una parte cuyo prompt ya se juzgó en la misma revisión no se envía de nuevo. El revisor funciona con temperatura 0 (sin azar en las respuestas) y una semilla fija (el número que controla el azar), así que el mismo prompt recibe la misma respuesta. Una corrección que no cambia nada conserva su veredicto de fallo sin una llamada nueva.
- El revisor real ahora recibe el presupuesto de respuesta de la clase de bench `review-diff`, 1500 tokens. Funcionaba con 400, con los que el bench había medido que la mayoría de las respuestas quedaban cortadas.
- Un plan con más de una unidad aprobada recibe una revisión más, de todo su diff integrado. La revisión de cada unidad vio solo su propio diff. La publicación rechaza un plan cuya revisión integrada no aprobó en el commit (un cambio guardado en el historial) actual, y el merge (unir los cambios a la rama principal) automático necesita una aprobación explícita. Un plan de una sola unidad no se revisa dos veces.

## Quién hace una tarea, por resultado aceptado

Entre los modelos que aprobaron la clase de bench de un tipo de tarea, el enrutador antes elegía el de menor tiempo mediano (el del medio al ordenarlos). Un modelo que falla una de cada cinco ejecuciones necesita más intentos para el mismo resultado. El resumen de bench ahora tiene `seconds_per_accepted`, que es la mediana de las ejecuciones aceptadas dividida por el porcentaje de aciertos, y `tokens_per_accepted`, contado de la misma forma cuando todas las ejecuciones informaron sus tokens. El enrutamiento ordena por el primero y desempata con el segundo. Si todas las ejecuciones aciertan, el orden es el mismo de antes, y una ejecución rara sigue sin poder decidir, porque ambos salen de una mediana. `analyze.py report` muestra las dos columnas.

## Demostrar que la calidad se mantuvo

Un ahorro cuenta solo si el trabajo se sigue entregando. `python scripts/usage.py compare BASELINE CANDIDATE` compara dos ejecuciones de los mismos planes, una sin un cambio (A) y otra con él (B).

1. Elige tareas reales de los repositorios que usan el estándar, no solo tareas de bench.
2. Ejecuta cada tarea en el brazo A (una de las dos ramas de la comparación) con su propio `STANDARDS_HOME`, devuelve la carpeta del repositorio al mismo commit base (el punto de partida) y ejecútala de nuevo en el brazo B con otro `STANDARDS_HOME`. La misma carpeta, base e instrucción dan el mismo identificador de plan, y así se emparejan los planes.
3. Mantén iguales en los dos brazos los modelos, el revisor y los criterios de aceptación. Anota la versión del estándar y de cada herramienta.
4. Ejecuta `usage.py compare <home A> <home B>`.

Un plan cuenta como aceptado solo cuando cada unidad pasó sus pruebas y su revisión, y la revisión de todo su diff, donde hacía falta, también aprobó. Su costo son todas las llamadas del plan: planificación, intentos que fallaron, revisiones y correcciones. La comparación informa por cada brazo los planes aceptados, los tokens de entrada nueva, de lectura de caché y de salida, los tokens por tipo de llamada, los intentos y el tiempo p90 (el 90 por ciento tarda eso o menos) de un plan aceptado.

Los umbrales piloto (límites de prueba iniciales) se propusieron el 2026-11-22. Son criterios de evaluación, no un ahorro medido:

| Criterio | Valor piloto |
| --- | --- |
| Ahorro por plan aceptado | al menos 15 % |
| Planes que la base entregó y el candidato no | 0 |
| Planes emparejados | al menos 30 |
| Llamadas que no informaron su uso | 0 |

El ahorro se mide en el costo informado cuando todas las llamadas de los dos brazos informaron uno. Si no, se mide en tokens nuevos: entrada nueva, escrituras en caché y salida, sin contar las lecturas de caché porque se reutilizan. `--metric` elige otra medida. Treinta pares muestran una diferencia que justifica una ejecución más grande. No demuestran que la calidad sea igual, y todavía es posible un retroceso en una tarea que el bench no cubre. El comando termina con 1 (código de salida que indica que no se cumplió) hasta que se cumplan todos los criterios.

## Lo que todavía no está cubierto

- Los campos de los eventos de OpenCode se leyeron de proyectos que los interpretan, no de una nota de versión de OpenCode. Comprueba una ejecución real con `usage.py tasks` antes de confiar en los números.
- Las llamadas hechas dentro de una sesión de Claude Code, fuera de los scripts (programas), no están en la telemetría (el registro de mediciones). `hooks/cache_notice.py` lee de la transcripción sus fallos de caché (las veces que la caché no sirvió).

## Tamaño medido de la carga progresiva

La carga progresiva consiste en cargar cada texto solo cuando se necesita.

- `skills/motion-create/SKILL.md`: 44 líneas, 4080 caracteres (unos 1020 tokens estimados a 4 caracteres por token), con 5 archivos especializados `references/*.md` que se cargan solo bajo demanda, cuando el enrutador elige una receta de movimiento, video, 3D o explicación. Un skill es una guía de pasos que el asistente carga para una tarea.
- Carga extra de prompt fuera de ese tema (`router.render()` y `hooks/route_prompt.py`): 0 bytes adicionales (`Tier:`, `Steps:`, `MCP required` se omiten en el nivel `standard` y en las sesiones que no son de movimiento, SDD ni Rust. `hooks/reinject.py` emite las líneas de SDD (desarrollo guiado por especificaciones) solo cuando existe `.specify/` o `docs/specs/`).
