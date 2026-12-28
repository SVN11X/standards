[Lee esta página en español](README.md)

# prompts

Texts ready to copy and paste into any artificial intelligence (AI) chat.

![You copy a text from this folder, paste it into your AI chat, and the AI works following these rules.](../docs/images/prompts.en.svg)

## The idea in one minute

You use an AI chat that does not know this repository. You ask it to review your code and it answers with general advice.

If you first paste the text of [review.md](review.md), it knows what to look at and how to give you the result. A text like this is called a prompt: the instruction you give to an AI.

## Which text to use

| If you want to | Copy |
| --- | --- |
| 🏗️ Prepare a new project or organize an existing one | [intake.md](intake.md) |
| 📝 Ask for a task with all the data it needs | [task.md](task.md) |
| 🔍 Review a change | [review.md](review.md) |
| ⚙️ Keep the instructions saved in your tool | [global-instructions.md](global-instructions.md) |

The texts are in English, but they ask the AI to answer in your language. If you use Claude with the `standards` plugin you do not need them: the [skills](../skills/README.en.md) do that work.

## One step further: paste them with one key

Promptline is a Windows program that stores texts and pastes them with one key. This command, typed in the main folder of the repository, creates a pack with the requests the standard understands:

```bash
python scripts/promptline_pack.py --out standards-pack.json
```

Then import it in Promptline, in Settings, Backup and import.

## Go deeper

| If you want to | Read |
| --- | --- |
| Set up your tool step by step | [SETUP.md](../SETUP.md) |

[Back to the start](../README.en.md)
