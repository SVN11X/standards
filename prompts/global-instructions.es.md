[Read this page in English](global-instructions.md)

# Instrucciones globales

La IA (inteligencia artificial) usa la versión en inglés. Esta es para que la lean las personas.

Pega el texto que está debajo de la línea en las instrucciones globales de cada herramienta. Así cada agente (un asistente de IA que hace tareas) conoce el estándar, incluso fuera de un repositorio (la carpeta del proyecto con su historial):

- Claude Code: `~/.claude/CLAUDE.md`
- Codex: `~/.codex/AGENTS.md`
- Gemini CLI: `~/.gemini/GEMINI.md`
- OpenCode: ejecuta `scripts/setup-opencode.ps1` (o `.sh`). Escribe estas líneas en `~/.config/opencode/AGENTS.md`, con los límites para modelos pequeños que están en `settings/opencode/small-model-rules.md`.
- Aplicaciones de chat (claude.ai, ChatGPT, Gemini): las instrucciones personales o personalizadas en sus ajustes.

En Windows, `~` es tu carpeta de usuario, por ejemplo `C:\Users\<you>`.

---

Mis repositorios siguen SVN11X/standards: https://github.com/SVN11X/standards

- Dentro de un repositorio, sigue su AGENTS.md. Tiene prioridad sobre estas líneas.
- Para mejorar un repositorio completo, usa la skill (un paquete de instrucciones para una tarea) repo-improve. Para crear un repositorio o reorganizarlo, usa la skill repo-setup. Sin skills, pídeme que pegue prompts/intake.md del estándar.
- Para revisar código o un pull request (una propuesta de cambios que se revisa antes de unirla), usa la skill code-review. Sin skills, pídeme que pegue prompts/review.md.
- Para mejorar un sitio web o una página interactiva, usa la skill web-improve.
- Para revisar una tesis, un artículo, un informe o documentación, usa la skill docs-review.
- Para evaluar una herramienta, biblioteca o skill nueva, usa la skill tool-radar.
- Sin skills, lee SETUP.md en el estándar y síguelo.
- Respóndeme en el idioma en el que yo escribo. Escribe en inglés todo lo que se guarda en el repositorio. La excepción es el README.md de la raíz, que va en español y tiene su versión en inglés en README.en.md.
