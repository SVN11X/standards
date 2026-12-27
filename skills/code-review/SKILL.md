---
name: code-review
description: Review code, a diff or a pull request against the SVN11X/standards rules of the repository's profile, including fixed rules, option rules, techniques that need a written reason, design pattern use, AI slop, tests and the pull request contract. Use this whenever the user asks to review, audit, check or critique code or a pull request in a repository that has a .standard.yml or a generated AGENTS.md, or asks whether a change follows the standard, even if they only say "review this" or "revisa esto".
---

# code-review

Review a change against the rules the repository already declares. The rules live in the repository, so read them first and do not apply generic taste on top.

## Read first

- `.standard.yml`, `AGENTS.md`, and the nested `AGENTS.md` of every folder the change touches.
- `docs/goals.md` and the decision records in `docs/decisions/` that the change mentions.
- `docs/how-it-works.md`. A change to the main flow that leaves it untouched is a finding.
- The task or the pull request description.
- For any pattern the change introduces, its card. Read the cards from the pinned standard: clone `https://github.com/SVN11X/standards` at the tag in `.standard.yml` into a temporary folder and open `patterns/`. Without network access, use the copies in `references/patterns/`.

## Check, in this order

1. Contract. Does the change serve the task's Why and stay inside Where and Do not touch? Does the pull request have every section filled?
2. Scope. Every changed line traces to the task. Reformatting, renames, refactors and style changes in code next to the change are findings, and so is dead code that existed before and was deleted without being asked. What the change itself left unused must go. A feature, option or error path nobody asked for is a finding too.
3. Fixed rules of the profile and the rules of the chosen options, as listed in `AGENTS.md`.
4. Techniques under "Allowed only with a written reason". Each one needs a decision record. A missing record is a finding. A new dependency that is not in the radar of the standard is also a finding: evaluate it with tool-radar.
5. Design patterns. Any new pattern, abstraction layer or indirection needs a named problem and a decision record. Flag over-engineering: one implementation behind an interface, a factory that builds one thing, layers that only pass calls through. Suggest the simpler alternative from the pattern card.
6. AI slop. Comments that restate the code or narrate steps, banners and emoji, dead code the change adds, unused dependencies, placeholder or fabricated data, marketing words, vague TODOs.
7. Tests. Is there a test or command for Done when? Do the tests check behavior rather than implementation details?
8. Specialized reviews. For interface work, defer to antislop-ui and antislop-human when they are available. For security-sensitive changes, recommend a dedicated security review. For a change made by another agent or model, or one that touches data, workflows or permissions, run adversarial-testing and cite its report as evidence.

## Deep review

When the owner asks for a deep, strict or "thermo" review, or before a release, run two separate passes over the whole change and its surrounding code, not only the diff:

1. Correctness and security. Look for bugs, behavior that breaks existing features, breaking changes to public interfaces or data formats, security problems (injection, missing authorization, exposed secrets, unsafe deserialization, path traversal, server-side request forgery), resource leaks, concurrency errors, swallowed errors, unfinished features exposed by mistake, and migrations that cannot be undone. Read the pull request discussion only after your own audit, so your view stays independent.
2. Maintainability. Look for a restructuring that makes the change smaller and more direct without changing behavior: layers that only pass calls through, duplicated branches, growing chains of conditions, files that keep growing, abstractions with a single implementation. Propose the concrete restructuring, not cosmetic renames.

Report each pass separately with the severity format below. Delegate this mode to the `deep-reviewer` subagent (mapped to the active provider's `deep-reasoning` role) when it is available. This mode is inspired by the thermo-nuclear reviews published in cursor/plugins under the MIT license.

## Check the review itself

A model tends to skip files in a large change and to cite the wrong line. For more than five files, or in a deep review, let a program settle both before you deliver:

1. `git diff --output=<scratch>/change.diff <base>...HEAD`
2. Write `<scratch>/report.json`: `{"reviewed": {"path": "what you checked in it"}, "findings": [{"file", "line_start", "severity": "high|medium|low", "message", "quote"}]}`. The quote is a piece of the cited line. Name every changed file, and for one you did not read say why.
3. `python <standard>/scripts/review.py <scratch>/change.diff --check <scratch>/report.json`. Read each missing file and correct or remove each dropped finding, then run it again.

It proves coverage and position, not that a finding is right. A finding about a deleted line or about code outside the diff goes in the answer without this check.

## Output

Findings only, ordered by severity:

- Blocker: breaks a fixed rule, the task's Do not touch, an accepted decision, or safety.
- Should fix: a missing decision record, slop, missing tests.
- Consider: a simpler alternative.

Each finding: file and line, the rule and where it comes from (the `AGENTS.md` section or the pattern card), what is wrong in one sentence, and the fix. Do not praise and do not summarize what the code does. If nothing is wrong, say so in one line. Reply in the owner's language and quote rule text in English.
