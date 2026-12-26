# Named effects and interface details

Ask for an effect by its name and its job, not for "more animation". All of these run together in `../gallery/effects.html`, a sample shop written from scratch with no library. `tests/web/effects.test.mjs` of the standard checks them. The rules at the top of `interaction-patterns.md` apply to every one.

## Six effects

They fit an `expressive` design, and the magnetic button and the preview also fit a `balanced` one. A `sober` site uses none. Pick the one or two that explain something on this page. A page with all six is a demo.

| Effect | Its job | What must hold | With reduced motion |
|--------|---------|----------------|---------------------|
| Scroll carousel | Explore a few items, forward and back | The page scrolls as usual, and a button reaches each item. At most five items | Normal height, the buttons change the item |
| Text letter by letter | Point at a short name that just changed | Letters are `aria-hidden` and a hidden copy holds the whole text. One line of a few words, never a paragraph | The text appears whole |
| Odometer | Show that a price or total changed | A hidden copy holds the final value. `tabular-nums` | The new value shows at once |
| Magnetic button | Draw the pointer to the main action | The inner face moves at most 10 px. The button that reacts stays in place. Mouse only | The face stays still |
| Preview that follows the pointer | See an item of a text list before opening it | The row also has a small picture, so touch and keyboard miss nothing | No preview |
| Fly to the bag | Link the action to where its result lives | The count and the message change at once. The flight only illustrates them, and its copy is removed | No flight, same message |

## Four details

These fit every expression level.

1. Loading shape instead of a spinner, when the shape of the result is known. It has the size of the real content, so nothing jumps, and the list has `aria-busy`. For a wait of unknown shape, say what is happening in text.
2. Confirm with details. "Operation successful" says nothing. Repeat what matters: the amount and the recipient, or the item and the new total, and offer the next step.
3. Separate the thousands with `Intl.NumberFormat` and the locale of the site. Never write the separators by hand: 1.250.000 in Colombia is 1,250,000 in the United States.
4. Show the active filters as chips above the results, next to the number of results. One press removes a chip, and the focus moves to the next one.

## Sources

- The six effects: a demo by capazeroo and its reconstruction by VKevinxz (MIT), https://github.com/VKevinxz/bruma-motion-lab. No code was copied.
- The four details: a post by munoz.graphic that the owner supplied on 2026-12-26.
- Number formats: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/NumberFormat
