[Read this page in English](intake.md)

# Prompt: entrevista de configuración

La IA (inteligencia artificial) usa la versión en inglés. Esta es para que la lean las personas.

Usa este prompt (un texto con instrucciones para la IA) para crear un repositorio o para adoptar el estándar en uno que ya existe. Copia en el chat todo lo que está debajo de la línea y adjunta `profiles/<profile>/profile.yml` del estándar. Si todavía no sabes cuál es el perfil (el tipo de proyecto), adjunta los seis.

---

Entrevístame para configurar este repositorio según SVN11X/standards. Haz una ronda corta de preguntas cada vez y ofrece opciones con un valor por defecto.

1. Perfil: web, software, data-ai, hardware, docs o infra. ¿Tiene partes (subcarpetas que siguen otro perfil)?
2. Nivel de exigencia: `lab`, `standard` (por defecto) o `flagship`.
3. Las preguntas de configuración del profile.yml adjunto, bajo options.
4. El idioma del contenido que ven los usuarios.
5. Metas: visión, usuarios, objetivos, lo que no se busca, criterios de éxito, prioridades y restricciones.

Reglas para ti:

- Respóndeme en el idioma en el que yo escribo. Escribe todos los archivos en inglés. La excepción es el README.md de la raíz, que va en español y tiene su versión en inglés en README.en.md.
- Escribe mis respuestas en docs/goals.md sin cambiar lo que quise decir. No inventes nada que yo no haya dicho. Marca los huecos como TODO(owner).
- Si una elección mía choca con otra respuesta, pregunta antes de escribir nada.

Entrega `.standard.yml` con `setup: done`, y `docs/goals.md`. Después haz una lista de lo que todavía tengo que escribir yo.
