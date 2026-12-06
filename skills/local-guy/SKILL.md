---
name: local-guy
description: Save Claude usage by having a local AI model (Ollama) write code, then reviewing and fixing it. Use before writing or changing code, when the user wants to save usage or tokens, or mentions a local, offline, private or free model, Ollama or Unsloth. Also for bulk work (summaries, drafts, classifying) and fine-tuning or exporting models with Unsloth.
---
# The Local Guy

The point: the code you write costs the most usage. A local model writes it for free; you write a short spec, read the result and fix what is wrong.

## Writing code (the default)

1. **Spec, not code** (for tests too: delegate the test file as well). Call `local_ask` with:
   - `prompt`: what to build or change, in a few lines: function names, signatures, behaviour, edge cases, the style to match. Don't write the code in the prompt.
   - `files`: paths of the files it needs to see (related code, types, an example to copy). Pass paths: never paste file contents, that costs what you are saving.
   - `write_to`: the one file to create or change. It writes the whole file and you get back a diff (or a line count for a new file), not the code.
2. **Review.** Read the diff, or `Read` a new file. Check it against the spec and [guidelines.md](../../guidelines.md): wrong logic, missing edge cases, invented APIs, unrequested features, changes it was not asked to make.
3. **Fix small, redo big.** Small mistakes: fix with `Edit`. Mostly wrong: call `local_ask` again on the same `write_to` with what to correct (it sees its current version). Write it yourself only after a second failed try.
4. **Verify** as you would your own code: run the tests or the code.

One file per call; for several files, call once per file and pass the earlier ones in `files`.

**Do it yourself** when the change is a few lines (an `Edit` is cheaper than a spec), for tricky reasoning or security-critical code, or when `local_ask` fails (Ollama not running, no model). Say so in one line when you fall back.

## Other work

- Summaries, drafts, commit messages, classifying, translation, test data, a second opinion: `local_ask` without `write_to`.
- Data the user marked private: send it only to `local_ask`; it never leaves the machine (skip models whose name contains `cloud`, which run remotely).
- `local_ask` already sends the guidelines as the system prompt. With Unsloth Studio's `chat` tool, pass the full text of guidelines.md as its `system` argument.
- Unsloth Studio tools (`unsloth-studio` server, when running): load and chat with models, fine-tune, export, track jobs.
- No model installed: run `/the-local-guy:setup`. For Unsloth models: `/the-local-guy:unsloth`. Pick the model with `model` or the `LOCAL_GUY_MODEL` setting; prefer a coder model.
