[Read this page in English](AGENTS.md)

# AGENTS.md

La IA (inteligencia artificial) usa la versión en inglés. Esta es para que la lean las personas.

Reglas para cualquier agente de IA (un asistente que hace tareas) que edite este repositorio de estándares. Un repositorio es la carpeta del proyecto con su historial.

- Escribe todo en inglés, salvo `README.md`, que está en español y tiene su versión en inglés en `README.en.md`. Cambia los dos a la vez. Una página que tiene al lado una versión `.es.md`, la que leen las personas, cambia junto con esa versión. Responde al dueño en el idioma en el que escribe.
- Los perfiles (las reglas de cada tipo de proyecto) están en `profiles/<name>/profile.yml`. Las reglas compartidas están en `base/base.yml`. Cada regla ocupa una línea concreta que se pueda comprobar.
- Una regla nueva necesita un motivo: un error repetido, una fuente en `references.md` o una decisión del dueño. No añadas reglas solo por completar.
- Nunca dibujes ni edites a mano un SVG (una imagen) de `docs/images/`. Cambia allí `diagrams.yml` o `style.yml` y ejecuta `python scripts/diagrams.py build` (`docs/018-image-style.md`). Un producto o lenguaje muestra su icono oficial, sin cambios y con su origen en `brands.yml`. Si no hay permiso para usarlo, escribe solo el nombre.
- El programa `scripts/standard.py` genera archivos a partir de los que terminan en `.tmpl` (plantillas). Los huecos que se rellenan se ven como `{{name}}`. Las expresiones de GitHub mantienen su propia forma `${{ ... }}`.
- `preferences.md` lo escribe el dueño. Puedes darle formato. Nunca añadas entradas que el dueño no haya dicho.
- Los archivos `AGENTS.md` generados deben tener menos de 150 líneas. Ejecuta `python scripts/standard.py selftest` después de cada cambio.
- Termina una ejecución larga con el informe del paso 7 de "How to work" (cómo trabajar) en `base/agents.md.tmpl`. El dueño lo pidió en la prueba de aceptación del 2026-11-18.
- Las fichas de patrones (soluciones conocidas a problemas comunes de diseño) siguen `patterns/_template.md`. Cada ficha cita una fuente original y una fuente gratuita.
- Evita el texto de relleno típico de la IA: nada de relleno ni palabras de publicidad. No uses rayas largas ni puntos y comas como separadores. No escribas comentarios que repitan el código.
