# Getting started

## 1. Create the repository

```bash
# from the folder containing this file
git init
git add -A
git commit -m "chore: project scaffold, spec and roadmap"
gh repo create diarra --public --source=. --push
```

Make it public from day one. A private repository proves nothing to a reviewer.

## 2. Open it in VS Code with a coding agent

The agent reads `CLAUDE.md` automatically. If your tool uses a different filename, symlink
or copy it:

```bash
cp CLAUDE.md AGENTS.md          # for agents that look for AGENTS.md
cp CLAUDE.md .github/copilot-instructions.md
```

## 3. The prompt to start with

> Read `CLAUDE.md`, `docs/SPEC.md`, `docs/ARCHITECTURE.md` and `docs/ROADMAP.md`.
> Then implement task **T1** only. Do not start T2.
> When you are done, run `make check`, show me the diff, and tell me which acceptance
> criteria you believe are met and which are not.

Then, for each subsequent task:

> Implement the next unchecked task in `docs/ROADMAP.md`. Same rules: one task, tests
> included, `make check` green, tick the box.

## 4. Working rhythm

- **One task, one commit.** If the agent starts touching files outside the task, stop it.
- **Read the tests, not just the code.** A passing test suite that asserts nothing is the
  most common failure mode of agent-written code. Ask: "show me the test that would fail if
  this logic were wrong."
- **Never merge red.** `make check` is the gate.
- **Push every day.** A public commit history that shows steady progress is itself evidence.

## 5. When you get stuck

Bring the diff, the failing output, and what you expected. Debugging with context beats
asking the agent to try again.

## 6. Before you call it finished

Work through the checklist at the bottom of `docs/ROADMAP.md`. The three that matter most:

1. It is **deployed** and someone can click a link and use it.
2. The **README opens with the problem**, not the stack.
3. The **demo video** is under five minutes and shows the agent recording a payment with the
   human confirmation prompt — that thirty seconds is the most memorable part of the project.
