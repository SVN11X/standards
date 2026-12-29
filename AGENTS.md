# AGENTS.md

Rules for any AI agent editing this standards repository.

- Write everything in English, except `README.md`, which is in Spanish with its English version in `README.en.md`. Change both together. A page with a `.es.md` version next to it, which people read, changes together with that version. Reply to the owner in the language they write in.
- Profiles live in `profiles/<name>/profile.yml`. Shared rules live in `base/base.yml`. Keep each rule to one concrete, checkable line.
- A new rule needs a reason: a repeated mistake, a source in `references.md`, or an owner decision. Do not add rules for completeness.
- Never draw or edit an SVG of `docs/images/` by hand. Change `diagrams.yml` or `style.yml` there and run `python scripts/diagrams.py build` (`docs/018-image-style.md`). A product or language shows its official icon, unchanged and with its origin in `brands.yml`. Without permission for it, write only the name.
- Files ending in `.tmpl` are rendered by `scripts/standard.py`. Placeholders look like `{{name}}`. GitHub expressions keep their own `${{ ... }}` form.
- `preferences.md` is written by the owner. You may format it. Never add entries the owner did not state.
- Generated `AGENTS.md` files must stay under 150 lines. Run `python scripts/standard.py selftest` after every change.
- End a long run with the report in step 7 of "How to work" in `base/agents.md.tmpl`. The owner asked for it in the acceptance test of 2026-11-18.
- Pattern cards follow `patterns/_template.md`. Every card cites one original source and one free source.
- Avoid AI slop: no filler, no marketing words, no em dashes or semicolons as separators, no comments that restate code.
