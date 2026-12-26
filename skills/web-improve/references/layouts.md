# Named layouts

"Make it look nice" gives a model nothing to build, so it falls back to a centered hero and three equal cards. Name the layout of each section before writing CSS. The working CSS of all five is in `../gallery/layouts.html`, which opens straight from the file.

| Layout | Use it when | Do not use it when | On a phone | Phrase for a prompt |
|--------|-------------|--------------------|------------|---------------------|
| Bento grid | Several features of different weight support one product | Every item weighs the same, or the order matters | One column, the lead cell first | bento grid layout, rounded cards of different sizes |
| Split screen | One message and one image or form that prove each other | The text is long, or there are more than two ideas | Stacks, the text and its action first | split screen layout: image left, copy right |
| Masonry | Many images with different proportions, to browse | People compare items or follow an order | One or two columns | masonry grid, staggered columns like Pinterest |
| Full-bleed hero | A strong real photo says what the site is about | There is only a stock photo or a gradient, or the page is a tool | The same, with the crop checked at 360 px | full-bleed hero image with the headline on top |
| Asymmetric editorial | A story, a portfolio or a brand with its own typography | Dashboards, forms and reference pages | One column in reading order | asymmetric editorial layout, broken grid, magazine style |

## How to choose

1. Write the job of each section in one line: persuade, show, compare, browse, read or act.
2. Pick the layout whose "use it when" matches that job. When none does, a plain column, a table or a form is the right answer.
3. Give the page one leading layout and at most one more. A page with all five has no direction.
4. Write the choice in `DESIGN.md` under Examples, with the reason. A structural change still shows two versions with real content, and two versions means two different layouts, not two palettes.

## What breaks each one

- Bento grid: cells of the same size, or cells filled only to complete the rectangle. Remove the cell instead.
- Split screen: visual order that differs from the HTML order. Keyboard and screen reader users follow the HTML.
- Masonry: CSS columns read top to bottom, so item 2 sits under item 1. Give each image a width and height.
- Full-bleed hero: a headline without a scrim. Measure the contrast over the lightest part of the photo. Load the photo with `fetchpriority="high"`, since it is usually the Largest Contentful Paint (LCP) element.
- Asymmetric editorial: offsets chosen by eye. Every edge still falls on a column of the grid.

Source of the five names and the prompt phrases: a short video by capazeroo that the owner supplied on 2026-12-26. The limits and the CSS are ours. Grid reference: https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Grid_layout
