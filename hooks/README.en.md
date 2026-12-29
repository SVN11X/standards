[Lee esta página en español](README.md)

# hooks

Small programs that start by themselves while artificial intelligence (AI) works, to prevent serious mistakes.

![Three moments: before a risky command it asks, when a file is saved it looks for passwords, and when it needs you a sound plays.](../docs/images/hooks.en.svg)

## The idea in one minute

You ask the AI to tidy a project and it decides to delete many files. A written rule can be forgotten. A hook always runs: it stops the command and asks you.

A hook is a program that Claude Code runs at a fixed moment, for example before each command.

## What the main ones do

| Moment | File | What it does |
| --- | --- | --- |
| 🟢 At the start | `session_probe.py` | Says which AI models the computer has |
| 💬 On each request | `route_prompt.py` | Picks the tools that fit |
| ✋ Before a command | `guard.py` | Asks for permission to delete, publish or deploy |
| 📦 Before installing | `install_gate.py` | Stops third-party extensions nobody reviewed |
| 🔑 On saving a file | `secret_scan.py` | Stops the AI if it wrote a password |
| 🔔 When it needs you | `notify.py` | Plays a short sound |

The hooks come with the `standards` plugin of Claude Code. You do not turn them on one by one.

They have limits. For example, the install control reads commands, so it does not see what a program installs by itself.

## Go deeper

| If you want to | Read |
| --- | --- |
| See every hook, how to turn it off and its limits | [Hooks reference](../docs/reference/hooks.md) |
| Understand unattended work | [Autopilot and hooks](../docs/003-autopilot-and-hooks.md) |

[Back to the start](../README.en.md)
