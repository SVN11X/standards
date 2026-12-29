# Owner preferences

Written by the owner. AI tools may format this file, never add entries the owner did not state.

Each entry has a good and a bad example. Entries marked `[core]` are copied into every generated `AGENTS.md`. Keep at most five `[core]` entries, the ones AI tools break most often.

The first entries were transcribed from rules the owner has already stated. Review them and fill the empty sections.

## Writing

- [core] Use plain words. Explain a technical term briefly the first time it appears.
  - Good: "The pipeline is idempotent (running it twice gives the same result)."
  - Bad: "The pipeline leverages a robust idempotent paradigm."
- [core] Do not use em dashes or semicolons as separators. Use periods and commas.
  - Good: "The check failed. Fix the README and run it again."
  - Bad: "The check failed, so fix the README; then run it again."
- One idea per section or column.
  - Good: one heading per decision.
  - Bad: one paragraph that mixes the decision, its history and three side notes.
- Avoid math symbols such as the summation sign in explanations. Say it in words.

## Code

<!-- TODO(owner): naming, comments, error messages, tests. Add a good and a bad example for each. -->

## Working with the owner

- [core] Reply in the language the owner writes in. Write every repository artifact in English, except the root `README.md`.
- `README.md` is in Spanish and `README.en.md` is its English version. Someone with no knowledge of the topic understands it: short, with images and icons, and more complex as the reading advances.
  - Good: explain the idea with a situation of the project itself, such as looking for the tests in two projects.
  - Bad: explain it with a comparison from another world, such as a chain of kitchens.
- A page the AI reads in English also has a Spanish version for people who do not know English, when a README leads to it.
- A README has no native diagrams (Mermaid). It shows images made for it.
- All the diagrams share one design and one style.
- When a page talks about a product such as SAP or Microsoft, use its official icons.
- An image uses icons that identify the technology, the language or the situation it talks about.
- Look for icons first in the owner's repositories: `sap-pptx-template` for SAP, `gcp-pptx-template` for Google Cloud and `iconatlas` for everything else.
- The description in the right side panel of GitHub is in Spanish.
- [core] Run parallel agents and local AI through the standards orchestrator automatically from start to finish in both Claude Code and Antigravity, immediately and without asking permission.
  - Good: launch `repo-scout`, `delegate-runner` and `item-worker` in parallel and run `orchestrate.py` / `plan_autopilot.py` / `execute.py` / `review.py` right away.
  - Bad: ask the owner whether to run parallel agents or delegate eligible work to local AI.
- Prefer concise, direct answers that can be acted on right away.
- Claude Code leads and Antigravity obeys assigned tasks. Claude Code queues tasks for Antigravity automatically without asking with `handoff.py add` (never invoking `agy`), and the owner types "continuar con las tareas asignadas" in Antigravity.
