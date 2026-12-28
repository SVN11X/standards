[Read this page in English](README.en.md)

# profiles

Los seis tipos de proyecto, con las carpetas y las reglas de cada uno.

![Un sitio web recibe src, assets, tests y scripts. Un circuito recibe electronics, firmware, mechanical y production. Una tesis recibe content, figures, bibliography y templates.](../docs/images/profiles.es.svg)

## La idea en un minuto

Una tesis necesita un lugar para la bibliografía. Un circuito necesita uno para los planos que van a fábrica. Darles las mismas carpetas dejaría unas vacías y otras faltando.

Un perfil es el tipo de proyecto. Al elegirlo, el programa crea las carpetas y las reglas que le corresponden.

## Elige un perfil

| Perfil | Para qué sirve |
| --- | --- |
| 🌐 `web` | Sitios y aplicaciones del navegador |
| 💻 `software` | Programas y librerías |
| 📊 `data-ai` | Análisis de datos y modelos que aprenden de ellos |
| 🔌 `hardware` | Electrónica y piezas físicas |
| 📄 `docs` | Documentos, tesis e investigación |
| ☁️ `infra` | Servidores y servicios descritos con código |

## Un paso más: qué hay en `profile.yml`

Cada perfil es una carpeta con un archivo `profile.yml`. Sus partes principales son:

- `folders`: las carpetas, qué va en cada una y qué no.
- `fixed`: las reglas que siempre se aplican.
- `with_reason`: técnicas permitidas solo con una razón escrita en `docs/decisions/`.
- `options`: las preguntas iniciales. Cada respuesta puede sumar reglas, carpetas y archivos.
- `patterns`, `skills`, `license`, `gitignore`, `required_files` y `files`: lo demás que recibe el proyecto.

El programa copia las reglas en `AGENTS.md`. Por eso cada una ocupa una línea y se puede comprobar.

## Para profundizar

| Si quieres | Lee |
| --- | --- |
| Leer más sobre los perfiles | [Perfiles](../docs/001-profiles.md) |

Las guías enlazadas están en inglés. [Volver al inicio](../README.md)
