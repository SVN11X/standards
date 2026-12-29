[Read this page in English](016-readme.md)

# 016. El README

El README es la primera página que se lee de un proyecto. El 2026-12-28 el dueño decidió que cada repositorio tenga `README.md` en español y `README.en.md` con el mismo contenido en inglés. Los dos deben servir a quien no sabe nada del tema. El resto del repositorio se escribe en inglés.

En este repositorio, además, toda página que enlaza un README tiene su versión en español al lado, con un nombre que termina en `.es.md`. La inteligencia artificial (IA) lee la versión en inglés.

## Orden de la página

Cada sección pide un poco más que la anterior. Quien deja de leer en cualquier punto se lleva algo útil.

1. Un enlace al otro idioma, el nombre y una frase que diga qué hace el proyecto sin palabras técnicas.
2. Una imagen que muestre el resultado o la idea: una captura, una grabación corta, una ilustración o un diagrama.
3. La idea en un minuto: una situación real de alguien que usa el proyecto, su problema y qué cambia, en cuatro pasos como máximo.
4. Las palabras que va a encontrar, cada una explicada en una línea. No pongas las que la página no usa.
5. Inicio rápido: qué instalar primero, las órdenes para copiar y el resultado real que aparece cuando funciona ([Make a README](https://www.makeareadme.com/)).
6. Un paso más: las partes y cómo se conectan, con una imagen y una frase que diga lo mismo.
7. Para profundizar: enlaces a `docs/` con órdenes, opciones, carpetas y funcionamiento interno.
8. Cómo contribuir, y la licencia.

## Imágenes e iconos

- Muestra el producto real cuando haya algo que ver. Antes de publicar una captura, busca datos personales en ella.
- Nunca uses Mermaid, los diagramas escritos con texto, en un README. El dueño lo rechazó el 2026-12-28. Dibuja un SVG con iconos en `docs/images/`, con un archivo por idioma si lleva texto. Otros repositorios pueden mantener Mermaid en `docs/`. Este no lo usa.
- En este repositorio un programa dibuja las imágenes, y por eso todas comparten un estilo ([el estilo de las imágenes](018-image-style.es.md)).
- Muestra el cambio: antes y después, con lo importante resaltado.
- Escribe los nombres dentro de la imagen, junto a lo que nombran, y quita lo que no explica. Las dos cosas ayudaron a aprender en los experimentos que revisa Mayer ([principios de Mayer](https://www.unh.edu/teaching-learning-resource-hub/sites/default/files/media/2023-06/itow-research-based-principles-for-designing-multimedia-instruction-mayer.pdf)).
- Dibuja para un teléfono: un ancho de 840 y texto de 24 o más. Así se lee también a 330 px.
- Pon en cada imagen un texto alternativo que diga lo que muestra, y repite su mensaje en la página. Un diagrama necesita las dos cosas ([W3C, imágenes complejas](https://www.w3.org/WAI/tutorials/images/complex/)).
- Un icono va junto a la palabra, nunca en su lugar, y solo donde ayuda a distinguir elementos.
- Da a cada SVG su propio fondo, para que se lea en los temas claro y oscuro de GitHub.

## Longitud y palabras

- Busca una página que se lea en unos tres minutos. Es una meta de este estándar, no un límite medido.
- Lleva a `docs/` lo que solo necesitan algunos lectores, y enlázalo. Bastan dos niveles: los diseños con más de dos suelen ser difíciles de usar ([Nielsen Norman Group](https://www.nngroup.com/articles/progressive-disclosure/)).
- Explica con un ejemplo de la situación del lector, no con una comparación de otro tema. Cuanto más difícil es la idea, más ayuda un ejemplo ([Digital.gov](https://digital.gov/guides/plain-language/writing/style)).
- Explica cada palabra técnica donde aparece por primera vez. Pon una idea por frase.
- Usa enlaces relativos para los archivos del repositorio, como [recomienda GitHub](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes).
- Nunca inventes un resultado, un número o una captura para llenar una sección.

## La descripción en GitHub

El panel a la derecha del repositorio tiene una frase en español que dice qué hace el proyecto. Sale de `github.description` en `.standard.yml`, y `standard.py github . --apply` la publica.

## Qué comprueba el programa

`standard.py check` avisa en estos casos:

- Falta `README.en.md`. En la versión 2.0.0 será un error.
- Una página no enlaza la otra o no está en su idioma.
- Una página no tiene imagen o usa Mermaid.
- `github.description` está en inglés.

`python scripts/text_check.py check README.md README.en.md` mide si el texto es difícil de leer. Ningún programa sabe si una persona lo entendió. Pide a alguien ajeno al tema que te explique el proyecto con sus palabras.

## Evidencia y sus límites

- GitHub dice qué responde un README: qué hace el proyecto, por qué es útil, cómo empezar, dónde pedir ayuda y quién lo mantiene.
- Un estudio de 1950 README encontró que los de proyectos populares suelen organizarse con listas e imágenes ([Venigalla y Chimalakonda, 2022](https://arxiv.org/abs/2206.10772)). Es una correlación. No demuestra que las imágenes causen popularidad ni comprensión.
- El orden y la longitud de arriba son decisiones de este estándar basadas en esas fuentes. Todavía no se probaron con lectores.
