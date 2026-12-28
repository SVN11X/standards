[Read this page in English](README.en.md)

# standards

Un conjunto de reglas para que todos mis proyectos de software estén ordenados igual, y un programa que revisa que se cumplan.

![Tres pasos: las reglas viven en un solo lugar, los proyectos las reciben y una revisión automática avisa si algo no cumple.](docs/images/overview.es.svg)

## La idea en un minuto

Imagina una cadena de cocinas. Si cada una guarda los cuchillos en un cajón distinto, quien llega nuevo pierde tiempo buscando. Si todas siguen el mismo plano, cualquiera cocina desde el primer día.

Aquí las cocinas son proyectos y quienes llegan son personas o asistentes de inteligencia artificial (IA). Este repositorio es el plano.

1. **📖 Reglas.** Se escriben una sola vez, aquí.
2. **📁 Proyectos.** Cada uno recibe las carpetas y las instrucciones que le tocan.
3. **✅ Revisión.** Un programa mira cada cambio y avisa si algo no cumple.

## Palabras que vas a encontrar

| Palabra | Qué significa |
| --- | --- |
| Repositorio | La carpeta de un proyecto, con la historia de todos sus cambios. |
| GitHub | El sitio web donde se guardan y comparten los repositorios. |
| Agente de IA | Un asistente que lee el proyecto y propone o hace cambios. |
| Perfil | El tipo de proyecto. Decide qué reglas y carpetas recibe. |
| Pull request | Una propuesta de cambio que se revisa antes de aceptarla. |

## Elige el tipo de proyecto

| Perfil | Para qué sirve |
| --- | --- |
| 🌐 `web` | Sitios y aplicaciones que se abren en el navegador. |
| 💻 `software` | Programas y librerías, que son piezas de código para reutilizar. |
| 📊 `data-ai` | Análisis de datos y modelos que aprenden de ellos. |
| 🔌 `hardware` | Electrónica y piezas físicas. |
| 📄 `docs` | Documentos, tesis e investigación. |
| ☁️ `infra` | Servidores y servicios descritos con código. |

## Inicio rápido

Necesitas [Python](https://www.python.org/downloads/) 3.11 y [Git](https://git-scm.com/downloads). Escribe estas líneas en una terminal, la ventana donde se dan órdenes con texto:

```bash
git clone https://github.com/SVN11X/standards
cd standards
pip install pyyaml
python scripts/standard.py init ../my-site --profile web --name my-site --interactive
python scripts/standard.py check ../my-site
```

La cuarta línea crea el proyecto `my-site` y te hace algunas preguntas. La última lo revisa y muestra lo que falta completar. Un proyecto nuevo todavía tiene avisos, porque hay textos que solo tú puedes escribir.

## Un paso más: qué pasa por dentro

Cada proyecto guarda tres archivos que lo conectan con las reglas:

- `.standard.yml` dice qué perfil usa y qué versión de las reglas sigue.
- `AGENTS.md` contiene las instrucciones para los agentes de IA. Lo escribe el programa.
- `.github/workflows/standard.yml` pide a GitHub que haga la revisión en cada cambio.

```mermaid
flowchart TD
  A[Reglas de este repositorio] --> B[El programa crea AGENTS.md]
  B --> C[Una persona o un agente cambia algo]
  C --> D{¿Pasa la revisión?}
  D -->|Sí| E[El cambio se puede aceptar]
  D -->|No| C
```

En palabras: las reglas se convierten en instrucciones, alguien hace un cambio y la revisión decide si está listo o si vuelve a corregirse.

## Para profundizar

| Si quieres | Lee |
| --- | --- |
| Configurarlo con tu herramienta de IA | [SETUP.md](SETUP.md) |
| Entender las ideas detrás de las reglas | [Filosofía](docs/000-philosophy.md) |
| Ver todos los comandos y ordenar un proyecto que ya existe | [Uso del estándar](docs/017-using-the-standard.md) |
| Conocer cada parte del código | [Cómo funciona](docs/how-it-works.md) |
| Escribir un README como este | [Guía de README](docs/016-readme.md) |

Estas guías están en inglés. Los documentos numerados de [docs](docs/) se leen en orden y cada uno se apoya en los anteriores.

## Contribuir

Abre un [issue](https://github.com/SVN11X/standards/issues), un aviso público, para contar un problema o una idea. Antes de proponer un cambio lee [AGENTS.md](AGENTS.md).

## Licencia

MIT: puedes usar, copiar y cambiar este proyecto si conservas el aviso de [LICENSE](LICENSE).
