[Lee esta página en español](README.md)

# standards

A set of rules that keeps all my software projects organized the same way, and a program that checks they are followed.

![Three steps: the rules live in one place, the projects receive them and an automatic check warns when something does not comply.](docs/images/overview.en.svg)

## The idea in one minute

You have two projects of the same type and come back to them after a few months. In one, the tests that confirm the program works are in the folder `my_tests`. In the other they are in `to_check`. You lose time searching, and an artificial intelligence (AI) assistant can also save a file where it does not belong.

![Before, project A keeps its tests in the folder my_tests and project B in to_check. After, both keep them in tests.](docs/images/situation.en.svg)

With this repository, both projects have the same folders:

1. **📖 Rules.** You write once how a project is organized.
2. **📁 Projects.** A program creates the folders and leaves instructions for people and AI assistants.
3. **✅ Check.** If a change leaves a file out of place, the program warns.

## Words you will find

| Word | What it means |
| --- | --- |
| Repository | The folder of a project, with the history of all its changes. |
| GitHub | The website where repositories are stored and shared. |
| AI agent | An assistant that reads the project and proposes or makes changes. |
| Profile | The type of project. It decides which rules and folders it receives. |
| Pull request | A proposed change that is reviewed before it is accepted. |

## Choose the type of project

![Six profiles: web for sites, software for programs, data-ai for data, hardware for circuits, docs for theses and infra for servers.](docs/images/project-types.en.svg)

| Profile | What it is for |
| --- | --- |
| 🌐 `web` | Sites and apps that open in the browser. |
| 💻 `software` | Programs and libraries, which are pieces of code to reuse. |
| 📊 `data-ai` | Data analysis and models that learn from data. |
| 🔌 `hardware` | Electronics and physical parts. |
| 📄 `docs` | Documents, theses and research. |
| ☁️ `infra` | Servers and services described with code. |

## Quick start

![Python runs the program, Git keeps each change and GitHub shares and checks them.](docs/images/tools.en.svg)

The icons are the official ones of each tool ([origin and permissions](docs/018-image-style.md#official-icons)).

You need [Python](https://www.python.org/downloads/) 3.11 and [Git](https://git-scm.com/downloads). Type these lines in a terminal, the window where you give orders with text:

```bash
git clone https://github.com/SVN11X/standards
cd standards
pip install pyyaml
python scripts/standard.py init ../my-site --profile web --name my-site
python scripts/standard.py check ../my-site
```

The fourth line creates the project `my-site`. The last one checks it and ends with `0 errors, 7 warnings`, as in this terminal:

![A terminal runs the check of my-site and ends with 0 errors and 7 warnings.](docs/images/capture-check.en.svg)

`errors` are problems to fix. `warnings` are notices: here most of them point to the texts that only you can write, marked with `TODO(owner)`. The other two ask you to finish the setup.

## One step further: what happens inside

Each project keeps three files that connect it to the rules:

- `.standard.yml` says which profile it uses and which version of the rules it follows.
- `AGENTS.md` holds the instructions for AI agents. The program writes it.
- `.github/workflows/standard.yml` asks GitHub to run the check on every change.

![The rules become instructions, a person or an AI makes a change, and the check accepts it or sends it back to be fixed.](docs/images/check-flow.en.svg)

In words: the rules become instructions, someone makes a change, and the check decides whether it is ready or goes back to be fixed. This is how a change that passed its four checks looks on GitHub:

![A change proposal accepted on GitHub, with its four checks in green.](docs/images/capture-pull-request.en.svg)

## Go deeper

| If you want to | Read |
| --- | --- |
| Set it up with your AI tool | [SETUP.md](SETUP.md) |
| Understand the ideas behind the rules | [Philosophy](docs/000-philosophy.md) |
| See every command and organize an existing project | [Using the standard](docs/017-using-the-standard.md) |
| Know each part of the code | [How it works](docs/how-it-works.md) |
| Write a README like this one | [README guide](docs/016-readme.md) |

The numbered documents in [docs](docs/) are read in order, and each one builds on the ones before it.

Each folder has its own introduction: [agents](agents/README.en.md), [base](base/README.en.md), [hooks](hooks/README.en.md), [patterns](patterns/README.en.md), [profiles](profiles/README.en.md), [prompts](prompts/README.en.md), [radar](radar/README.en.md), [scripts](scripts/README.en.md), [settings](settings/README.en.md) and [skills](skills/README.en.md).

## Contributing

Open an [issue](https://github.com/SVN11X/standards/issues), a public notice, to report a problem or an idea. Before you propose a change, read [AGENTS.md](AGENTS.md).

## License

MIT: you can use, copy and change this project if you keep the notice in [LICENSE](LICENSE).
