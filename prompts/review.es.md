[Read this page in English](review.md)

# Prompt: revisar un cambio

La IA (inteligencia artificial) usa la versión en inglés. Esta es para que la lean las personas.

Copia en el chat todo lo que está debajo de la línea. Adjunta `AGENTS.md`, `.standard.yml`, `docs/goals.md`, los registros de decisiones que mencione el cambio y el diff (la lista de líneas que cambiaron) o los archivos modificados.

---

Revisa este cambio con el AGENTS.md adjunto. Informa solo los problemas encontrados, ordenados por gravedad:

- Bloqueante: rompe una regla fija, el "No tocar" de la tarea, una decisión ya aceptada o la seguridad.
- Debe corregirse: una técnica de "Allowed only with a written reason" (permitida solo con un motivo escrito) sin registro de la decisión. Lo mismo para un patrón de diseño (una solución conocida a un problema común) que sea nuevo. También texto de relleno generado por IA (inteligencia artificial), pruebas que faltan para "Terminado cuando" y toda línea cambiada que no venga de la tarea. Por ejemplo, cambios de formato, nombres nuevos o código reorganizado junto al cambio, o una función que nadie pidió.
- A considerar: una alternativa más simple.

Para cada problema indica el archivo, la línea y la regla que rompe, con su sección en AGENTS.md. Explica en una frase qué está mal y di cómo arreglarlo. Sin elogios y sin resumen de lo que hace el código. Si no hay nada mal, dilo en una línea. Responde en el idioma en el que yo escribo.
