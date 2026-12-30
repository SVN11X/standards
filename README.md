[Read this page in English](README.en.md)

# standards

Un conjunto de reglas para que todos mis proyectos de software estén ordenados igual, y un programa que revisa que se cumplan.

![Tres pasos: las reglas viven en un solo lugar, los proyectos las reciben y una revisión automática avisa si algo no cumple.](docs/images/overview.es.svg)

## La idea en un minuto

Tienes dos proyectos del mismo tipo y vuelves a ellos después de unos meses. En uno, las pruebas que confirman que el programa funciona están en la carpeta `pruebas`. En el otro están en `revisar`. Pierdes tiempo buscando, y un asistente de inteligencia artificial (IA) también puede guardar un archivo donde no va.

![Antes, el proyecto A guarda las pruebas en la carpeta pruebas y el proyecto B en revisar. Después, los dos las guardan en tests.](docs/images/situation.es.svg)

Con este repositorio, los dos proyectos tienen las mismas carpetas:

1. **📖 Reglas.** Escribes una sola vez cómo se ordena un proyecto.
2. **📁 Proyectos.** Un programa crea las carpetas y deja las instrucciones para personas y asistentes de IA.
3. **✅ Revisión.** Si un cambio deja un archivo fuera de lugar, el programa avisa.

## Palabras que vas a encontrar

| Palabra | Qué significa |
| --- | --- |
| Repositorio | La carpeta de un proyecto, con la historia de todos sus cambios. |
| GitHub | El sitio web donde se guardan y comparten los repositorios. |
| Agente de IA | Un asistente que lee el proyecto y propone o hace cambios. |
| Perfil | El tipo de proyecto. Decide qué reglas y carpetas recibe. |
| Pull request | Una propuesta de cambio que se revisa antes de aceptarla. |

## Elige el tipo de proyecto

![Seis perfiles: web para sitios, software para programas, data-ai para datos, hardware para circuitos, docs para tesis e infra para servidores.](docs/images/project-types.es.svg)

| Perfil | Para qué sirve |
| --- | --- |
| 🌐 `web` | Sitios y aplicaciones que se abren en el navegador. |
| 💻 `software` | Programas y librerías, que son piezas de código para reutilizar. |
| 📊 `data-ai` | Análisis de datos y modelos que aprenden de ellos. |
| 🔌 `hardware` | Electrónica y piezas físicas. |
| 📄 `docs` | Documentos, tesis e investigación. |
| ☁️ `infra` | Servidores y servicios descritos con código. |

## Inicio rápido

![Python ejecuta el programa, Git guarda cada cambio y GitHub los comparte y los revisa.](docs/images/tools.es.svg)

Los iconos son los oficiales de cada herramienta ([origen y permisos](docs/018-image-style.es.md#iconos-oficiales)).

Necesitas [Python](https://www.python.org/downloads/) 3.11 y [Git](https://git-scm.com/downloads). Escribe estas líneas en una terminal, la ventana donde se dan órdenes con texto:

```bash
git clone https://github.com/SVN11X/standards
cd standards
pip install pyyaml
python scripts/standard.py init ../my-site --profile web --name my-site
python scripts/standard.py check ../my-site
```

La cuarta línea crea el proyecto `my-site`. La última lo revisa y termina con `0 errors, 7 warnings`, como en esta terminal:

![Una terminal ejecuta la revisión de my-site y termina con 0 errores y 7 avisos.](docs/images/capture-check.es.svg)

`errors` son problemas que hay que corregir. `warnings` son avisos: aquí casi todos señalan textos que solo tú puedes escribir, marcados con `TODO(owner)`. Los otros dos piden terminar la configuración.

## Un paso más: qué pasa por dentro

Cada proyecto guarda tres archivos que lo conectan con las reglas:

- `.standard.yml` dice qué perfil usa y qué versión de las reglas sigue.
- `AGENTS.md` contiene las instrucciones para los agentes de IA. Lo escribe el programa.
- `.github/workflows/standard.yml` pide a GitHub que haga la revisión en cada cambio.

![Las reglas se convierten en instrucciones, una persona o una IA hace un cambio y la revisión lo acepta o lo devuelve para corregirlo.](docs/images/check-flow.es.svg)

En palabras: las reglas se convierten en instrucciones, alguien hace un cambio y la revisión decide si está listo o si vuelve a corregirse. Así se ve en GitHub un cambio que pasó sus cuatro revisiones:

![Una propuesta de cambio aceptada en GitHub, con sus cuatro revisiones en verde.](docs/images/capture-pull-request.es.svg)

## Para profundizar

| Si quieres | Lee |
| --- | --- |
| Configurarlo con tu herramienta de IA | [Configuración](SETUP.es.md) |
| Entender las ideas detrás de las reglas | [Filosofía](docs/000-philosophy.es.md) |
| Ver todos los comandos y ordenar un proyecto que ya existe | [Uso del estándar](docs/017-using-the-standard.es.md) |
| Conocer cada parte del código | [Cómo funciona](docs/how-it-works.es.md) |
| Escribir un README como este | [Guía de README](docs/016-readme.es.md) |

Estas guías están en español. Los documentos numerados de [docs](docs/) se leen en orden y cada uno se apoya en los anteriores.

Cada carpeta tiene su propia introducción: [agents](agents/README.md), [base](base/README.md), [hooks](hooks/README.md), [patterns](patterns/README.md), [profiles](profiles/README.md), [prompts](prompts/README.md), [radar](radar/README.md), [scripts](scripts/README.md), [settings](settings/README.md) y [skills](skills/README.md).

## Contribuir

Abre un [issue](https://github.com/SVN11X/standards/issues), un aviso público, para contar un problema o una idea. Antes de proponer un cambio lee las [reglas para agentes](AGENTS.es.md).

## Licencia

MIT: puedes usar, copiar y cambiar este proyecto si conservas el aviso de [LICENSE](LICENSE).
