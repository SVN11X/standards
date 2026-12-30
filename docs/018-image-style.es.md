[Read this page in English](018-image-style.md)

# 018. El estilo de las imágenes

Todas las imágenes dibujadas para este repositorio parecen de la misma familia, sin importar quién las haga. Nadie elige un color o un tamaño a mano: un programa las dibuja todas con el mismo estilo.

![Los ocho colores con su significado y los veinte iconos con su nombre.](images/style.es.svg)

## Cómo funciona

| Archivo | Qué guarda |
| --- | --- |
| `docs/images/style.yml` | El estilo: colores, tamaños de texto, bordes e iconos |
| `docs/images/diagrams.yml` | El contenido: los textos de cada imagen en español y en inglés |
| `docs/images/brands.yml` | Los iconos oficiales de productos: de dónde vienen y para qué se permiten |
| `scripts/diagrams.py` | El programa que une todo y dibuja las imágenes |

Cambia un color en `style.yml`, vuelve a dibujar y todas las imágenes cambian a la vez.

## Las reglas

- **Un color tiene un solo significado.** El azul siempre es una regla y el verde siempre es algo correcto. El texto y el icono también lo dicen, porque hay personas que no distinguen los colores.
- **Una idea tiene un solo icono.** Si aparece una idea nueva, primero se añade su icono a `style.yml`, con su nombre en los dos idiomas.
- **Tres tamaños de texto.** 32 para el título, 28 para el nombre de una tarjeta y 24 para su detalle. La imagen mide 840 de ancho, así que se lee en un teléfono.
- **Un título que pregunta.** Dice qué responde la imagen.
- **Textos cortos.** Un detalle ocupa dos líneas como máximo. El programa se detiene si un texto no cabe.

## Qué icono usar

| Si la imagen habla de | Usa | Ejemplo |
| --- | --- | --- |
| Una tecnología o un lenguaje | Su icono oficial, con su nombre completo | Power BI, Python |
| Un tema o una situación | Un icono propio de `style.yml` | Una empresa, una base de datos |
| Una acción o un estado | Un icono propio de `style.yml` | Revisar, aprobar |

![Veinticuatro iconos propios con su nombre: sitio web, programa, datos, circuito, tesis, nube, base de datos, tabla, empresa, equipo, dinero, fecha, búsqueda, descarga, salud, comida, deporte, video, audio, presentación, robot, compra, red e imagen.](images/situations.es.svg)

## Iconos oficiales

![Diecinueve iconos oficiales con su nombre: cuatro de SAP, seis de Microsoft, tres de Google Cloud, Python, JavaScript, TypeScript, HTML5, Git y GitHub.](images/brands.es.svg)

Un icono oficial va en una tarjeta blanca, con sus colores y su forma originales. Así se ven dentro de una imagen los de SAP con los de Microsoft, y los de Google Cloud:

![SAP HANA Cloud guarda las ventas, Azure Data Factory las copia y Power BI las muestra en un informe.](images/sales-report.es.svg)

![Cloud Storage recibe los archivos, BigQuery los analiza y Looker los muestra en un informe.](images/files-report.es.svg)

| Iconos | Dueño y origen | Para qué se permite |
| --- | --- | --- |
| SAP HANA Cloud, SAP Datasphere, SAP Analytics Cloud, SAP Integration Suite | [SAP](https://github.com/SAP/btp-solution-diagrams) | Licencia abierta Apache 2.0 |
| Azure Data Factory, Azure SQL Database | [Microsoft](https://learn.microsoft.com/en-us/azure/architecture/icons/) | Diagramas, formación y documentación |
| Power Apps, Power Automate | [Microsoft](https://learn.microsoft.com/en-us/power-platform/guidance/icons) | Diagramas, formación y documentación |
| Microsoft Fabric, Power BI | [Microsoft](https://learn.microsoft.com/en-us/fabric/fundamentals/icons) | Diagramas, formación y documentación |
| BigQuery, Cloud Storage, Looker | [Google](https://cloud.google.com/icons) | Diagramas y documentación técnica |
| Python | [Python Software Foundation](https://www.python.org/community/logos/) | Hablar del lenguaje, sin cambiar el logo |
| JavaScript | [Christopher Williams](https://github.com/voodootikigod/logo.js) | Licencia abierta MIT. Es el logo de la comunidad, el lenguaje no tiene uno oficial |
| TypeScript | [Microsoft](https://www.typescriptlang.org/branding/) | Hablar del lenguaje, sin cambiar el logo |
| HTML5 | [W3C](https://www.w3.org/html/logo/) | Licencia abierta [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| Git | [Jason Long](https://git-scm.com/community/logos) | Licencia abierta [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| GitHub | [GitHub](https://brand.github.com/foundations/logo) | Mostrar que un proyecto usa GitHub, sin cambiar el logo |

Cada marca pertenece a su dueño. Que su icono aparezca aquí no significa que apoye este proyecto. Los logotipos de las empresas SAP y Microsoft necesitan un permiso aparte ([SAP](https://www.sap.com/about/legal/trademark.html), [Microsoft](https://www.microsoft.com/en-us/legal/intellectualproperty/trademarks)), así que la empresa se nombra solo con texto.

### Dónde buscar un icono

Primero se busca en los repositorios de iconos que ya existen:

| Repositorio | Qué tiene | Para qué se usa |
| --- | --- | --- |
| [sap-pptx-template](https://github.com/SVN11X/sap-pptx-template) | 128 iconos oficiales de SAP | Copiar el icono |
| [gcp-pptx-template](https://github.com/SVN11X/gcp-pptx-template) | 45 iconos oficiales de Google Cloud | Copiar el icono |
| [iconatlas](https://github.com/SVN11X/iconatlas) | Un catálogo de más de 50 000 iconos de muchas bibliotecas | Encontrar cualquier otro |

Con esos repositorios descargados junto a este, dos órdenes buscan y copian:

```bash
python scripts/icons.py find "cloud storage"
python scripts/icons.py add cloud-storage
```

La segunda copia el archivo sin cambios y anota su origen en `docs/images/brands.yml`. Después añádelo a la tabla de esta página, en los dos idiomas.

Las marcas que muestra iconatlas suelen venir de bibliotecas hechas por otras personas. Sirven para reconocer el icono, no como original. En ese caso:

1. Descárgalo de la página de su dueño y lee para qué lo permite. Si no lo permite, escribe solo el nombre.
2. Guárdalo sin cambios en `docs/images/brands/`.
3. Anota en `docs/images/brands.yml` su origen, sus condiciones, la fecha y su huella `sha256`, un código que cambia si el archivo cambia.

El programa se detiene si falta el origen, si el archivo no es el original o si la tarjeta no muestra el nombre completo.

## Los seis formatos

| Formato | Cuándo usarlo | Ejemplo |
| --- | --- | --- |
| `steps` (pasos) | Una cosa ocurre después de otra | [Cómo se mantiene el orden](images/overview.es.svg) |
| `compare` (comparación) | Varias cosas sin orden | [Cuándo actúan los hooks](images/hooks.es.svg) |
| `folders` (carpetas) | Qué carpetas tiene cada lugar | [Qué recibe cada perfil](images/profiles.es.svg) |
| `before-after` (antes y después) | Un problema y cómo termina | [Dónde están las pruebas](images/situation.es.svg) |
| `cycle` (ciclo) | Algo que puede volver atrás para corregirse | [Cómo se revisa un cambio](images/check-flow.es.svg) |
| `capture` (captura) | Lo que una persona verá en su pantalla | [Qué aparece al revisar](images/capture-check.es.svg) |

`palette` y `catalog` dibujan solo las listas de colores e iconos de esta página.

## Capturas de pantalla

Una captura muestra algo real, así que nunca se dibuja ni se retoca. Solo se recorta.

1. Hazla sin sesión iniciada cuando la página es pública. Mira que no aparezcan correos, rutas de tu equipo, contraseñas ni mensajes.
2. Guárdala como PNG en `docs/images/captures/`.
3. En `diagrams.yml` usa el formato `capture`, con el nombre del archivo en `file` y el día en `date`.
4. Escribe también en la página lo que muestra. Quien no la vea debe entender lo mismo.

El programa le pone el marco y la fecha. Cuando la pantalla real cambie, repite la captura.

## Crear o cambiar una imagen

1. Escribe sus textos en `diagrams.yml`, con un formato, un título y un texto `alt` que diga lo que muestra. Ese texto lo leen en voz alta los programas para personas ciegas.
2. Ejecuta `python scripts/diagrams.py build`. Dibuja `NAME.es.svg` y `NAME.en.svg`.
3. Mira las dos imágenes al tamaño de un teléfono.
4. Ejecuta `python scripts/diagrams.py check`.

## Imágenes de otro repositorio

Otro repositorio guarda solo `docs/images/diagrams.yml`, sus capturas y las imágenes. Los colores, los iconos y los iconos oficiales son los de esta página, así que todos los proyectos parecen de una misma familia. Desde esta carpeta:

```bash
python scripts/diagrams.py build --folder ../another-repository/docs/images
```

Una idea que no tiene icono se añade primero aquí, nunca en el otro repositorio.

Nunca edites un SVG, el archivo de la imagen, a mano. La revisión compara cada uno con lo que dibuja el programa, y se ejecuta con las pruebas en cada cambio.

Las páginas de `docs/` tampoco usan Mermaid, los diagramas escritos con texto. Así ningún diagrama se ve distinto del resto.
