[Lee esta página en español](README.md)

# patterns

Cards with known solutions to problems that repeat when programming.

![First there is a concrete problem, then the card is read, and at the end the reason to use it is written down.](../docs/images/patterns.en.svg)

## The idea in one minute

Your program reads the temperature from two services. One gives it in Celsius and the other in Fahrenheit. If every part of the program converts it, the same mistake can appear in many places.

The [Adapter](adapter.md) card proposes converting the data once, on the way in. That is a design pattern: a solution with a name that other people already tried.

## What each card says

| Part | What it answers |
| --- | --- |
| ✅ When to use it | Which problem it solves |
| ⛔ When not to | Signs that you do not need it yet |
| 💡 Something simpler | What to try first |
| 🧩 Example | The shortest code that shows it |

## How they are used

1. Find the pattern in the [index](index.md).
2. Read when not to use it.
3. If you still need it, write the reason in `docs/decisions/` of your project.

To add a card, copy `_template.md`.

## Go deeper

| If you want to | Read |
| --- | --- |
| See every pattern and its status | [Index](index.md) |

[Back to the start](../README.en.md)
