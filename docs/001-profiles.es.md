[Read this page in English](001-profiles.md)

# 001. Perfiles

Un perfil describe qué produce un repositorio: `web`, `software`, `data-ai`, `hardware`, `docs` o `infra`. Cada perfil está en `profiles/<name>/profile.yml` y tiene tres clases de práctica:

- Reglas fijas, que se aplican siempre.
- Técnicas permitidas solo si escribes el motivo en `docs/decisions/`.
- Preguntas iniciales, que respondes una vez y se guardan en `.standard.yml`.

## Proyectos con varias partes

Un repositorio mixto elige un perfil principal y declara partes. Una parte es una subcarpeta que sigue otro perfil y tiene su propio `AGENTS.md`, las instrucciones para la IA.

Cuando un lenguaje o una herramienta obliga a ordenar las carpetas de cierta forma, gana la herramienta y el perfil se adapta.

## El tono de una web

El estándar no fija el tono. En los repositorios web, `DESIGN.md` guarda el público, la personalidad y el nivel de expresión: sobrio, equilibrado o expresivo. Las opciones iniciales guardan si hay movimiento y 3D.
