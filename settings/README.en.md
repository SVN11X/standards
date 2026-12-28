[Lee esta página en español](README.md)

# settings

The settings of GitHub and of the artificial intelligence (AI) tools, kept in files.

![A file keeps the settings, a command applies them and the projects end up configured the same way.](../docs/images/settings.en.svg)

## The idea in one minute

You want nobody to be able to delete the main version of your projects. In GitHub you turn that on with several clicks, and you would have to repeat them in each one.

Here that setting is written in a file. A command applies it, and if something changes, the history of the file shows it.

## What is set here

| File | What it decides |
| --- | --- |
| 🐙 `repository.yml` | Which features and labels each project has on GitHub |
| 🛡️ `ruleset-main.json` | That changes pass a check before they are accepted |
| 🔀 `orchestration.yml` | Which AI model does each task and which data it may receive |
| 🧠 `models.yml` and `providers.yml` | Data and limits of the models and their services |
| 🧾 `recipes.yml` | Which tools are used for each type of request |
| 🧩 `opencode/` and `mcp/` | Settings of other AI tools |

No password is stored here. When a service needs a key, the file only says the name of the variable that holds it on your computer.

## How the GitHub ones are applied

You need the [GitHub CLI](https://cli.github.com/) program with your session started. The first command only shows what would change. The second one applies it:

```bash
python scripts/standard.py github ../my-site
python scripts/standard.py github ../my-site --apply --protect
```

Some protections only work on public projects or with a paid plan.

## Go deeper

| If you want to | Read |
| --- | --- |
| See each file in detail | [Settings reference](../docs/reference/settings.md) |

[Back to the start](../README.en.md)
