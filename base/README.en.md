[Lee esta página en español](README.md)

# base

What all projects share, whatever their type.

![The base folder keeps what is common, the program copies it and each new project starts with it.](../docs/images/base.en.svg)

## The idea in one minute

A web page and an electronic circuit are very different projects. Even so, both need a README, a license and the rule of never publishing passwords.

What repeats lives here once. When you create a project, the program copies it. What belongs to each type is in [profiles](../profiles/README.en.md).

## What is here

| Item | What it is for |
| --- | --- |
| `base.yml` | The version of the standard, the common rules and the limits of the check |
| `files/` | The files every new project receives |
| `optional/` | Files copied only if the type of project asks for them |
| `licenses/` | The license texts, taken from GitHub |
| `agents.md.tmpl` | The model of the instructions for AI |
| `part-agents.md.tmpl` | The same, for one part of a mixed project |

A file that ends in `.tmpl` is a template: it has gaps, such as `{{name}}`, that the program fills with the data of the project.

## Go deeper

| If you want to | Read |
| --- | --- |
| See the whole flow | [How it works](../docs/how-it-works.md) |

[Back to the start](../README.en.md)
