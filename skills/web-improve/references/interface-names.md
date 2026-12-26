# Interface names

The owner describes a part in everyday words and does not need to know its name. Find the row, use the name with the owner once, next to their own words, and build it from the native element. When two rows fit, ask with one short example of each. Layouts are in `layouts.md` and expressive effects in `named-effects.md`.

## Page parts

| The owner says | Name | Use it for | Start from | What must hold |
|----------------|------|------------|------------|----------------|
| "La primera pantalla grande" | Hero | What the site offers and its one main action | `<header>` or the first `<section>` | The headline says the offer, not "Welcome" |
| "El botón principal" | CTA (call to action) | The one thing a visitor should do | `<a>` to go, `<button>` to act | One main action per view, a verb and its object |
| "La barra de arriba que se queda fija" | Sticky header | Long pages with several sections | `position: sticky` | Small on a phone, and `scroll-margin-top` keeps linked headings visible |
| "El menú grande con columnas" | Mega menu | More than about seven destinations in groups | `<nav>` with a disclosure `<button>` | Opens with a click and the keyboard, never only on hover |
| "Los botones de abajo en el celular" | Tab bar | Three to five main areas of an app | `<nav>` with links | An icon and a text each, `aria-current` on the active one |
| "La cinta de texto que se mueve sola" | Marquee | Logos or short quotes nobody needs to read in full | CSS animation, the copy with `aria-hidden` | A pause control, and still with reduced motion |
| "La ruta de dónde estoy" | Breadcrumb | Sites with three or more levels | `<nav aria-label="Breadcrumb">` with `<ol>` | The current page has `aria-current="page"` |

## Things that open, move or answer

| The owner says | Name | Use it for | Start from | What must hold |
|----------------|------|------------|------------|----------------|
| "Preguntas que se abren al tocar" | Accordion | Answers read one at a time | `<details>` and `<summary>` | Nothing needed to decide stays hidden |
| "Pestañas" | Tabs | Views of the same thing | The tabs pattern of the ARIA guide | Arrow keys move, and the address keeps the open tab |
| "La ventana que sale encima" | Modal | A decision that blocks the rest | `<dialog>` with `showModal()` | Escape closes it and the focus returns to its button |
| "El panel que sube desde abajo" | Bottom sheet | Options on a phone | `<dialog>` fixed to the lower edge | A visible close button, not only a swipe |
| "El panel que entra por el lado" | Drawer | Filters, a cart or a menu | `<dialog>` fixed to one side | The same as a modal |
| "El avisito que aparece y se va" | Toast | Confirming something already done | An element with `role="status"` | Never the only place of an error, and enough time to read it |
| "El textico al pasar por encima" | Tooltip | The name of an icon | A visible label first, then `popover` | Also with focus, and nothing essential inside |
| "Las fotos que se pasan" | Carousel | A few items of the same kind | A list with `scroll-snap-type` | Buttons, no autoplay, and part of the next item in view |
| "La forma gris mientras carga" | Skeleton | A list whose shape is known | Blocks with the size of the content | `aria-busy` on the list |
| "Cambia al pasar el mouse" | Hover state | Showing that something can be pressed | `:hover` with `:focus-visible` | Touch and keyboard miss nothing |
| "El fondo que se mueve más lento" | Parallax | Depth in one expressive scene | `animation-timeline: scroll()` | Off with reduced motion, and never behind text |

## From a vague request to a clear one

"Hazme una web para mi café" gives every model the same page. A request a model can build names four things: the job of the page, its real content, the part of each section, and what must stay true. For the same café: "Hero with a real photo of the place and the opening hours, sticky header with Menu and Location, bento grid with the six drinks that sell most, accordion for allergens. Main action: how to get there."

Names do not replace the content. A page with five named parts and invented reviews is still a bad page.

## Sources

- The idea of a dictionary of names: a video by capazero that the owner supplied on 2026-12-26. Its guide was not opened and no text was copied.
- Behavior of each part: ARIA Authoring Practices Guide, https://www.w3.org/WAI/ARIA/apg/patterns/
- Moving content needs a way to pause it: WCAG 2.2, success criterion 2.2.2, https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html
