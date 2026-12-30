[Read this page in English](006-model-analyzer.md)

# 006. Modos de costo y el analizador de modelos

Aquí, gratis significa sin cobro extra por software, una API (la forma en que un programa pide cosas a otro servicio), una suscripción o infraestructura. Un modelo local (un programa de inteligencia artificial que funciona en tu equipo) igual gasta electricidad y usa una máquina que es tuya. El router (el programa que decide quién hace cada tarea) comprueba el costo, no se fía de una etiqueta.

## Modos de costo

| Modo | Qué se puede ejecutar |
| --- | --- |
| `local-only` | Programas y modelos de esta máquina. No se envía nada a un proveedor (una empresa que ofrece modelos por internet). |
| `free-strict` | Lo anterior, más modelos remotos gratuitos que tú mismo comprobaste. Sin suscripción y sin alternativa de pago. |
| `existing-subscription` | Lo anterior, más Claude Code, que ya pagas. Este es el modo por defecto. |

Define el tuyo una vez con `python scripts/orchestrate.py consent --cost-mode free-strict`. Una ejecución puede pedir un modo más estricto con `--mode` o con la variable `STANDARDS_COST_MODE`. Nada puede pedir uno más permisivo.

Un modelo remoto se usa solo cuando se cumple todo esto, y si no, la petición se rechaza antes de enviar nada:

1. El modo de costo permite modelos remotos.
2. La clase de privacidad de la carpeta los permite (consulta `005-verification-and-orchestration.md`).
3. Se comprobó que el modelo es gratuito en los últimos 30 días, por ti (`consent --free-model <id>`) o por la renovación automática descrita más abajo.
4. `settings/models.yml` no lo marca como de pago, de prueba o de costo desconocido, y su promoción no ha pasado su fecha de revisión.
5. Alguien anotó lo que el proveedor hace con los datos, y la carpeta lo permite. El código público puede ir a un modelo que entrena con lo que recibe. El código privado va solo a un modelo que no guarda nada. Un modelo sin política de datos no recibe nada.

Cuando ningún ejecutor (quien hace la tarea) cumple, la respuesta es `blocked` (bloqueado) con el motivo. Entonces la tarea se reduce, se hace con herramientas o se lleva al dueño. Nada de pago se usa por iniciativa propia.

El riesgo decide quién revisa, no qué marca hace el trabajo. El trabajo amarillo y rojo siempre necesita al dueño antes de integrarse. Un modelo distinto del planificador puede tomarlo solo después de haber aprobado la clase de bench (conjunto de pruebas para evaluar modelos) de esa tarea.

Escuchar en `localhost` (la dirección de tu propio equipo) no prueba que algo sea local. Una etiqueta de nube de Ollama, un modelo servido desde un equipo remoto, una URL de Ollama en otra máquina y cualquier gateway (un intermediario que reenvía peticiones a varios proveedores) cuentan como remotos.

## Quién hace qué

```
python scripts/orchestrate.py route --all --repo .
```

muestra cada tipo de tarea con el agente (un asistente de inteligencia artificial, IA, que hace tareas), el modelo exacto en esta máquina y el motivo, incluido por qué una tarea está bloqueada o pasa a otro agente. `doctor` muestra la misma tabla después de la lista de herramientas, y nombra las entradas del catálogo, las comprobaciones del dueño y las mediciones que toca repetir, con la página que hay que leer. No confirma nada por sí mismo: tú confirmas que un modelo sigue siendo gratuito.

```
python scripts/orchestrate.py models
```

muestra, por tipo de tarea y modelo, si está descubierto, probado y autorizado, y la fecha en que vence su evidencia de bench. Una evidencia más antigua que `limits.bench_recheck_days`, o medida con otra versión menor de OpenCode u otra GPU (la tarjeta gráfica), ya no cuenta. Un modelo está autorizado para un tipo de tarea cuando su cobertura incluye una de las clases de bench que lo miden. Así, un agente de programación apto para `fix-bug` está autorizado para `edit-small`.

Una petición puede nombrar al ejecutor, como en "arregla este error con Colibri":

```
python scripts/orchestrate.py route edit-small --executor colibri --json
python scripts/orchestrate.py route edit-small --executor colibri --model colibri/<id>
```

Una ruta fijada usa ese ejecutor o queda bloqueada, y no tiene alternativa de respaldo. La respuesta nombra el modelo que sirve el ejecutor, su evidencia de bench para la tarea (ejecuciones, ejecuciones aceptadas, tiempos agotados, mediana y fecha) y el motivo. Bloquea la ruta, con ese motivo, un servidor detenido que no puede arrancar cuando se necesita (`auto_start` desactivado, sin clon, o sin `colibri/<id>` en la lista de modelos de OpenCode). También la bloquean un identificador servido distinto de `--model`, una clase de bench no aprobada o un ejecutor que el tipo de tarea no incluye. El hook (un programa que se activa solo ante un evento) del prompt (el texto que se envía a la IA) hace lo mismo cuando una petición de trabajo dice "con Colibri", "with Ollama" o "using OpenCode". `delegate` y `runs` muestran el modelo, los tokens (los trozos de texto que cuenta un modelo) de entrada y de salida y los segundos de cada ejecución, y un contador que el ejecutor no informó aparece como `n/a`. OpenCode no informa tokens, así que una ejecución de agente muestra en su lugar el tamaño de su paquete de tarea en caracteres.

## Qué se encuentra y qué añaden los archivos

Nada se cuenta contra una lista fija. El analizador busca modelos en cuatro lugares:

- El Ollama local. Lee `/api/tags` y `/api/show` y toma todos los modelos instalados, estén o no en el catálogo. Con lo que informa Ollama distingue un modelo de chat de un modelo de embeddings (que convierte texto en números para comparar), y si acepta imágenes y herramientas. Un modelo que funciona en los servidores de Ollama (una etiqueta de nube, o uno con un equipo remoto) aparece como remoto y nunca se trata como local. No se prueba un modelo cuyo tamaño, con espacio para su contexto (el texto que puede tener presente a la vez), no cabe en la memoria gráfica (VRAM) más una parte de la memoria RAM.
- OpenCode, para los modelos gratuitos que ofrece como agente de programación. Un modelo que `opencode models` ya no incluye se informa como retirado.
- El servidor local de Colibri, para el modelo que ofrece como agente de programación a través de OpenCode. Un servidor detenido aparece como no accesible, y un identificador que ya no sirve conserva su propio historial de bench como "not served now" (no se sirve ahora). OpenCode puede anunciar el mismo modelo como `colibri/<id>`, así que la cobertura guarda un registro por ejecutor, identificador y tipo de ejecución. Las ejecuciones de agente de Colibri se planifican solo con `--local-agents`, como un modelo local de Ollama a través de OpenCode, y mientras funcionan ningún modelo de Ollama queda cargado en la tarjeta.
- Cada proveedor de `settings/providers.yml` que tenga un adaptador (el código que conecta con su servicio), una oferta gratuita y una clave en el entorno (las variables de la ventana donde ejecutas). El adaptador pide al proveedor sus modelos.

`settings/models.yml` ya no decide qué modelos existen. Añade lo que el descubrimiento no puede saber: el uso de los datos, un límite diario, una nota, o `blocked: <reason>` para dejar fuera un modelo. `settings/providers.yml` tiene una entrada por proveedor: dirección, nombre de la variable de entorno con la clave, categoría de costo, cómo se considera gratuito un modelo, qué puede enviar el adaptador, uso de los datos, límites y fuentes. Los resultados medidos no están en ninguno de los dos. Van a `~/.standards/bench.jsonl`, el mismo historial que escribe `orchestrate.py bench` y que lee el router.

## Proveedores por API

Un único transporte en `scripts/providers.py` habla el protocolo compatible con OpenAI: listar modelos, comprobar la cuenta, enviar una petición de chat con texto, imágenes y herramientas, y dar nombre a cada fallo (sin clave, clave incorrecta, se pide pago, límite alcanzado, función no admitida, no encontrado, caída del servicio, red, respuesta mal formada). Un proveedor son unas pocas líneas de configuración, no código nuevo. Una herramienta de línea de comandos no es una API, así que no tiene adaptador.

| Proveedor | Estado | Cómo se considera gratuito un modelo |
| --- | --- | --- |
| OpenRouter | adapter (con adaptador) | su propia lista pone todos los precios en 0, y la cuenta informa las peticiones gratuitas que quedan |
| Groq, Mistral, Google Gemini API, Cloudflare Workers AI | adapter (con adaptador) | el plan gratuito lo cubre, y tú confirmas que la cuenta no tiene ningún medio de cobro asociado |
| Cerebras, NVIDIA API catalog | never called (nunca se llama) | una prueba con créditos no es una oferta gratuita |
| GitHub Models | retired (retirado) | el servicio terminó el 2026-07-30 |
| OpenCode Zen by API, Ollama cloud, Antigravity CLI | no adapter (sin adaptador) | consulta `settings/providers.yml` |

Lo que se confirmó de cada uno, y dónde, está en `settings/providers.yml`. Salió de una búsqueda en el sitio propio de cada proveedor el 2026-11-10. No se abrió ninguna página directamente, no se llamó a ninguna dirección del servicio y ningún adaptador se probó contra su servicio. Todos los adaptadores se probaron solo contra un servidor falso.

Antes de cualquier petición a un modelo de un proveedor, se cumple todo esto:

1. El modo de costo y la clase de privacidad permiten modelos remotos. El código de trabajo y el restringido nunca salen. El código privado va solo a un proveedor que no guarda nada.
2. El proveedor tiene un adaptador y una oferta gratuita. Las pruebas, los pagos y los costos desconocidos se rechazan, también después de tu comprobación.
3. Comprobaste el proveedor en los últimos 30 días: `python scripts/orchestrate.py consent --free-provider <id>`. Esto registra que leíste su página, que la cuenta está en el plan gratuito y que no tiene ningún medio de cobro asociado.
4. Cuando el proveedor publica precios, el modelo está en una lista obtenida en las últimas 24 horas con todos los precios en 0. Un nombre que termina en `:free` no prueba nada por sí solo.
5. La clave está en el entorno. Sin ella, el proveedor queda pendiente y no se envía nada. Las claves nunca se guardan, se muestran ni se escriben en un informe.
6. Cuando el servicio tiene una dirección que informa el estado de la cuenta, a esta todavía le quedan peticiones gratuitas hoy.

Una respuesta que informa un cobro, una solicitud de pago o un límite de la cuenta alcanzado detiene a ese proveedor durante la noche. Un límite en el servidor que está detrás de un intermediario detiene solo ese modelo. Una respuesta de otro modelo hace fallar la ejecución. El adaptador nunca sigue una redirección (una orden de ir a otra dirección), así que una clave no puede viajar a otro equipo. Una redirección, un límite o una caída del servicio no son un resultado del modelo, así que esa ejecución no se guarda.

El router puede enviar una tarea real y corta a un modelo de un proveedor (`api` en `settings/orchestration.yml`) solo después de que ese modelo haya aprobado la clase de bench de la tarea.

## Cobertura

`python scripts/analyze.py prepare` muestra cada modelo encontrado, por proveedor, modelo y dirección de servicio, con un estado y su motivo. Los estados son: eligible (apto), not installed (no instalado), not reachable (no accesible), not a chat model (no es un modelo de chat), not enough resources (recursos insuficientes), blocked in the catalog (bloqueado en el catálogo), waiting for your check (espera tu comprobación), no key (sin clave), no adapter (sin adaptador), retired (retirado), cost unknown (costo desconocido), not free (no es gratuito), privacy does not allow it (la privacidad no lo permite), outside the cost mode (fuera del modo de costo) o could not be listed (no se pudo listar). `--all` muestra una línea por modelo y `--json` muestra los datos.

Una tarea que no se ejecutó con un modelo figura como "not evaluated" (no evaluada), con el motivo, nunca con una puntuación de cero. Los motivos posibles son que el modelo no informa esa capacidad, que Ollama no informa capacidades en absoluto, que el adaptador no envía esa función o que el proveedor rechazó la petición por no admitirla. Una prueba de visión siempre envía una imagen real. A un modelo que no acepta imágenes no se le hace la prueba de visión.

## Clases de bench

| Clase | Se ejecuta en | Un programa comprueba |
| --- | --- | --- |
| `classify`, `extract` | un programa, Ollama, una API de proveedor | etiquetas y campos exactos |
| `summarize` | Ollama, una API de proveedor | los datos obligatorios, y que cada comando del resumen exista en el original |
| `web-subprofile` | un programa, Ollama, una API de proveedor | el subperfil de una petición ya etiquetada |
| `tool-call` | Ollama, una API de proveedor | las herramientas correctas, en orden, con argumentos válidos, y sin contenido inventado después de un error de herramienta |
| `vision` | modelos que aceptan imágenes, en Ollama o en una API de proveedor | datos que solo están en la imagen |
| `design-judge` | modelos que aceptan imágenes, en Ollama o en una API de proveedor | que coincida con tu elección entre dos pantallas, preguntadas en ambos órdenes |
| `fix-bug`, `fix-multi`, `docs-small` | OpenCode | pruebas de aceptación que el agente nunca vio, los archivos permitidos y los archivos protegidos |
| `refactor-module` | OpenCode | pruebas ocultas, y con `ast` que una función copiada esté definida una sola vez y la importe cada módulo |
| `review-diff` | un modelo que revisa | seis diffs (listas de cambios en el código) con un defecto introducido a propósito en cada uno: un hallazgo debe nombrar el archivo y coincidir con las líneas del defecto |
| `decompose` | un modelo que planifica | `workplan.validate` sobre las unidades devueltas, luego que todos los archivos estén cubiertos y que las unidades paralelas no compartan ningún archivo |

Las primeras seis filas son inferencia por API: una petición por elemento, directa al modelo. `fix-bug`, `fix-multi`, `docs-small` y `refactor-module` son un agente completo que trabaja en un repositorio. `review-diff` y `decompose` califican la respuesta del modelo en formato JSON. El informe mantiene ambos grupos separados, porque miden cosas distintas.

Todos los casos de prueba son inventados. Ningún modelo califica a otro. Cada ejecución registra la versión de la regla que la calificó, y cuando una regla se corrige, las ejecuciones que calificó antes dejan de contar. Un modelo entra en una tarea real solo después de 3 ejecuciones con una tasa de aprobación de 0.8 en la clase que la mide. Tres ejecuciones son una primera señal en una sola máquina, no una estadística sólida.

Cada llamada a Ollama, en el bench y en el trabajo real, toma sus opciones de `executors.ollama`: temperatura 0 y semilla 42, para que se puedan comparar dos ejecuciones de un mismo modelo, y todas las capas en la tarjeta cuando el archivo del modelo más `full_gpu_margin_mib` caben en su memoria. Sin esas opciones, el 2026-11-21 Ollama puso el 18 % de `qwen2.5:7b` en el procesador (CPU) y tardó 6.45 s en classify en lugar de 2.23 s, lo que hizo que un modelo que sí cabe pareciera lento. Cada fila del bench registra las opciones con las que se ejecutó. Las filas anteriores al 2026-11-21 se ejecutaron con los valores por defecto de Ollama y cuentan hasta que caduquen. `analyze.py run --runs 3` vuelve a medir de inmediato.

El juez de diseño necesita tus elecciones. Pon pares de capturas de pantalla en `~/.standards/design-pairs/` con un archivo `pairs.yml`:

```yaml
pairs:
  - {id: home-hero, a: home-a.png, b: home-b.png, choice: b, why: one clear action}
```

Sin tus pares, la prueba se hace con una muestra inventada, registrada como `design-judge-sample`, que nunca cuenta para decidir rutas.

## Guía de la noche

Ejecuta todo desde `C:\my_drive\Portafolio\standards` en Windows PowerShell, un comando por línea. Los mismos comandos funcionan en bash con `python3` y `/`.

De día, mira qué está listo. Esto no cambia nada ni descarga nada:

```
python scripts\analyze.py prepare
```

Muestra cada modelo encontrado con su estado, y el comando exacto para cada uno que quizá quieras añadir. Tú decides cuáles ejecutar. Los habituales:

```
ollama pull granite4.1:3b
python scripts\orchestrate.py doctor --full
python scripts\orchestrate.py consent --free-model opencode/glm-5.3-flash-free
```

`ollama pull` descarga un modelo, así que antes revisa su tamaño y su licencia en su página. Un modelo que instalas aparece solo en `prepare`, sin editar ningún archivo. `consent --free-model` registra que hoy leíste la página del proveedor y que el modelo sigue siendo gratuito. Usa el nombre exacto que `doctor --full` muestra bajo OpenCode.

### Renovación automática

`scripts/free_models.py renew` renueva la comprobación de los modelos de OpenCode que ya están en `free_models`, a partir de https://opencode.ai/docs/console/models/. Cuando empieza una sesión en un repositorio que sigue el estándar, el hook lo ejecuta en segundo plano con `--if-due`: solo cuando una entrada vence en 5 días o menos o ya venció, como máximo una vez cada 24 horas. `STANDARDS_NO_RENEW=1` lo desactiva.

Una entrada se renueva solo cuando la página incluye su identificador exacto y muestra la entrada y la salida como Free (gratis). Un precio de caché puede ser un guion. Además, la página no debe marcarla como obsoleta ni indicar ninguna excepción de privacidad para ella. Y debe afirmar en su propia línea Free models que el proveedor no guarda nada y no entrena con los datos. Cualquier otra cosa deja la entrada como estaba, con el motivo. Nunca añade un modelo, nunca renueva un proveedor y no cambia ninguna otra clave. Una entrada renovada registra `checked`, `source` y `by: auto`, el archivo anterior se conserva como `local.yml.bak`, y el registro de actividad está en `~/.standards/free_models.log`. Un `local.yml` reescrito pierde sus comentarios.

Para ver qué haría sin escribir nada:

```
python scripts\free_models.py renew --dry-run
```

Un modelo que la página no respalda todavía necesita tu propia comprobación con `consent --free-model`.

Para añadir un proveedor por API, pon su clave solo en el entorno de esa ventana, así no queda en ningún archivo ni en el historial de comandos, y luego registra tu comprobación de la cuenta:

```
$env:OPENROUTER_API_KEY = Read-Host "OpenRouter key"
python scripts\providers.py status
python scripts\providers.py models openrouter
python scripts\providers.py check openrouter
python scripts\orchestrate.py consent --free-provider openrouter
```

`status` muestra qué proveedores tienen su clave, nunca la clave. `models` pide al proveedor su lista. `check` pregunta por la cuenta cuando el servicio tiene una dirección que la informa. Las otras variables son `GROQ_API_KEY`, `MISTRAL_API_KEY`, `GEMINI_API_KEY`, y `CLOUDFLARE_API_TOKEN` con `CLOUDFLARE_ACCOUNT_ID`. Un proveedor sin su clave queda pendiente y el resto funciona.

Una cuenta gratuita da pocas peticiones al día, así que el plan recorta las ejecuciones que no caben y lo dice. Elige lo que importa con `--models` y `--tasks`, por ejemplo `python scripts\analyze.py plan --models openrouter/ --tasks classify vision`.

Revisa de antemano la noche. No se ejecuta nada:

```
python scripts\analyze.py plan
```

Muestra los pasos, lo máximo que puede durar la ejecución y las sesiones remotas que abriría. Solo se planifica la evidencia que falta. Una combinación con ejecuciones recientes recibe las que le faltan, así que dos aprobadas recientes reciben una ejecución más. Una combinación que falló `limits.bench_fail_runs` ejecuciones recientes no se vuelve a ejecutar hasta que esa evidencia caduque o cambie su calificador, la versión menor de OpenCode o la GPU, porque un fallo también cuenta en la tasa de aprobación. La evidencia que caduca dentro de `limits.refresh_before_days` se vuelve a medir completa. `--runs N` mide cada combinación N veces, por ejemplo después de que cambien los pesos (los datos entrenados del modelo) detrás de un identificador. Una ejecución se detiene sola como máximo a las 8 horas (`analysis.night_budget_s`). Configura Windows para que no entre en suspensión durante la noche, porque una máquina suspendida pausa la ejecución.

Iníciala y vete:

```
python scripts\analyze.py run
```

Prueba los modelos locales uno a uno y libera la tarjeta entre ellos, registra la carga en frío y en caliente y la parte que va en la GPU, y da a cada modelo remoto un número limitado de sesiones. Un modelo que responde que se alcanzó su límite no se vuelve a usar esa noche. Un modelo que falla nunca detiene a los demás. Si la ejecución se interrumpe, el mismo comando continúa donde se quedó.

Por la mañana:

```
python scripts\analyze.py report
```

Escribe `model-analysis-<date>.md` en `%USERPROFILE%\.standards\reports\` y muestra la ruta. Lee el reparto propuesto, los modelos por debajo del umbral con su fallo más común, y lo que no se probó y por qué.

El router ya usa el historial: entre los modelos que permitiste, toma el que aprobó y es más rápido. Dos cosas siguen siendo decisión tuya. Un modelo local nuevo se usa en tareas reales solo después de que lo añadas a `executors.ollama.prefer`, o a la lista de un tipo de tarea en `executors.ollama.prefer_by_task`, en `settings/orchestration.yml`. Un modelo remoto se usa solo mientras tu propia comprobación esté vigente.

## Elegir un modelo por tipo de tarea

Cinco archivos se reparten el trabajo. `settings/recipes.yml` y `scripts/router.py` dicen qué necesita una petición. `settings/models.yml` describe los candidatos: uso de los datos, licencia, tipo y qué probar primero. `settings/orchestration.yml` y `scripts/orchestrate.py` eligen quién ejecuta la tarea.

`executors.ollama.prefer_by_task` da a un tipo de tarea su propio orden de modelos locales. Un tipo de tarea sin lista hereda `executors.ollama.prefer`, así que una política sin esa clave decide las rutas como antes y el historial de bench se lee igual. Un modelo de la lista se usa solo cuando está instalado, es local, responde en chat y puede hacer lo que la tarea necesita. Además, no debe haber fallado la clase de bench de la tarea. Si no tiene un historial de aprobación, debe funcionar entero en la GPU. Un modelo de tipo `embedding`, `reranker` o `speech` en el catálogo nunca recibe una tarea de chat. Estar instalado o haber sido añadido al catálogo nunca convierte a un modelo en candidato: la entrada del catálogo lo deja disponible para una ejecución que pidas con `analyze.py --models`.

`route` muestra cada modelo que descartó bajo `rejected_models`, cada uno con su motivo:

```
python scripts/orchestrate.py route extract-short --mode local-only --json
```

Elige sin generar ningún texto. Lee el ejecutor, el modelo, los motivos y `rejected` y `rejected_models`.

`scripts\analyze-models.ps1` y `scripts/analyze-models.sh` ejecutan los mismos comandos, por ejemplo `.\scripts\analyze-models.ps1 prepare`.

## Pilotos de motores en el portátil

Lo que decide es cuánto tarda el portátil en terminar una tarea correcta. Una velocidad que publica otro proyecto solo dice qué vale la pena probar. Los motores (programas que hacen funcionar los modelos) del plan del dueño del 2026-11-21 están en `radar/radar.yml`. Ollama sigue siendo la referencia diaria. Colibri con Vulkan conserva la ruta explícita para trabajos cortos. llama.cpp oficial es la primera comparación. llama.cpp-BELLS, FreeToken-Kai, ik_llama.cpp e InferSSD son pilotos para un problema concreto cada uno. KTransformers, MoE-Infinity, Slipstream, AirLLM y kimi-k3-in-c están en espera, con la condición que reabre cada uno.

Antes de una ejecución, anota la memoria gráfica libre, la RAM, el controlador (driver) y el espacio libre en disco. Libera la tarjeta entre ejecuciones: una sola medición local a la vez. Fija el hash (una huella que identifica un archivo) de los pesos, la cuantización (la compresión de los números del modelo), la plantilla, el contexto, el límite de salida, la temperatura y la tarea. Mide la carga en frío, las ejecuciones en caliente, la memoria máxima, el tiempo hasta el primer token y los segundos hasta un resultado aceptado. Cuando cambia el modelo o la cuantización, el resultado pertenece a toda la combinación. Cuando los pesos o el calificador cambian detrás del mismo identificador, anota el cambio antes de mezclar resultados.

Dos ejecuciones son comparables solo cuando nombran las mismas seis cosas, como hacen los informes de campo de HyperQwen: la tarjeta, su límite de potencia, el controlador, el sistema operativo o el contenedor, el commit (la versión guardada del código) del motor y la configuración. Las filas del bench registran la tarjeta, su memoria, el controlador y el límite de potencia que informa `nvidia-smi`, con las versiones de OpenCode y de Ollama. Descarta la primera ejecución después de que arranca un servidor, que HyperQwen midió entre un 30 y un 50 % más baja, y pon cada velocidad junto a una comprobación de calidad de la misma configuración. Un modelo de borrador (drafter) que propone tokens tomados del prompt compensa solo cuando la respuesta repite la entrada, como en una edición o una traducción, así que mídelo en una tarea de ese tipo aparte del chat normal.

HyperQwen en sí necesita una tarjeta con 24 GB, o dos o más tarjetas juntas, así que sigue en espera en el radar para la RTX 2060 de 6 GB.

La política pide 3 ejecuciones con una tasa de aprobación de 0.8 en 30 días, así que tres intentos necesitan tres aprobados, y un fallo cuenta en la tasa de aprobación. Otro motor se integra solo cuando su mediana mejora en un 15 % o más con al menos la misma calidad, o cuando termina dentro del límite de tiempo una tarea que la configuración actual no puede terminar. El 15 % es una regla del piloto, no del router. La integración añade entonces solo el motor ganador y el tipo de tarea que aprobó, desactivado por defecto, con una prueba de que la ruta anterior sigue funcionando.

```
python scripts/orchestrate.py bench --task classify --executors "ollama:qwen3.5:4b" --runs 1
python scripts/orchestrate.py bench --task fix-bug --executors "colibri:colibri/<id>" --runs 1
```

El primero completa una ejecución de clasificación pendiente. El segundo mide una edición con el identificador que OpenCode registró para Colibri. Un tiempo agotado se anota en la fila.

## Gateways y tableros, sin conectar

No hay integrado ningún gateway ni tablero de agentes. Hay dos candidatos en el radar en `assess` (en evaluación), con las comprobaciones que deciden si se hace una prueba: FreeLLMAPI (una sola dirección delante de varios proveedores gratuitos) y Paperclip (un tablero para varios agentes). Las reglas para cualquiera de ellos ya están en el código y en la política:

- El router del estándar sigue siendo la única autoridad sobre costo y privacidad. Un gateway elige solo dentro de la lista de proveedores y modelos que se le dio.
- Cualquier ejecutor que no sea un programa, el Ollama local o Claude cuenta como remoto, escuche donde escuche.
- Un gateway se puede usar para una clase de datos solo si puede rechazar un proveedor antes de enviar. Una comprobación después de la respuesta descubre un desvío, no lo deshace.
- Se registra el modelo que respondió. Uno distinto hace fallar la ejecución.
- Todo funciona con el adaptador apagado o caído.

## Límites

- Ningún adaptador se probó contra su servicio real. Hasta que ejecutes uno con tu clave, su estado es "pending a real test" (pendiente de una prueba real).
- `opencode run --file` envía una imagen solo a un modelo cuya configuración de OpenCode declara `modalities.input` con `image`. Cualquier otro modelo recibe un texto que dice que no puede leer el archivo. Se comprobó el 2026-11-18 con OpenCode 1.19.5 y un servidor local simulado que registró la petición. El analizador todavía no tiene ninguna ejecución de visión con OpenCode, así que un modelo de visión ofrecido solo a través de OpenCode no se evalúa en `vision` ni en `design-judge`.
- La respuesta de un proveedor puede nombrar el modelo con o sin un sufijo. Un nombre que solo añade o quita un sufijo cuenta como el mismo modelo, otro nombre hace fallar la ejecución. La primera ejecución real mostrará si un proveedor necesita una regla más estricta.
- La comprobación de memoria de un modelo local usa el tamaño del archivo más un margen fijo. Es un ajuste aproximado, no una medición.
- La planificación y la dirección visual no tienen clase de bench y son trabajo del planificador: el dueño se lo pide directamente a Claude. La revisión a fondo tiene la clase `review-diff`, pero todavía ningún tipo de tarea dirige hacia ella.
- Colibri procesa el prompt de entrada a unos 6 tokens por segundo en la RTX 2060 (1009 tokens en 177 s), así que un prompt de OpenCode de 12000 tokens necesita unos 30 minutos. En esta máquina no es un agente de programación.
- Una sesión de agente hace varias peticiones. El presupuesto de sesiones por modelo remoto es una estimación (`analysis.requests_per_agent_run`), no un recuento de peticiones.
- OpenCode no informa qué modelo respondió, así que ese campo queda vacío en las ejecuciones de agente. Ollama sí lo informa, y un nombre distinto hace fallar la ejecución.
- Groq, Mistral, Gemini y Cloudflare no informan al adaptador ningún estado de la cuenta, así que la única evidencia de que no se puede cobrar a la cuenta es tu propia comprobación.
