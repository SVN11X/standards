[Read this page in English](017-using-the-standard.md)

# 017. Cómo usar el estándar

Las órdenes y el detalle que hay detrás del `README.md`: qué lleva un repositorio, cómo adoptar el estándar, cómo comprobarlo, cómo pasar trabajo a otros modelos y cómo publicar un cambio. Para configurarlo con cualquier herramienta de inteligencia artificial (IA) está `SETUP.md`, con [versión en español](../SETUP.es.md).

## Cómo lo usa un repositorio

Cada repositorio, la carpeta de un proyecto con su historia, lleva tres cosas:

- `.standard.yml` dice el perfil, las respuestas a las preguntas iniciales y la versión fijada de este estándar.
- `AGENTS.md` se genera con las reglas de aquí y con el `docs/goals.md` del repositorio. Las herramientas de IA lo leen al empezar cada sesión. Las personas también pueden leerlo.
- `.github/workflows/standard.yml` llama a la revisión compartida en cada envío y en cada pull request, una propuesta de cambio.

### Reglas que un agente podría olvidar

Escríbelas en `.standard.yml`, dentro de `guardrails`. La revisión las hace cumplir en cada envío y pull request.

- `forbidden` lista textos que no pueden aparecer en ciertos archivos, como `useEffect(` en componentes de React.
- `boundaries` lista módulos y qué puede importar cada uno dentro del repositorio. Se lee de las importaciones de Python, JavaScript y TypeScript.

Un cambio que rompe una de estas reglas es un error, y el `AGENTS.md` generado las muestra todas. Si guardas los archivos de una función en una sola carpeta, un límite puede nombrarla.

```yaml
guardrails:
  forbidden:
    - {id: no-use-effect, pattern: "\\buseEffect\\(", paths: ["src/*.tsx"], why: "Derive the state or use an event handler."}
  boundaries:
    - {module: src/features/signup, may_import: [src/shared], why: "A feature reaches another only through shared."}
  aliases: {"@/": "src/"}
```

Cada repositorio guarda además su intención en `docs/`: objetivos, glosario, supuestos, decisiones y especificaciones. El dueño escribe los objetivos. La IA puede preguntar, transcribir y dar formato, nunca inventar.

## Perfiles

Un perfil describe qué produce un repositorio.

- `web`: sitios y aplicaciones que se usan en un navegador.
- `software`: programas y librerías, piezas de código para reutilizar.
- `data-ai`: flujos de datos, análisis y aprendizaje automático.
- `hardware`: electrónica, firmware y piezas mecánicas. El firmware es el programa que vive dentro de un aparato.
- `docs`: documentos e investigación.
- `infra`: infraestructura definida como código.

Un repositorio mixto elige un perfil principal y declara partes. Una parte es una subcarpeta que sigue otro perfil y tiene su propio `AGENTS.md`.

Cada perfil tiene tres clases de práctica. Las reglas fijas se aplican siempre. Algunas técnicas se permiten solo con un motivo escrito en `docs/decisions/`. Lo demás es una pregunta inicial, que respondes una vez y queda en `.standard.yml`.

## Empezar un repositorio nuevo

**Desde una plantilla:** abre `template-<profile>` en GitHub y pulsa "Use this template". Después responde las preguntas iniciales. En Claude, con la skill `repo-setup`, una guía de trabajo para la IA. En otra IA, con `prompts/intake.md`.

**Desde la terminal**, la ventana donde se dan órdenes con texto:

```bash
pip install pyyaml
python scripts/standard.py init ../my-site --profile web --name my-site --interactive
```

## Skills

Las skills `repo-setup` y `code-review` se publican en [SVN11X/skills](https://github.com/SVN11X/skills), que también sirve como tienda de complementos. Instálalas una vez en claude.ai o en Claude Code y activa la sincronización automática.

Las skills leen las reglas de aquí en la versión que fija cada repositorio. Por eso casi todos los cambios les llegan sin volver a publicarlas. `prompts/global-instructions.md` tiene el texto que pide a cada herramienta que las use.

## Adoptar el estándar en un repositorio que ya existe

La revisión falla mientras haya archivos fuera de su sitio. Son errores los archivos sueltos en la raíz, las carpetas sin declarar y las carpetas ocultas sin declarar. Para ordenar un repositorio:

1. `python scripts/standard.py migrate <repo> --profile <profile>` escribe `docs/migration-plan.yml`. Contiene los movimientos propuestos, las decisiones del dueño y las líneas que mencionan cada archivo movido. Todavía no se mueve nada.
2. Revisa y edita el plan, por ejemplo para traducir nombres al inglés.
3. `python scripts/standard.py migrate <repo> --apply` mueve los archivos con `git mv` y añade los archivos del estándar que faltan.
4. Corrige las referencias listadas, resuelve las decisiones y ejecuta `agents` y `check`.

La skill `repo-setup` sigue los mismos pasos.

## Configuración de GitHub

Lo que GitHub muestra alrededor de los archivos también sigue el estándar. Cada repositorio guarda su panel About, con descripción, sitio web y temas, en `.standard.yml`, dentro de `github`. `settings/repository.yml` fija lo demás: funciones encendidas o apagadas, fusiones, seguridad y etiquetas.

```bash
python scripts/standard.py github ../my-site            # muestra lo que cambiaría
python scripts/standard.py github ../my-site --apply    # lo aplica con tu cuenta de GitHub
```

La revisión avisa cuando el panel About de GitHub no coincide con `.standard.yml`. Al enviar una etiqueta `v*` se crea una versión en GitHub con sus notas de `CHANGELOG.md`.

## Hacerlo obligatorio

`scripts/protect-repo.ps1 -Repo OWNER/REPO`, o `protect-repo.sh`, aplica `settings/ruleset-main.json`. Desde entonces, los cambios llegan a la rama principal solo por un pull request que aprobó la revisión.

## Revisar un repositorio en tu equipo

```bash
python scripts/standard.py check ../my-site
```

## Comprobar todo de una vez

```bash
python scripts/verify.py --level deep --live
```

- Ejecuta la prueba propia, las pruebas de los programas, los ataques de prueba y los revisores de código que encuentre.
- Con `--live` prueba también los ejecutores del equipo: Ollama, OpenCode con los modelos gratuitos que revisaste y los servidores MCP en prueba, que conectan la IA con otras herramientas. Sin `--live` no toca nada fuera del equipo.
- No instala nada.
- El veredicto y el informe en JSON y Markdown quedan dentro de la carpeta de git.
- En Windows, `scripts/verify-all.ps1` hace lo mismo.

El detalle está en `docs/005-verification-and-orchestration.md`, en inglés.

## Pasar trabajo a otros modelos

`scripts/orchestrate.py` decide quién hace una tarea y la ejecuta con sus propias comprobaciones. Puede ser un programa sin IA, Ollama, OpenCode con un modelo gratuito o Claude. Anota una vez qué carpetas pueden usar modelos remotos gratuitos y cuáles modelos revisaste:

```bash
python scripts/orchestrate.py consent --path C:/my_drive/Portafolio --class personal-public --free-model <id from opencode models>
python scripts/orchestrate.py doctor --full
python scripts/orchestrate.py route edit-small --repo ../my-site
python scripts/orchestrate.py route --all --repo ../my-site
```

La revisión de un modelo gratuito de OpenCode dura 30 días. Se renueva sola con la página oficial de modelos cuando esa página lo permite (`scripts/free_models.py`, detalle en inglés en `docs/006-model-analyzer.md`).

`route --all` muestra quién hace cada tipo de tarea en este equipo, con el modelo exacto y el motivo.

Tres modos de costo deciden qué se puede usar: `local-only` (solo local), `free-strict` (solo gratuito) y `existing-subscription` (la suscripción que ya tienes). En un modo gratuito, si ningún ejecutor permitido puede hacer la tarea, se bloquea y se dice el motivo. Nunca se usa algo de pago por su cuenta.

## Encontrar el mejor modelo para cada tarea

`scripts/analyze.py` encuentra los modelos instalados en el Ollama local y los que ofrecen los proveedores de `settings/providers.yml`. Prueba los permitidos con tareas inventadas que califica un programa y escribe un informe con un reparto propuesto. Nunca descarga un modelo ni usa un servicio de pago. `prepare` muestra cada modelo con su estado y el motivo.

```bash
python scripts/analyze.py prepare
python scripts/analyze.py plan
python scripts/analyze.py run
python scripts/analyze.py report
```

`docs/006-model-analyzer.md`, en inglés, explica los modos de costo, las clases de prueba y la guía nocturna.

## Cambiar el estándar

1. Edita aquí los archivos YAML, las plantillas o las skills.
2. Añade una entrada a `CHANGELOG.md` y sube `version` en `base/base.yml`.
3. Ejecuta `scripts/release.ps1` en Windows PowerShell o `scripts/release.sh` en bash.
4. La publicación termina con `python scripts/sync_repos.py run --merge`, que actualiza los demás repositorios.

**Qué hace el paso 3.** Ejecuta la prueba propia, guarda el cambio, etiqueta la versión, mueve la etiqueta mayor, envía todo y publica las skills y las plantillas. Después actualiza el complemento local en Claude Code y, si `agy` está instalado, en Antigravity. `release.ps1 -KeepMajor` deja quieta la etiqueta mayor y no necesita un envío forzado. Por eso puede ejecutarlo un agente autorizado por el dueño.

**Qué hace el paso 4.** Cada repositorio fija una versión exacta. Los que están atrasados reciben un pull request con la versión nueva y su `AGENTS.md` actualizado. `merge_when_green.py` lo fusiona si las pruebas aprueban y el dueño permitió fusionar. Si un repositorio no aprueba la revisión nueva, recibe un borrador. `sync_repos.py plan` lista los atrasados y no cambia nada.

La etiqueta `v1` no se mueve y ningún repositorio debe fijarla, porque moverla necesita un envío forzado. Un cambio incompatible recibe una versión mayor nueva. La sincronización deja fuera a un repositorio que va por delante.

## Carpetas

- `base/`: reglas y archivos que comparten todos los perfiles, y las plantillas de `AGENTS.md`.
- `profiles/`: una carpeta por perfil con `profile.yml` (carpetas, reglas fijas, motivos y preguntas iniciales) y sus archivos adicionales.
- `patterns/`: una ficha por patrón de diseño, una solución conocida a un problema de código.
- `prompts/`: textos para pegar en herramientas de IA que no tienen las skills.
- `skills/`: el original de las skills. Las copias publicadas están en SVN11X/skills.
- `agents/`: ayudantes de Claude Code que se publican con las skills, cada uno con un modelo fijo.
- `hooks/`: programas que Claude Code activa solo: permisos, búsqueda de secretos, ejecutores al empezar, reglas después de un resumen, avisos y autopiloto.
- `radar/`: herramientas evaluadas y su estado.
- `docs/`: el estándar explicado en orden de lectura.
- `scripts/`: los programas.
  - `standard.py` tiene las órdenes init, agents, check, migrate, subprofile, templates, package-skills, skills-repo, antigravity-plugin y selftest.
  - También están `verify.py`, `adversarial.py`, `orchestrate.py`, `analyze.py`, `providers.py`, `bench_tasks.py`, `preserve.py`, `safe_patch.py`, `memory.py` y `handoff.py`.
  - Con versión `.sh` y `.ps1`: `release`, `publish-templates`, `publish-skills`, `install-antigravity`, `agy-assigned`, `protect-repo`, `setup-opencode`, `verify-all` y `analyze-models`.
- `schemas/`: el esquema JSON del informe de comprobación.
- `tests/`: las pruebas.
  - Las de los programas usan ejecutores falsos y se inician con `python -m unittest discover -s tests`.
  - En un navegador, `tests/web/gallery.test.mjs` prueba la galería de patrones y `tests/web/effects.test.mjs` la página de efectos con nombre.
  - `tests/web/control.test.mjs` prueba igual la vista Autopilot de Standards AI Control, el panel local.
- `settings/`: configuración guardada como archivos: la protección de ramas, OpenCode, el reparto, la privacidad y el costo (`orchestration.yml`), los modelos (`models.yml`), los proveedores remotos (`providers.yml`) y el catálogo MCP.
- `preferences.md`: los gustos del dueño, con ejemplos buenos y malos.
- `references.md`: las fuentes de las reglas.
