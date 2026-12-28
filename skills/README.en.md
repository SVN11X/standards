[Lee esta página en español](README.md)

# skills

Guides that teach artificial intelligence (AI) to do a specific task well.

![You ask for something in your words, the AI reads the guide for that task and follows its steps.](../docs/images/skills.en.svg)

## The idea in one minute

You write "improve this web page". Without a guide, the AI may change the colors and call it done. With the `web-improve` skill, it first looks at the page, measures if it reads well on a phone, fixes it and checks again.

A skill is a folder with instructions that the AI reads when the task needs them.

## What you can ask for

| If you want to | Skill |
| --- | --- |
| 🏗️ Create or organize a project | `repo-setup` |
| ✨ Improve a whole project | `repo-improve` |
| 🔍 Review a change in the code | `code-review` |
| 🌐 Improve a web page | `web-improve` |
| 🖥️ Improve a desktop window | `desktop-improve` |
| 🎬 Create video, animation or 3D | `motion-create` |
| 📄 Review a thesis or a document | `docs-review` |
| ☁️ Study Google Cloud | `gcp-tutor` |
| 🧭 Evaluate a new tool | `tool-radar` |
| 📦 Review an extension before installing it | `audit-before-install` |
| 💥 Look for failures on purpose | `adversarial-testing` |
| 💾 Protect data during a change | `data-preservation` |
| 📮 Deliver a change as a single file | `safe-patch` |
| ⏱️ Compare AI models | `agent-benchmark` |

## How to install them

Do not copy these folders by hand. The version ready to use is in [SVN11X/skills](https://github.com/SVN11X/skills). In Claude Code type:

```text
/plugin marketplace add SVN11X/skills
/plugin install standards@svn11x
```

Then ask for what you need in your own words. You do not have to remember the name of the skill.

## Go deeper

| If you want to | Read |
| --- | --- |
| Know how they are tested and published | [Skills reference](../docs/reference/skills.md) |

[Back to the start](../README.en.md)
