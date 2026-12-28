[Read this page in English](SETUP.md)

# SETUP

La IA (inteligencia artificial) usa la versión en inglés. Esta es para que la lean las personas.

Instrucciones para cualquier agente de IA (un asistente que hace tareas) que configure SVN11X/standards en un repositorio junto con su dueño. Un repositorio es la carpeta del proyecto con su historial. Lee este archivo hasta el final antes de actuar.

1. Lee de `docs/000-philosophy.md` a `docs/004-radar.md` en este repositorio, en orden.
2. Averigua cuál es la situación: un repositorio nuevo, uno existente sin `.standard.yml` o uno que ya sigue el estándar.
3. Di con palabras sencillas para qué entendiste que sirve el repositorio y espera a que el dueño lo confirme.
4. Entrevista al dueño con una pregunta corta cada vez. Pregunta por el perfil (el tipo de proyecto) y sus partes, las opciones de ese perfil, el idioma del contenido para usuarios y las metas. Transcribe las respuestas. Nunca las inventes.
5. Muestra todo el plan una sola vez. Incluye los archivos que se crearán, los que se moverán y por qué. Incluye también lo que el dueño todavía debe escribir. Espera una sola aprobación.
6. Aplícalo con `python scripts/standard.py init` en un repositorio nuevo. En uno existente, usa `migrate` y después `init --existing`. Los archivos se mueven con `git mv`.
7. Ejecuta `python scripts/standard.py check <repository>` hasta que no tenga errores.
8. Ejecuta `python scripts/verify.py` del estándar sobre el repositorio (`--repo <path>`) y corrige cada FAIL y NOT_RUN.
9. Entrega en una rama (una línea de trabajo aparte) con Conventional Commits, un formato fijo para los mensajes de cambios. Abre un solo pull request (una propuesta de cambios para revisar) cuyo texto llene todas las secciones de la plantilla.

Nunca despliegues (publicar la aplicación para que se use), ni publiques secretos, ni reescribas el historial. Eso siempre espera al dueño. Haz merge (unir los cambios a la rama principal) solo cuando el dueño lo haya permitido con `python scripts/orchestrate.py consent --merge when-green`. En ese caso, hazlo solo con `python scripts/merge_when_green.py <PR>`, que comprueba que todas las verificaciones pasaron. Si no, el merge también espera al dueño.
