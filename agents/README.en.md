[Lee esta página en español](README.md)

# agents

Artificial intelligence (AI) helpers that each do one part of the work.

![A large task is split among several agents and each one returns a summary.](../docs/images/agents.en.svg)

## The idea in one minute

You ask Claude to fix a bug, review the web page and find where a function is used. If it does everything in the same conversation, that fills with detail and it is easier to lose the thread.

An agent is a helper that starts with a clean mind, receives a single part and returns a summary. The main conversation keeps only the plan.

## Who does what

| Agent | Model | What it does | Does it change files? |
| --- | --- | --- | --- |
| item-worker | Sonnet | Completes one part of the plan from start to finish | Yes |
| ci-fixer | Sonnet | Fixes a check that failed on a proposed change | Yes |
| repo-scout | Haiku | Answers one concrete question about the code | No |
| standard-runner | Haiku | Runs checks and tests that were already decided | No |
| delegate-runner | Haiku | Hands a simple part to a local or free model | No, the other model does |
| deep-reviewer | Opus | Reviews a change, a repository or a plan in depth | No |
| content-auditor | Sonnet | Reviews study questions, texts and images | No |
| web-tester | Sonnet | Tests a page at phone and computer size | No |
| desktop-tester | Sonnet | Tests the window of a desktop program | No |

The model is the size of the AI. Haiku is the lightest, Sonnet is in the middle and Opus is the most capable.

## How they are used

Claude Code, the program that runs these agents, picks one by its description. Each file of this folder defines one agent.

A new agent needs a function no other agent has and a reason. The selftest of the standard checks that its name, model and tools are valid.

## Go deeper

| If you want to | Read |
| --- | --- |
| See how the work is split | [Several agents](../docs/010-multiagent-autopilot.md) |

[Back to the start](../README.en.md)
