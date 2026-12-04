# Deep Agents harness for Physical-Engineering's Last Exam

An entry for the PLE harness competition: [LangChain Deep Agents](https://github.com/langchain-ai/deepagents) (planner, sub-agents, file tools, context summarization) driving a Google-sponsored model, with its tools pointed at the task container.

## Use it

1. Clone this repository next to the competition repository ([google-research/ple](https://github.com/google-research/ple)).
2. Set `model_api` in `submission.yaml` (see `uv run python -m kit models`).
3. From the competition repository (a `google-cloud` model needs the local proxy, see `docs/models.md`):
   ```bash
   uv run python -m kit check ../ple-harness --cancel-test
   uv run python eval/run.py ../ple-harness          # writes artifacts/
   ```
4. Commit everything, `artifacts/` included (`git add -A`), push, and submit the commit on the competition site. This repository is private: install the [PLE-submission](https://github.com/apps/ple-submission) GitHub App on it before submitting.

## How it works

For each task, `harness.solve`:

1. copies the `skills/` into the task container (`/tmp/ple_harness/skills/`) and connects to the task's MCP servers, if any;
2. builds a Deep Agent whose shell and file tools run in the task container through `taskbridge` (`TaskSandbox`), with a `reviewer` sub-agent, a `time_left` tool and `mcp_find` / `mcp_call` for MCP tools;
3. runs a work round, then up to `MAX_REVIEW_ROUNDS` review-and-fix rounds while at least 30 minutes remain, and stops 5 minutes before the time limit;
4. returns the agent's last answer as the final message.

## Files

| File | Purpose |
|---|---|
| `submission.yaml` | The model, and the install and start commands |
| `serve.py` | The WebSocket endpoint: hands each task to `harness.solve` |
| `harness.py` | The Deep Agents harness. Edit `SYSTEM` / `REVIEWER` (prompts), `MAX_REVIEW_ROUNDS`, `STOP_BEFORE_SEC`, `REVIEW_MIN_SEC` |
| `skills/` | Five general engineering skills the agent loads on demand: reading documents, document control, requirement registers, calculations, deliverable QA |
| `taskbridge.py` | The competition protocol (from the competition kit) |
| `requirements.txt` | Deep Agents 0.7.44 and its stack, pinned |
| `artifacts/` | The dev-set artifacts the portal grades (written by `eval/run.py`, never by hand) |
| `AGENTS.md` | The competition rules, for a coding agent working on this entry (from the official submission template) |

Settings under `env:` in `submission.yaml`: `REASONING_EFFORT`, `MAX_OUTPUT_TOKENS`, `MAX_REVIEW_ROUNDS`, `MODEL_TIMEOUT_SEC`.

## Results (local dev runs)

| Harness · model | Tasks | Score |
|---|---|---|
| minimal starter · Gemini 3.8 Flash (tag `minimal-baseline`) | seismic-diaphragm-shear 0.259, wind-diaphragm-shear 0.117 | **0.188** (2 tasks) |
| Deep Agents · Gemini 3.8 Flash | seismic-diaphragm-shear 0.222, wind-diaphragm-shear 0.178 | **0.200** (2 tasks) |
| Deep Agents · Gemini 4 Neon | 2-task run in progress | – |

Local runs grade `rubric`/`checks-judge` tasks with Gemini 4 Neon as judge (`JUDGE_MODEL=gemini-4-neon`), not the official Claude Opus 5.5 judge.

Reference (ple-bench.com dev leaderboard, 29 tasks × 3 runs): best published pair is Hermes + Gemini 4 Neon at 0.599.
