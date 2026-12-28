[Read this page in English](README.en.md)

# skills

Guías que enseñan a la inteligencia artificial (IA) a hacer bien una tarea concreta.

![Pides algo con tus palabras, la IA lee la guía de esa tarea y sigue sus pasos.](../docs/images/skills.es.svg)

## La idea en un minuto

Escribes "mejora esta página web". Sin una guía, la IA puede cambiar los colores y dar el trabajo por terminado. Con la skill `web-improve`, primero mira la página, mide si se lee en un teléfono, corrige y vuelve a comprobar.

Una skill es una carpeta con instrucciones que la IA lee cuando la tarea lo pide.

## Qué puedes pedir

| Si quieres | Skill |
| --- | --- |
| 🏗️ Crear u ordenar un proyecto | `repo-setup` |
| ✨ Mejorar un proyecto completo | `repo-improve` |
| 🔍 Revisar un cambio en el código | `code-review` |
| 🌐 Mejorar una página web | `web-improve` |
| 🖥️ Mejorar una ventana de escritorio | `desktop-improve` |
| 🎬 Crear video, animación o 3D | `motion-create` |
| 📄 Revisar una tesis o un documento | `docs-review` |
| ☁️ Estudiar Google Cloud | `gcp-tutor` |
| 🧭 Evaluar una herramienta nueva | `tool-radar` |
| 📦 Revisar una extensión antes de instalarla | `audit-before-install` |
| 💥 Buscar fallos a propósito | `adversarial-testing` |
| 💾 Proteger datos durante un cambio | `data-preservation` |
| 📮 Entregar un cambio como un solo archivo | `safe-patch` |
| ⏱️ Comparar modelos de IA | `agent-benchmark` |

## Cómo se instalan

No copies estas carpetas a mano. La versión lista para usar está en [SVN11X/skills](https://github.com/SVN11X/skills). En Claude Code escribe:

```text
/plugin marketplace add SVN11X/skills
/plugin install standards@svn11x
```

Después pide lo que necesitas con tus palabras. No hace falta recordar el nombre de la skill.

## Para profundizar

| Si quieres | Lee |
| --- | --- |
| Saber cómo se prueban y se publican | [Referencia de skills](../docs/reference/skills.md) |

Las guías enlazadas están en inglés. [Volver al inicio](../README.md)
