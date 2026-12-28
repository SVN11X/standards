[Lee esta página en español](README.md)

# profiles

The six types of project, with the folders and rules of each one.

![A web site receives src, assets, tests and scripts. A circuit receives electronics, firmware, mechanical and production. A thesis receives content, figures, bibliography and templates.](../docs/images/profiles.en.svg)

## The idea in one minute

A thesis needs a place for the bibliography. A circuit needs one for the plans that go to the factory. Giving them the same folders would leave some empty and others missing.

A profile is the type of project. When you choose it, the program creates the folders and rules that belong to it.

## Choose a profile

| Profile | What it is for |
| --- | --- |
| 🌐 `web` | Sites and apps of the browser |
| 💻 `software` | Programs and libraries |
| 📊 `data-ai` | Data analysis and models that learn from data |
| 🔌 `hardware` | Electronics and physical parts |
| 📄 `docs` | Documents, theses and research |
| ☁️ `infra` | Servers and services described with code |

## One step further: what is in `profile.yml`

Each profile is a folder with a `profile.yml` file. Its main parts are:

- `folders`: the folders, what goes in each one and what does not.
- `fixed`: the rules that always apply.
- `with_reason`: techniques allowed only with a reason written in `docs/decisions/`.
- `options`: the setup questions. Each answer can add rules, folders and files.
- `patterns`, `skills`, `license`, `gitignore`, `required_files` and `files`: the rest of what the project receives.

The program copies the rules into `AGENTS.md`. That is why each one takes one line and can be checked.

## Go deeper

| If you want to | Read |
| --- | --- |
| Read more about profiles | [Profiles](../docs/001-profiles.md) |

[Back to the start](../README.en.md)
