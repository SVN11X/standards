[Lee esta página en español](scripts.es.md)

# Scripts reference

The full detail of the `scripts/` folder. For an introduction, read [scripts/README.en.md](../../scripts/README.en.md).

- `release.ps1` and `release.sh`: release the standard in one step (selftest, commit, tags, push, publish skills and templates).
- `verify.py`: the independent verifier. `python scripts/verify.py --level deep --live` checks everything in one run and writes a JSON and Markdown report. `verify-all.ps1` and `verify-all.sh` run it from Windows PowerShell or bash.
- `adversarial.py`: tries to break the standard's controls with fake executors and synthetic data, in quick, standard and deep levels.
- `orchestrate.py`: finds the executors of the machine, chooses one per task under the cost and privacy rules, delegates to OpenCode or Ollama and verifies the result, runs benchmarks, records consent and the cost mode, merges the OpenCode config and prints MCP configs.
- `colibri.py` and `ecosystem.py`: manage the local Colibri server and install, diagnose, repair, update and verify the whole local AI setup. Run them through `standards.ps1`. A delegation starts a stopped Colibri by itself, and it stops again after idle time.
- `learning_check.py`: audits a question bank: keys, explanations, key position, option length, topics and sources, each rule with its study.
- `text_check.py`: readability and plain language measures of a text (`check`), and the comprehension test with readers (`protocol`, `evidence`).
- `slow_links.py`: checks the links to a site that often does not answer. It warns when the site is down and fails when a page does not exist.
- `icons.py`: finds the icon of a product in the icon repositories cloned next to this one (`find`) and copies an official one of SAP or Google Cloud with its origin (`add`).
- `diagrams.py`: draws the images of `docs/images/` in one style (`build`) and finds the ones that leave it (`check`).
- `media.py`: finds open-licensed images with their author (`search`), saves one with its alt text and credit (`attach`), and audits the media of a repository (`audit`).
- `router.py`: says which repository, folder, recipe and tools a request is about (`route`, `tasks`, `done`, `check`). `repo_fingerprint.py` reads what a folder is from its own files, with the file behind every signal.
- `plan_autopilot.py`: turns an instruction into a work plan, runs it and publishes one pull request (`plan`, `go`, `run`, `publish`). `planner.py` picks Claude Haiku, Sonnet, Opus or the local planner. `plan_contract.py` is the one contract that fixes, repairs and validates a draft.
- `execute.py`: the executor loop (`check`, `run`, `status`, `resume`, `pause`, `unpause`, `cancel`, `clean`, `report`). `scheduler.py` is its ready queue and resource pools, `resources.py` reads the free memory and `workplan.py` validates a plan and finds file conflicts.
- `bench_parallel.py`: measures the executor loop at several concurrency levels on the same plan, with simulated agents.
- `control.py` and `control_jobs.py`: the local dashboard and the bounded jobs it may start.
- `bench_tasks.py`: the synthetic bench tasks and the code that grades them. No model grades another.
- `analyze.py`: finds the models of the machine and of each provider, tests the allowed ones overnight and writes the report (`prepare`, `plan`, `run`, `report`). `analyze-models.ps1` and `analyze-models.sh` run it. It never downloads a model.
- `providers.py`: the transport for providers with an OpenAI-compatible API (`status`, `models`, `check`). Keys come from the environment and are never stored or printed.
- `preserve.py`: snapshots and compares protected data, and lists what an extraction still misses.
- `safe_patch.py`: builds a patch for git am and proves it applies and passes the tests on its base.
- `skill_audit.py`: lists what a third-party skill, plugin or MCP server can do, without running it, saves the verdict `hooks/install_gate.py` checks, and looks for known campaigns in the skills already installed.
- `memory.py`: local technical memory in SQLite FTS5, outside every repository, with export and expiry of agent hints, meaning vectors from the local Ollama (`index`), search by words and meaning with references (`find`) and a comparison on the owner's questions (`eval`).
- `learnings.py`: cross-repo learning store in `~/.standards/learnings.sqlite` (`record`, `harvest`, `list`, `digest`, `promote`, `apply`, `dismiss`). Hooks feed recurring errors, model routing bypasses, missing MCPs and workflow gaps from every repository back into `standards` automatically at startup.
- `workqueue.py`: a queue between the owner's remote VM and the notebook, over SSH, with claims that expire, one result per task, privacy checks before a task enters, and backup and restore.
- `skill_eval.py`: runs the cases of a skill's `evals.yml` several times on fresh fixtures, grades each answer with a program and flags the steps most runs skip. `guardrails.py`: the forbidden patterns and module boundaries a repository declares, enforced by `standard.py check`.
- `evidence.py`: the result format and the report writer the other scripts share.
- `standard.py`: the engine of the standard. Run `python scripts/standard.py --help` for the commands. Needs PyYAML (`pip install pyyaml`).
- `publish-templates.sh` (bash) and `publish-templates.ps1` (Windows PowerShell): build one template repository per profile and push them to GitHub as template repositories. They need Python with PyYAML and the GitHub CLI (`gh`), logged in.
- `publish-skills.sh` and `publish-skills.ps1`: build the public `skills` repository from `skills/` and publish it with a release that holds the ZIP files.
- `setup-opencode.sh` and `setup-opencode.ps1`: set up OpenCode for every repository from `settings/opencode/`. They merge the standard's rules into an existing global config after a backup: your keys stay and the stricter rule wins.
- `protect-repo.sh` and `protect-repo.ps1`: apply `settings/ruleset-main.json` to a repository, so changes need a pull request that passes the standard check.
- On Windows, run the PowerShell versions in a window where you first ran `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force`, because Windows blocks unsigned scripts by default.
