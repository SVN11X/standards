[Lee esta página en español](README.md)

# scripts

The programs that do the work of the standard: create, check, share out and publish.

![Four groups of programs: create a project, check that it complies, share tasks among AI models and publish a version.](../docs/images/scripts.en.svg)

## The idea in one minute

You have just changed several files and want to know if everything is still in order. Looking at them one by one takes time and something slips through.

A script is a short program that does that work with a single command. The main one is `standard.py`.

## The most used ones

| If you want to | Program |
| --- | --- |
| 🏗️ Create or check a project | `standard.py` |
| 🔬 Check this whole repository | `verify.py` |
| 🔀 Know which AI model fits a task | `orchestrate.py` |
| 📖 Measure if a text is easy to read | `text_check.py` |
| 🖼️ Find images with an open license | `media.py` |
| 💾 Protect data before a change | `preserve.py` |
| 🚀 Publish a version of the standard | `release.ps1` or `release.sh` |

## Try it

You need Python 3.11. Type these lines in a terminal, in the main folder of the repository:

```bash
pip install pyyaml
python scripts/standard.py --help
python scripts/text_check.py check README.en.md
```

The second one shows everything `standard.py` can do. The third one says how easy the README is to read.

The `.ps1` files are for Windows PowerShell and the `.sh` files for bash, the usual terminal of Linux and macOS.

## Go deeper

| If you want to | Read |
| --- | --- |
| See every program | [Scripts reference](../docs/reference/scripts.md) |
| See the commands in context | [Using the standard](../docs/017-using-the-standard.md) |

[Back to the start](../README.en.md)
