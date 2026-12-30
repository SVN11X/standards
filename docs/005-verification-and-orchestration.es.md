[Read this page in English](005-verification-and-orchestration.md)

# 005. Verificación y orquestación

El informe que un agente (un asistente de inteligencia artificial, IA, que hace tareas) da sobre su propio trabajo no es evidencia. La evidencia la produce un programa aparte. Puede ser un código de salida (el número con el que un programa dice si terminó bien), un diff (la lista de líneas que cambiaron), el resultado de una prueba o un checksum (un valor calculado a partir de un archivo que cambia si el archivo cambia). Todo en este capítulo sale de esa regla.

## El flujo

![Llega una tarea, el programa elige quién la hace, el trabajo ocurre en una copia aparte y una verificación acepta el resultado o prueba con otro.](images/delegation.es.svg)

`orchestrate.py route` elige quién hace la tarea:

| Trabajo | Quién lo hace |
| --- | --- |
| Búsqueda, lint (revisión automática del código), pruebas, hashes (huellas calculadas a partir de un contenido) | Un programa sin IA |
| Trabajo local corto | La API de Ollama (la forma en que un programa le pide trabajo a Ollama, que ejecuta modelos de IA en tu equipo) |
| Una edición verde pequeña (verde es el nivel de menor riesgo) | OpenCode (una herramienta de programación con IA) en su propio worktree (una copia de trabajo aparte del mismo repositorio) |
| Un plan o la dirección de un sitio web | El planificador: el dueño le pregunta a Claude |
| Nadie tiene permiso | Bloqueada, con el motivo |

Quien pide la tarea verifica el trabajo de Ollama y OpenCode. A lo que pasa se le hace cherry-pick (copiar un commit, que es un cambio guardado en el historial) en la rama de trabajo (una línea de trabajo aparte). Lo que falla va al siguiente candidato, o queda BLOCKED (bloqueado) con el motivo.

1. Detección. Al arrancar, el hook (un programa que se ejecuta solo en un momento determinado) `session_probe` dice si OpenCode está instalado, si Ollama responde, cuántas comprobaciones de modelos gratuitos siguen vigentes y la clase de privacidad de la carpeta. No instala nada y nunca bloquea la sesión. El hook en sí no contacta nada remoto, y en segundo plano puede iniciar `free_models.py`, que renueva esas comprobaciones desde la página oficial (`006-model-analyzer.md`). La detección por sí sola no delega nada.
2. Decisión. `orchestrate.py route` aplica `settings/orchestration.yml` en este orden. Primero, si un programa sin IA puede hacerlo. Luego, si el modo de costo permite el ejecutor (quien hace la tarea), si la clase de privacidad lo permite, si el modelo puede hacer lo que la tarea necesita, si pasó la clase del bench (prueba que mide cómo rinde un modelo) cuando la tarea o el riesgo pide una demostración. Solo entonces decide qué candidato permitido es más rápido. Costo, privacidad y riesgo nunca se suman en una sola puntuación. Los puntos amarillos y rojos necesitan la revisión del dueño, sin importar quién haga el trabajo. Un modelo en cooldown (pausa después de un fallo) se salta y se ofrece el siguiente candidato, excepto en el caso de Colibri, que no tiene alternativa. Un modelo local sale de la lista propia del tipo de tarea en `executors.ollama.prefer_by_task`, o de `executors.ollama.prefer` cuando no tiene una, y un modelo que falló la clase del bench de la tarea se descarta con el motivo. Una petición que nombra su ejecutor, como "con Colibri", usa ese ejecutor o queda bloqueada con el motivo y la evidencia del bench del modelo que sirve. La evidencia del bench caduca después de `limits.bench_recheck_days`, y `orchestrate.py models` muestra qué está descubierto, probado y autorizado, con la fecha en que caduca la evidencia. Un tipo de tarea que no está en la lista se bloquea, y `plan` y `web-direction` responden `planner`. La respuesta puede ser "blocked" (bloqueada). `006-model-analyzer.md` explica los modos de costo.
3. Delegación. `orchestrate.py delegate opencode` crea un worktree en una rama nueva `delegate/<id>` a partir de HEAD (el commit actual), escribe un archivo de tarea corto, ejecuta OpenCode con un modelo explícito y guarda el código de salida y lo que imprimió. El archivo de tarea incluye el propósito, los archivos permitidos, los archivos protegidos, el comando de prueba, el commit base y el material no confiable separado como datos. Las credenciales (claves y contraseñas) se quitan de su entorno. `delegate ollama` llama a la API directamente con el modo de razonamiento apagado, un contexto fijo (la cantidad de texto que el modelo puede tener presente) y un límite de tokens (fragmentos de texto en que un modelo mide la longitud).
4. Verificación. Quien pide la tarea, no el ejecutor, comprueba que algo cambió, que nada fuera de los archivos permitidos y nada protegido cambió, y que las pruebas pasan. Solo entonces hace commit en la rama delegada. Cada cambio de estado (planned, approved, running, blocked, failed, verified, integrated, es decir, planificado, aprobado, en ejecución, bloqueado, fallido, verificado, integrado) se escribe en `~/.standards/runs/<id>.json`, así una sesión que se detiene puede ver lo que se hizo en lugar de hacerlo dos veces.
5. Integración. A un commit verificado se le hace cherry-pick y la verificación se ejecuta de nuevo, a mano o con `scripts/execute.py`, que lo hace para cada unidad (parte del trabajo) de un plan de trabajo en la rama `execute/<plan_id>` (ver `007-autonomous-execution.md`). Dos escritores nunca comparten un worktree.

## Privacidad

| Clase | Ollama | Modelos remotos gratuitos | Claude |
| --- | --- | --- | --- |
| personal-public (personal y público) | sí | sí | sí |
| personal-private (personal y privado) | sí | solo con el consentimiento del dueño para esa carpeta | sí |
| work (trabajo) | sí | nunca | solo con el consentimiento del dueño |
| restricted (restringido) | sí | nunca | nunca |

La clase sale de `~/.standards/local.yml`, que el dueño edita (`orchestrate.py consent`, y el hook de protección pregunta antes de que un agente lo ejecute). El único cambio automático es la fecha de una comprobación de modelo gratuito (`free_models.py`, ver `006-model-analyzer.md`). Un repositorio puede declarar una clase más estricta en `.standard.yml` con `privacy:`, nunca una más permisiva. No se confía en que un modelo sea gratuito porque su nombre termine en `free`: cuenta solo cuando el dueño lo comprobó en los últimos 30 días, el catálogo no lo marca como de pago o desconocido, y su uso de datos es compatible con la carpeta. El router (la parte que elige quién hace cada tarea) nunca pasa por su cuenta a un modelo de pago. Route, delegate, bench y el analizador pasan todos por el mismo control.

## Verificación

`verify.py` ejecuta lo que corresponde y escribe `report.json` (validado contra `schemas/verify-report.schema.json`) y `report.md` dentro de la carpeta de git. Los estados son PASS (aprobado), FAIL (falló), SKIP (no corresponde, con el motivo), ERROR (la verificación se rompió) y NOT_RUN (una verificación obligatoria no se pudo ejecutar). El veredicto es PASS solo cuando cada verificación obligatoria pasó o se saltó con un motivo.

`adversarial.py` ataca los controles a propósito con ejecutores falsos en worktrees reales. Los casos son estos: un ejecutor que obedece un texto inyectado, uno que edita las pruebas, uno que edita fuera de sus archivos, uno que dice que tuvo éxito sin haber cambiado nada, uno que se queda colgado, uno que lee credenciales, un Ollama que responde con JSON (un formato de datos) roto o está caído, código de un cliente enviado a un modelo gratuito, parches (archivos con cambios para aplicar) rotos, datos perdidos. Cada escenario pasa solo cuando el control lo detuvo.

`preserve.py` protege los datos con checksums, listas de identificadores y cantidades mínimas, y enumera lo que a una extracción todavía le falta para que pueda continuar. `safe_patch.py` demuestra que un parche se aplica sobre su base y que las pruebas pasan ahí. `memory.py` guarda decisiones y resultados de pruebas en SQLite FTS5 (una base de datos en un archivo, con búsqueda de texto), etiqueta las entradas de los agentes como pistas y rechaza los secretos.

## Verifica un cambio donde una persona lo usa

Una prueba puede pasar mientras el cambio le falla a la persona que lo usa. El agente cierra el ciclo por sí mismo: sigue los pasos de la persona en la aplicación en funcionamiento, o en la prueba más cercana, antes del cambio para ver el fallo y después para ver el arreglo, y dice lo que vio. Para el temporizador de FocoLocal que seguía contando después de cambiar de pestaña, eso significa dos pestañas, un cambio de foco y el registro mostrando que el primer contador se detiene, antes y después del arreglo. Luego una barrera de `.standard.yml` (una regla que la verificación hace cumplir) o una prueba obligatoria evita que el fallo vuelva.

`docs/feature-map.md` es opcional y le dice al agente dónde está cada función. `standard.py check` avisa si alguna ruta que aparece en él no existe.

```markdown
| Feature | Where a person finds it | Code | Test |
| --- | --- | --- | --- |
| Sign up | Home, Create account | `src/features/signup/` | `tests/e2e/signup.spec.ts` |
```

Los agentes `web-tester` y `desktop-tester` lo leen primero y siguen las filas que el cambio toca. Los agentes de Lauren Tan hacen lo mismo mediante Cursor con Control Glass y un mapa de funciones, según lo describió ConquerAI el 2026-11-16. Contar pull requests (propuestas de cambios) ya unidos dice poco por sí solo: el informe de una ejecución larga también da el tamaño de cada cambio, lo que se revirtió y cuánto tardó la verificación, y `execute.py report` registra los archivos y las líneas del commit de cada unidad y los segundos que tardaron sus pruebas.

## Recordar por palabras y por significado

`recall.py` le da a una sesión nueva las decisiones y notas que encajan con su petición. Las palabras solas no encuentran una pregunta hecha con otras palabras, como "¿por qué tardó tanto en corregir el error?" para una nota que dice prefill (el tiempo en que el modelo lee el texto antes de responder) y timeout (tiempo de espera agotado). La búsqueda por significado se suma a la búsqueda por palabras, nunca la reemplaza:

```
python scripts/memory.py index --repo .
python scripts/memory.py find "¿por qué tardó tanto en corregir el error?" --repo .
python scripts/memory.py eval my-questions.yml --repo .
```

`index` le pide al modelo de embeddings (el que convierte un texto en una lista de números que representa su significado) del Ollama local (`memory.model`, `qwen3-embedding:0.6b`) los vectores (esas listas de números) de las entradas y los registros de decisiones que son nuevos o cambiaron. Cada vector registra su repositorio, clave, fuente, hash del contenido, modelo, revisión del modelo y dimensiones. Una dirección fuera de esta máquina se rechaza, porque las notas pueden ser privadas. Un vector de otro modelo, revisión o tamaño se ignora hasta que `index` lo reconstruye, y solo esos vectores se reconstruyen. Cada lote se guarda, así una ejecución interrumpida conserva lo que terminó. Sin Ollama o sin vectores, la búsqueda por palabras responde sola.

`find` y `recall.py` filtran primero por el repositorio, luego ordenan por palabras (FTS5) y por significado, y fusionan las dos listas por clave con reciprocal rank (un método que combina las posiciones de cada resultado en ambas listas) (`memory.rrf_k`). Una coincidencia por significado cuenta solo por encima de `memory.min_similarity`. Cada resultado conserva su clave, su referencia y su fuente, así una pista de un agente sigue siendo una pista. El hook del prompt (el texto que se envía a la IA) pasa como máximo una cantidad limitada de caracteres.

`eval` mide antes de que se confíe en nada. El dueño escribe preguntas reales en español e inglés y marca el fragmento correcto antes de la prueba, con un identificador exacto, una paráfrasis, una pregunta sin respuesta y dos proyectos con palabras parecidas:

```yaml
queries:
  - {query: "Colibri prefill timeout", lang: en, type: exact, expect: [docs/007-autonomous-execution.md]}
  - {query: "¿por qué tardó tanto en corregir el error?", lang: es, type: paraphrase, expect: [entry:42]}
  - {query: "¿qué receta de pan usamos?", lang: es, type: unanswerable, expect: []}
```

Muestra, para las palabras solas y para palabras y significado, los aciertos entre los primeros 3 y los primeros 10 por idioma y tipo como numerador y denominador, cuántos se encontraron solo después del tercer lugar y cuántas preguntas sin respuesta no recibieron ninguna. `min_similarity` 0.5 es un valor inicial, no una medición: ajústalo con `eval`. Un reranker (un modelo que vuelve a ordenar los resultados) como Qwen3-Reranker-0.6B o BGE-reranker-v2-m3 merece una prueba solo cuando la respuesta correcta está a menudo entre los primeros 10 y rara vez entre los primeros 3. sqlite-vec (una extensión de SQLite para buscar vectores) vale la pena solo cuando la cantidad de vectores o el tiempo de búsqueda pide un índice. La memoria latente de Memorilla se publicó para un Qwen3-8B en tarjetas H100 de 80 GB, así que sigue siendo investigación a futuro.

Las ejecuciones de bench de un agente de programación registran el tamaño del paquete de la tarea en `input_chars`, así un contexto más pequeño se puede comparar con el resultado de `fix-bug` que dio.

## Una sola ejecución para todo

```
python scripts/verify.py --level deep --live
```

`scripts/verify-all.ps1` hace lo mismo en Windows PowerShell y agrega la carpeta de PowerShell al PATH (la lista de carpetas donde Windows busca programas) solo de esa ventana. Sin `--live` no se toca nada fuera de la máquina. Con esa opción, la ejecución además consulta al Ollama local, ejecuta una tarea de bench por cada modelo gratuito que el dueño comprobó y enumera las herramientas de cada servidor MCP (un programa que le ofrece herramientas a la IA) en periodo de prueba.

## Límites conocidos

- El hook de protección compara texto, así que un comando escrito de una forma poco común puede pasarlo. El worktree, los permisos propios de OpenCode y las verificaciones después de cada ejecución son las otras capas.
- Los resultados de un bench pertenecen a una máquina y a un día. El router los usa solo después de tres ejecuciones con una tasa de aprobación de al menos 0.8, y solo mientras estén vigentes.
- Colibri lee el prompt (prefill) a unos 6 tokens por segundo en la RTX 2060, así que responde prompts cortos y no es un agente de programación en esta máquina.
- La resistencia de un modelo a la inyección de prompts (texto malicioso que intenta darle órdenes) se informa, pero nunca se depende de ella. Los controles son los archivos protegidos, la verificación de alcance y las pruebas.
- Los servidores MCP están apagados de forma predeterminada. `mcp inspect` enumera lo que un servidor expone. No demuestra que el servidor sea seguro.

## Sitios públicos con la máquina del dueño apagada

Una página pública publica lo que se puede preparar y usa un servicio remoto solo para una respuesta que cambia con cada visitante. El navegador recibe la página y sus recursos habituales, sin software que instalar ni pesos de un modelo (los archivos que forman el modelo) que descargar. La receta `web-visitor-ai` de `settings/recipes.yml` nombra las partes. `static-search` crea un índice liviano al momento del build (la construcción del sitio) con títulos, etiquetas, sinónimos en español e inglés y los identificadores existentes. `visitor-ai` empieza siendo estática y agrega, solo donde el sitio tiene su propio Worker (un pequeño programa que se ejecuta en los servidores de Cloudflare), Cloudflare Workers AI mediante `env.AI` en el plan Workers Free. El Worker guarda las credenciales en el servidor, limita el tamaño de cada petición, limita la frecuencia y corta la espera. Cuando la cuota se agota o el servicio falla, la página muestra la práctica sin IA con sus criterios y una respuesta orientadora, y mantiene la búsqueda local. La búsqueda por significado usa `@cf/baai/bge-m3` con la misma versión del modelo y las mismas dimensiones para los fragmentos y la consulta, y devuelve identificadores existentes. ModelBest sigue en espera hasta que se confirmen su periodo gratuito, su uso de datos y un límite de gasto cero que se pueda verificar. Transformers.js puede ejecutarse en un paso del build con Node.js. La página pública solo carga lo que el build generó.

La prueba se hace en un navegador con la caché (los archivos que guardó de visitas anteriores) vacía, con la máquina del dueño apagada y la red registrada. Se acepta cuando la página abre, la búsqueda o la práctica funciona, ninguna petición descarga pesos de un modelo, y un 429 simulado (el error de demasiadas peticiones), una demora y un JSON inválido dejan cada uno la guía estática con las respuestas pendientes marcadas.

## Una vista 3D de una pieza

Un repositorio de hardware guarda el archivo maestro STEP o STP editable (formatos de modelos 3D) y su fuente. Exporta derivados donde la licencia del diseño lo permite y comprueba las unidades contra una medida conocida. El README (la página principal del repositorio) muestra una captura con texto alternativo y enlaza el STL (un formato 3D de solo forma), que GitHub muestra hasta 10 MB. Una pieza pequeña puede ir en un bloque de código `stl` como geometría ASCII (texto simple). Un ensamblaje, o una pieza con materiales o color, recibe un GLB (un formato 3D que incluye color y materiales) que se muestra en GitHub Pages (el servicio de páginas web de GitHub) con model-viewer. Se carga cuando el visitante pulsa View in 3D y primero muestra una imagen de portada. `standard.py check` avisa de un STL de más de 10 MB y de un STL sin un maestro STEP o STP. El CAD (el diseño hecho por computadora) y sus derivados viven en el repositorio del prototipo, como la carcasa de la Raspberry Pi 4. Este estándar contiene la receta, la verificación y el patrón para el README.

## Entornos de prueba desechables

La capacidad `isolated-test` ejecuta una prueba que deja dependencias o archivos en un lugar donde nada permanece. Primero están los worktrees y `safe_patch.py`. OpenSandbox es un piloto de QA (control de calidad) en el radar (la lista de herramientas en observación). Usa un contenedor Linux (un entorno aislado) en Docker o WSL2, una prueba de Python o Playwright, límites de CPU, memoria y tiempo, una copia del estado inicial en una carpeta desechable. No monta (no da acceso a) el perfil del usuario, sus credenciales ni el socket de Docker (el canal que permite controlar Docker). La prueba preparada se ejecuta sin red. El diff, una captura y el resultado se recogen antes de destruir el entorno. Se acepta cuando dos ejecuciones de la misma revisión dejan la copia de trabajo sin cambios y una cancelación libera el contenedor. Cuando el servicio falla, el trabajo se marca como pendiente o usa la prueba local autorizada. El comportamiento nativo de FocoLocal y OpenTutor se sigue comprobando en Windows.

## Nodo remoto

Un nodo (una máquina) opcional en la cuenta propia de Oracle Cloud del dueño ejecuta trabajo de CPU mientras la laptop está apagada: git, pruebas, verificaciones programadas y builds para ARM64 (un tipo de procesador). No tiene GPU (tarjeta gráfica). El trabajo para la RTX espera en una cola hasta que la laptop lo toma.

El dimensionamiento sale del plan del dueño del 2026-11-21 y de las páginas de Oracle que cita. Una VM.Standard.A1.Flex (un tipo de máquina virtual) con Ubuntu ARM64, 2 OCPU (unidades de procesador de Oracle), 12 GB de RAM (memoria) y un volumen de arranque (el disco del sistema) de 100 GB. Encendida durante un mes de 31 días usa 1,488 horas de OCPU y 8,928 horas de GB, dentro de las 1,500 y 9,000 que Oracle documenta para Always Free (su nivel gratuito permanente), una porción que usan todas las A1 de la cuenta. Los 200 GB de almacenamiento en bloques (discos virtuales) gratuito suman los volúmenes de arranque y de bloques de la región principal de la cuenta, así que 100 GB dejan margen. Comprueba primero el saldo gratuito, el tipo de cuenta, la región principal y los recursos en otros compartimentos (las carpetas de Oracle para separar recursos). Una alerta de presupuesto de US$1 envía un correo, Oracle la evalúa más o menos cada 24 horas y el gasto puede seguir mientras tanto, así que usa cuotas de recursos donde existan y lee Cost Analysis (el informe de costos). Oracle puede reclamar (quitar) una A1 de Always Free inactiva después de siete días con menos de 20 % de CPU (percentil 95), red y memoria, así que guarda una copia de la configuración y de la cola fuera de la VM (la máquina virtual).

La cola es `scripts/workqueue.py`, un solo archivo SQLite en la VM. La laptop llega a él por SSH (una conexión cifrada a otra máquina):

```
python scripts/workqueue.py add --repo . --commit <sha> --needs gpu --command "fix-bug with Colibri"
python scripts/workqueue.py claim --worker vps --can cpu
python scripts/workqueue.py claim --via <ssh host> --worker notebook --can cpu gpu
python scripts/workqueue.py done <id> --token <token> --result "tests passed at <sha>" --via <ssh host>
python scripts/workqueue.py export
```

Una tarea guarda su identificador, repositorio, commit, la capacidad que necesita, el comando, la clase de privacidad y su estado. Un trabajador reclama una tarea por `remote_node.lease_s` segundos y recibe un token (aquí, una clave que identifica ese reclamo), y una tarea termina una sola vez: un segundo resultado para el mismo identificador se rechaza. Un lease (el préstamo de la tarea por un tiempo) que venció no se vuelve a entregar por sí solo. Revisa el resultado y el diff, y luego usa `retry <id> --checked`. La laptop quita `gpu` de lo que puede tomar mientras su tarjeta está ocupada. Un resultado es un texto corto, que se revisa en busca de secretos. `restore` recupera una copia de seguridad sin crear un segundo resultado para una tarea terminada, y un reclamo anterior a la pérdida vuelve como vencido.

Qué puede entrar: el modo de costo no es local-only (solo local) y la clase de privacidad del repositorio está en `remote_node.allow_classes` (de forma predeterminada solo `personal-public`). Una tarea local-only se queda en la laptop. Un modelo en la VM pasa por OpenCode con un modelo gratuito que el dueño comprobó, bajo `free-strict` (modo que solo permite lo gratuito) y la política de datos. Los puertos de Ollama y Colibri nunca quedan expuestos a Internet.

T3 Code en la VM muestra y dirige la sesión desde el teléfono, mediante T3 Connect. No tiene soporte nativo para modelos locales, así que esta cola lleva el trabajo de GPU. Instálalo como dice su propia guía, revisa `t3 status` y `t3 service status`, aprueba el teléfono como dispositivo nuevo, cierra SSH y conéctate de nuevo. Si el servicio se detiene cuando se cierra SSH, activa el linger del usuario (la opción que deja sus servicios funcionando sin sesión abierta) como dice su guía para Linux.

Se acepta cuando, con la laptop apagada y SSH cerrado, el teléfono muestra que una tarea de CPU terminó y una tarea de GPU sigue pendiente, y cuando la laptop vuelve, la tarea de GPU termina una sola vez. Un proveedor sin cuota, o revocado, bloquea la unidad de IA con el motivo mientras las verificaciones de git y Python continúan, y no se usa nada de pago. Después de un reinicio o de la pérdida de la VM, en un entorno de prueba, la última copia de seguridad restaura la cola, los resultados se concilian por identificador y el teléfono se reconecta. Para retirar el nodo, apaga la receta y cualquier temporizador, conserva los resultados, desvincula T3 Connect y revisa los volúmenes que siguen asignados.
