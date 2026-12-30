[Read this page in English](012-learning-visuals-writing.md)

# 012. Aprendizaje, material visual y redacción

Tres verificaciones sobre para qué sirve una página. ¿Enseña? ¿Sus imágenes y clips (videos cortos) llegan a todos los lectores, con su crédito (la mención del autor)? ¿Su texto ayuda al lector a hacer la tarea? Cada verificación tiene un programa para lo que se puede medir. También tiene un método para lo que solo las personas pueden mostrar. El router (la parte que decide qué se usa para cada petición) de `docs/011-request-router.md` les envía las peticiones.

## Aprendizaje

`scripts/learning_check.py` lee los bancos de preguntas de un repositorio, sin importar cómo se llamen sus campos, e informa dos clases de hallazgos.

- Los errores de integridad cambian el código de salida (el número que indica si el programa falló). Son un ítem (una pregunta) sin clave (la respuesta correcta), una clave que no nombra ninguna opción, un id repetido o dos opciones iguales.
- Los hallazgos sobre aprendizaje nombran su regla y el estudio que la respalda. Cubren las explicaciones que faltan y las opciones incorrectas sin su propio motivo. Cubren una clave que cae en una posición mucho más a menudo que por azar (prueba estadística chi-cuadrado con p < 0.01) y una clave que es claramente la opción más larga. También cubren "todas las anteriores" ("all of the above"), las preguntas negativas sin énfasis y las preguntas repetidas. Por último están los ítems sin tema o sin fuente, y los temas con menos de cinco ítems.

Primero lee el código del repositorio. Algunas páginas mezclan las opciones antes de mostrarlas. Ahí, una posición de la clave desequilibrada en los datos es solo una nota, porque quien estudia nunca la ve.

`skills/web-improve/references/learning-science.md` convierte la investigación en verificaciones para un sitio de estudio. Cubre la práctica de recordar de memoria, el repaso espaciado, la alternancia de temas y la retroalimentación que explica. También cubre los ejemplos resueltos, las palabras junto a los diagramas y preguntar qué tan seguro está quien estudia. Un sitio ayuda a aprender cuando quienes estudian recuerdan más después. Por eso la ficha dice qué medir antes de afirmarlo.

### Ejecución sobre los bancos de preguntas del dueño

El 2026-11-16, sobre clones superficiales (copias sin el historial completo) de tres repositorios públicos del dueño. Cada ejecución tardó menos de 0.13 s.

| Repositorio | Ítems | Errores | Hallazgos principales |
| --- | --- | --- | --- |
| test_dk_data_analyst | 731 | 1 ítem con dos opciones iguales | La clave es B en el 34% de los 418 ítems de cinco opciones donde se espera un 20%, y la página no las mezcla. La clave es claramente la opción más larga en el 37%. No se explica ninguna opción incorrecta. 9 "todas las anteriores", 5 preguntas negativas, 6 preguntas dos veces, 94 de 122 temas con menos de cinco ítems |
| GCP_Data_Engineer_Fieldnotes, escritos por el autor | 137 | ninguno | La clave es claramente la opción más larga en el 39% de 120 ítems de cuatro opciones, donde el azar da un 25%. 5 explicaciones cortas |
| GCP_Data_Engineer_Fieldnotes, importados | 349 | 2 ítems con dos opciones iguales | 306 ítems no explican nada y no se explica ninguna opción incorrecta, lo que coincide con su estado de preguntas de terceros sin revisar |
| nexocert | 216 | ninguno | 35 explicaciones cortas. La posición de la clave está desequilibrada en los datos, pero `src/components/Question.tsx` mezcla las opciones, así que es una nota |

La primera ejecución informó tres hallazgos falsos, y cada uno es ahora una prueba. Opciones de código que solo se diferencian en una comilla o un asterisco contaban como iguales. Un escenario que "no" hace algo ("does not") contaba como pregunta negativa. Se informaba una posición de la clave desequilibrada donde la página mezcla las opciones.

## Material visual

`scripts/media.py` tiene tres comandos.

- `search` consulta Openverse y Wikimedia Commons. Los dos devuelven la licencia (el permiso de uso) y el autor de cada archivo. Conserva solo las licencias que permiten uso comercial y cambios: CC0, dominio público, CC BY y CC BY-SA. El dueño puede pasar `--allow nc` o `--allow nd` para admitir más. Las palabras de búsqueda salen de la máquina. Por eso el router nunca lo ofrece en modo `local-only` ni para una carpeta `work` o `restricted`.
- `attach` guarda un resultado en el repositorio y escribe su crédito en `assets/CREDITS.json`. Rechaza una imagen sin texto alternativo (la descripción que se lee cuando no se ve la imagen), salvo que `--decorative` diga que no aporta nada. También rechaza una licencia que el dueño no permitió, una imagen con licencia y sin autor, y una ruta fuera del repositorio. Muestra el código `img` con ancho y alto.
- `audit` lee archivos HTML, Markdown y de componentes. Enumera las imágenes sin texto alternativo, con un texto alternativo vago como "imagen", o sin ancho y alto. Enumera los archivos pesados y los SVG (imágenes escritas como texto) con scripts (código que se ejecuta). Enumera los videos sin subtítulos o sin imagen de portada, y los videos que suenan solos. También enumera el material que ningún crédito cubre. Un crédito cuenta si viene de `assets/CREDITS.json`, de una página de créditos que nombra el archivo o su carpeta, o de una anotación REUSE (un estándar para declarar la licencia de cada archivo).

El router tiene cinco capacidades visuales:

| Capacidad | Proveedores |
| --- | --- |
| Diagramas | Mermaid CLI, Pele, D2, Graphviz, draw.io, Excalidraw, anatomy, Archify, SVG a mano |
| Imágenes nuevas | SVG a mano, gráficos con Matplotlib, imágenes fijas de Manim, Imagegen Skills, Perchance a mano |
| Imágenes existentes | la búsqueda de `media.py` |
| Adjuntar | `media.py`, sharp, Pillow |
| Clips cortos | HyperFrames, Manim, Motion Canvas, Remotion, OpenCut, explainroo en un proyecto que tenga uno |
| Videos narrados | explainroo, con una voz creada en esta máquina |
| Verificaciones de material | ffprobe, Tesseract, la auditoría de `media.py` |

Cada proveedor tiene una entrada en el radar (la lista de herramientas evaluadas) o una fuente. Los que no se han probado aquí están en `assess`.

La auditoría se ejecutó sobre los mismos tres repositorios. GCP_Data_Engineer_Fieldnotes tiene 36 archivos de imagen o video, todos acreditados en `docs/credits.md`, y nada que corregir. nexocert tiene dos imágenes en JSX (el formato de componentes) sin tamaño y ningún archivo de créditos. test_dk_data_analyst no tiene material. Una primera ejecución leyó como imagen un `<img>` que estaba dentro de un fragmento de código de un documento Markdown. También ignoró la página de créditos y sus menciones de carpetas. Los dos casos son pruebas ahora.

## Redacción y facilidad de uso

`scripts/text_check.py check` lee Markdown, HTML y la prosa que hay dentro de contenido JSON (un formato de datos en texto). Detecta el idioma y da una puntuación de legibilidad (lo fácil que es leerlo) con su nivel. En español usa Szigriszt-Pazos con la escala INFLESZ y en inglés usa Flesch. También informa las palabras por frase, las frases de más de 25 y de 40 palabras y los párrafos de más de 120 palabras. Señala los textos largos sin títulos, las siglas que no se desarrollan la primera vez que aparecen, los textos de enlace como "aquí" y la voz pasiva. Cada hallazgo nombra su fuente. `--audience expert` baja la puntuación mínima para el material escrito para especialistas.

El contador de sílabas sigue los diptongos y los hiatos del español. Cuenta bien "ayuda", "días", "una", "lee" y "elegida". Una herramienta basada en la división de palabras con guiones, como textstat 0.7.13 con pyphen, cuenta una sílaba de menos en cada una. La división con guiones nunca separa una sola letra.

Estas medidas son aproximaciones. `text_check.py protocol PAGE --task "..."` escribe una ficha de prueba de comprensión en `docs/evidence/comprehension/`. La ficha tiene una prueba de cinco segundos, la tarea y preguntas cuya respuesta está en la página. La hacen cinco lectores del público al que va dirigida. Después `text_check.py evidence` informa cada página como no ejecutada, con muy pocos lectores o probada. Da las tasas de tareas completadas y de respuestas correctas. Una página cuenta como probada solo tras cinco lectores. `skills/web-improve/references/writing-and-usability.md` tiene el método y las diez heurísticas (reglas generales de buen diseño) de Nielsen para quien revisa.

## Router

Tres recetas nuevas (combinaciones de capacidades para un tipo de trabajo) cubren este archivo. `learning-site` atiende un banco de preguntas o una petición sobre aprendizaje. `content-clarity` atiende una petición sobre el texto. `visual-asset` atiende un diagrama, una imagen o un clip. Seis más cubren las familias de la guía del dueño: `powershell-script`, `api-service`, `infra`, `hardware`, `mobile-app` y `ci-maintenance`. Las palabras de una petición añaden una capacidad a cualquier receta, como un diagrama o una verificación de velocidad para un cambio web. El catálogo tiene 36 capacidades y 121 proveedores.

La huella (el resumen de lo que contiene un proyecto) ahora ve bancos de preguntas, imágenes, videos, subtítulos y fuentes de diagramas. Ve las bibliotecas de video e imagen de un proyecto. Ve los tipos de proyecto de la guía, desde OpenAPI y Android hasta Godot, dbt, Kubernetes y Quarto. La decisión también dice qué instalar antes de las pruebas. Lo lee de los lockfiles (archivos que fijan las versiones instaladas) y de los archivos de requisitos.

### Pilotos con los comandos reales de verificación

| Repositorio | Comando que eligió el router | Resultado |
| --- | --- | --- |
| GCP_Data_Engineer_Fieldnotes | `npm test` (compilación y luego `node --test`) | 200 de 200 pruebas pasaron en 2.4 s |
| foco_local_desktop | `go test ./...` | pasó, y `go vet` para Windows pasó |
| extractor_exambase | `python -m unittest discover -s tests` | 97 de 98 sin el paso de instalación. Con los tres archivos de requisitos que el router ahora nombra, 110 de 110 |
| nexocert | `npm ci` y luego `npm test` | no se ejecutó: instalar los paquetes de un repositorio de terceros ejecuta sus scripts de instalación, y la sesión lo rechazó |

## Formato MCP de OpenCode

MCP es un protocolo que conecta un asistente de IA (inteligencia artificial) con herramientas externas. OpenCode 2 lee su formato propio `mcp.servers` y el formato de OpenCode 1, con los servidores directamente bajo `mcp` y con `enabled`. OpenCode 1 lee solo su propio formato, y la guía de migración de OpenCode dice que no se apunte OpenCode 1 a un archivo convertido al formato propio de la versión 2. Por eso `orchestrate.py mcp config NAME --client opencode` mantiene el formato que leen los dos, y `--opencode-format v2` muestra `mcp.servers` para una instalación que solo ejecuta OpenCode 2. Esto se comprobó en el código fuente de OpenCode del 2026-11-15 (`services/site/src/docs/content/mcp-servers.mdx` y `migrate-v1.mdx`).

## No hecho

- No hubo búsqueda de imágenes en vivo. `api.openverse.org` y `commons.wikimedia.org` estaban fuera de la red permitida en la sesión que escribió esto. Los nombres de los campos vienen de su código fuente. En Openverse es `api/api/serializers/media_serializers.py`, y en Commons la extensión CommonsMetadata. Las pruebas usan respuestas grabadas.
- No hubo prueba de comprensión con personas. El protocolo y el informe de evidencia están listos. Lectores del público tienen que hacerla.
- HyperFrames, D2, Remotion, Motion Canvas y las demás herramientas visuales nuevas están registradas con su licencia y su fuente verificadas, y no se han ejecutado aquí.
- El piloto de nexocert, rechazado como se dijo arriba.

## Verificaciones

```powershell
python -m unittest tests.test_learning_check tests.test_text_check tests.test_media tests.test_mcp_config
```

```powershell
python scripts\learning_check.py <folder of the question bank>
```

```powershell
python scripts\text_check.py check README.md docs
```

```powershell
python scripts\media.py audit .
```
