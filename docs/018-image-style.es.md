[Read this page in English](018-image-style.md)

# 018. El estilo de las imágenes

Todas las imágenes dibujadas para este repositorio parecen de la misma familia, sin importar quién las haga. Nadie elige un color o un tamaño a mano: un programa las dibuja todas con el mismo estilo.

![Los ocho colores con su significado y los veinte iconos con su nombre.](images/style.es.svg)

## Cómo funciona

| Archivo | Qué guarda |
| --- | --- |
| `docs/images/style.yml` | El estilo: colores, tamaños de texto, bordes e iconos |
| `docs/images/diagrams.yml` | El contenido: los textos de cada imagen en español y en inglés |
| `scripts/diagrams.py` | El programa que une los dos y dibuja las imágenes |

Cambia un color en `style.yml`, vuelve a dibujar y todas las imágenes cambian a la vez.

## Las reglas

- **Un color tiene un solo significado.** El azul siempre es una regla y el verde siempre es algo correcto. El texto y el icono también lo dicen, porque hay personas que no distinguen los colores.
- **Una idea tiene un solo icono.** Si aparece una idea nueva, primero se añade su icono a `style.yml`, con su nombre en los dos idiomas.
- **Tres tamaños de texto.** 32 para el título, 28 para el nombre de una tarjeta y 24 para su detalle. La imagen mide 840 de ancho, así que se lee en un teléfono.
- **Un título que pregunta.** Dice qué responde la imagen.
- **Textos cortos.** Un detalle ocupa dos líneas como máximo. El programa se detiene si un texto no cabe.

## Los cinco formatos

| Formato | Cuándo usarlo | Ejemplo |
| --- | --- | --- |
| `steps` (pasos) | Una cosa ocurre después de otra | [Cómo se mantiene el orden](images/overview.es.svg) |
| `compare` (comparación) | Varias cosas sin orden | [Cuándo actúan los hooks](images/hooks.es.svg) |
| `folders` (carpetas) | Qué carpetas tiene cada lugar | [Qué recibe cada perfil](images/profiles.es.svg) |
| `before-after` (antes y después) | Un problema y cómo termina | [Dónde están las pruebas](images/situation.es.svg) |
| `cycle` (ciclo) | Algo que puede volver atrás para corregirse | [Cómo se revisa un cambio](images/check-flow.es.svg) |

`palette` dibuja solo la imagen del principio de esta página.

## Crear o cambiar una imagen

1. Escribe sus textos en `diagrams.yml`, con un formato, un título y un texto `alt` que diga lo que muestra. Ese texto lo leen en voz alta los programas para personas ciegas.
2. Ejecuta `python scripts/diagrams.py build`. Dibuja `NAME.es.svg` y `NAME.en.svg`.
3. Mira las dos imágenes al tamaño de un teléfono.
4. Ejecuta `python scripts/diagrams.py check`.

Nunca edites un SVG, el archivo de la imagen, a mano. La revisión compara cada uno con lo que dibuja el programa, y se ejecuta con las pruebas en cada cambio.

Las páginas de `docs/` tampoco usan Mermaid, los diagramas escritos con texto. Así ningún diagrama se ve distinto del resto.
