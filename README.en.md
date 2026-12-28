[Lee esta página en español](README.md)

# standards

A set of rules that keeps all my software projects organized the same way, and a program that checks they are followed.

![Three steps: the rules live in one place, the projects receive them and an automatic check warns when something does not comply.](docs/images/overview.en.svg)

## The idea in one minute

Imagine a chain of kitchens. If each one keeps the knives in a different drawer, a newcomer loses time looking for them. If they all follow the same plan, anyone can cook from the first day.

Here the kitchens are projects, and the newcomers are people or artificial intelligence (AI) assistants. This repository is the plan.

1. **📖 Rules.** They are written once, here.
2. **📁 Projects.** Each one receives the folders and instructions it needs.
3. **✅ Check.** A program looks at every change and warns when something does not comply.

## Words you will find

| Word | What it means |
| --- | --- |
| Repository | The folder of a project, with the history of all its changes. |
| GitHub | The website where repositories are stored and shared. |
| AI agent | An assistant that reads the project and proposes or makes changes. |
| Profile | The type of project. It decides which rules and folders it receives. |
| Pull request | A proposed change that is reviewed before it is accepted. |

## Choose the type of project

| Profile | What it is for |
| --- | --- |
| 🌐 `web` | Sites and apps that open in the browser. |
| 💻 `software` | Programs and libraries, which are pieces of code to reuse. |
| 📊 `data-ai` | Data analysis and models that learn from data. |
| 🔌 `hardware` | Electronics and physical parts. |
| 📄 `docs` | Documents, theses and research. |
| ☁️ `infra` | Servers and services described with code. |

## Quick start

You need [Python](https://www.python.org/downloads/) 3.11 and [Git](https://git-scm.com/downloads). Type these lines in a terminal, the window where you give orders with text:

```bash
git clone https://github.com/SVN11X/standards
cd standards
pip install pyyaml
python scripts/standard.py init ../my-site --profile web --name my-site --interactive
python scripts/standard.py check ../my-site
```

The fourth line creates the project `my-site` and asks you some questions. The last one checks it and shows what is left to complete. A new project still has warnings, because some texts can only be written by you.

## One step further: what happens inside

Each project keeps three files that connect it to the rules:

- `.standard.yml` says which profile it uses and which version of the rules it follows.
- `AGENTS.md` holds the instructions for AI agents. The program writes it.
- `.github/workflows/standard.yml` asks GitHub to run the check on every change.

```mermaid
flowchart TD
  A[Rules of this repository] --> B[The program creates AGENTS.md]
  B --> C[A person or an agent changes something]
  C --> D{Does it pass the check?}
  D -->|Yes| E[The change can be accepted]
  D -->|No| C
```

In words: the rules become instructions, someone makes a change, and the check decides whether it is ready or goes back to be fixed.

## Go deeper

| If you want to | Read |
| --- | --- |
| Set it up with your AI tool | [SETUP.md](SETUP.md) |
| Understand the ideas behind the rules | [Philosophy](docs/000-philosophy.md) |
| See every command and organize an existing project | [Using the standard](docs/017-using-the-standard.md) |
| Know each part of the code | [How it works](docs/how-it-works.md) |
| Write a README like this one | [README guide](docs/016-readme.md) |

The numbered documents in [docs](docs/) are read in order, and each one builds on the ones before it.

## Contributing

Open an [issue](https://github.com/SVN11X/standards/issues), a public notice, to report a problem or an idea. Before you propose a change, read [AGENTS.md](AGENTS.md).

## License

MIT: you can use, copy and change this project if you keep the notice in [LICENSE](LICENSE).
