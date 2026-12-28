# Audit dimensions

Check the dimensions that apply to the repository's profile. Record evidence for every finding.

## 1. Structure

- Errors from the standard check: loose files at the root, undeclared folders, undeclared hidden folders.
- Names that are not in English, for files and folders. Translate them through the move plan.
- Generated output committed to git, such as build folders (`dist`, `_astro`, `_site`), exported HTML next to its source, or copies of data that a script produces.
- Executables committed to git. Replace them with a setup script that downloads them.

## 2. Documentation

- `README.md` says what the project is, for whom, how to use it, its layout and its license, with no leftover `TODO(owner)` markers.
- `docs/goals.md`, `docs/glossary.md` and the decision records exist and are filled (skip for `lab` tier).
- `docs/how-it-works.md` exists, is confirmed by the owner, matches the code and names only paths that exist.
- `README.md` is in Spanish and `README.en.md` says the same in English. Judge and rewrite them with `docs/016-readme.md` of the standard.
- The rest of the repository documentation is in English. Content for end users stays in their language.

## 3. Build and reproducibility

- One documented command builds or runs the project from a clean clone. Try it when you can.
- A lockfile is committed and versions are pinned.
- Setup steps that only work on the owner's machine are written down or scripted.

## 4. Tests and CI

- Tests cover the core behavior, and CI runs them together with the standard check.
- Workflows use the minimum permissions they need.

## 5. Security and privacy

- No secrets in files or history. Gitleaks runs in the standard check.
- No personal data in the repository. Data about people that is published needs a written decision on its legal basis, retention and pseudonymization.
- Dependencies without known vulnerabilities, for example with `npm audit` or `pip-audit`.
- Third-party scripts in web pages are listed with a written reason.

## 6. Dependencies and size

- No unused or duplicated dependencies.
- No folders with thousands of data files or files over 5 MB in git. Large data goes to external storage, release assets or Git LFS.
- Vendored third-party code or assets keep their license, ideally under `LICENSES/` (REUSE).

## 7. Licensing

- A `LICENSE` in every public repository. Data, content and hardware carry their own licenses where they differ from the code.
- Third-party licenses kept next to what they cover.

## 8. Profile practices

- web: the fixed rules in `AGENTS.md`, deploy through GitHub Actions, the base path, no committed build output, `DESIGN.md` written. Hand UX work to web-improve.
- software: command line help and exit codes, logging, error handling, packaging, tests.
- data-ai: raw data never edited, layers (medallion or raw and processed), data outside git, schema checks, notebooks without outputs, personal data handled.
- hardware: design sources, bill of materials, revisions with tags, ERC and DRC, pin map and power budget.
- docs: one-command build, citations that resolve, figure sources, tags for submitted versions. Hand content review to docs-review.
- infra: remote state, no secrets, separate environments, plan before apply.

## 9. Maintainability

When the code is substantial, run the maintainability pass of code-review's deep mode.

## 10. Presentation and GitHub settings

What a visitor sees in the first 30 seconds: the About panel (description, website, at least 3 relevant topics), a README that opens with what the project solves, real output or screenshots, and a working quick start.

- Run `python <standard>/scripts/standard.py github .` to see the difference between the repository and the standard: About panel, discoverability, features, merge settings, security features and labels (`good first issue` and `help wanted` included).
- Sections with nothing in them are turned off: wiki and projects unless they are used, and Packages or Deployments on the home page unless the repository publishes them.
- Releases come from version tags, with notes taken from `CHANGELOG.md` by the release workflow.
- The owner applies the settings with `--apply`, because it needs their GitHub login.

## 11. Open-source readiness and catalog hygiene

Evaluate whether the repository deserves to be public and how easy it is for an outside developer to contribute.

- Tier fit: check `tier` in `.standard.yml` (`flagship`, `standard` or `lab`). If the repository is an experiment, coursework or unfinished prototype, recommend setting `tier: lab` and making it private or archived so it does not dilute the public profile.
- Contributor onboarding (required for `flagship`): `CONTRIBUTING.md`, bug report and feature request issue forms, and a pull request template that links back to an issue.
- Active entry points (recommended for `flagship`): keep 2 to 5 scoped, real issues open with the `good first issue` label and clear acceptance criteria.
- Release visibility: public projects with working functionality should have at least one tagged release and a non-empty `CHANGELOG.md`.
