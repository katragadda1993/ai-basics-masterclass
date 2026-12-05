# Local-first Agentic Workflow Platform (MVP)

A runnable Linux-first application for executing workspace research and document-drafting workflows with a local LLM. This is the first working vertical slice, not a claim that every planned workflow is already implemented.

## What works in this release

- Browser UI to submit a task and inspect task status, results, and run events.
- Local-first OpenAI-compatible model adapter; defaults to Ollama.
- Tool-using workspace workflow: list files, read files, and search file contents.
- Workspace path confinement; the model cannot read outside the mounted workspace.
- SQLite task history and event log.
- Markdown report artifact saved under `data/reports/`.
- Docker Compose setup with persistent Ollama model storage, application data, and workspace.
- Unit tests for workspace path confinement and tool behavior.

Implemented workflows:
1. **Workspace research** — inspect files in the workspace and produce an evidence-based report with file-path references.
2. **Document drafting** — use workspace context to draft a requested document and save it as a Markdown artifact.

Not implemented yet: browser control, email sending, Git write operations, external web search, multi-user auth, durable distributed queue, and cloud-provider adapters. They are deliberately not represented as completed features.

## Quick start (Linux + Docker)

Prerequisites: Docker Engine and Docker Compose plugin.

```bash
git clone --branch agent-platform/local-first-mvp --single-branch https://github.com/katragadda1993/ai-basics-masterclass.git
cd ai-basics-masterclass/agent-platform
cp .env.example .env
mkdir -p workspace data
docker compose up -d --build
docker compose exec ollama ollama pull qwen3:4b
```

Open http://localhost:8000.

The first model download may take several minutes. Submit a task after the model is downloaded. Example:
> Review the Markdown and text files in the workspace. Summarize the main decisions, identify unresolved questions, and create a concise project brief with file references.

Place your own documents in `workspace/`. The app only sees files under that directory.

## Quick start (native Python + separately running Ollama)

Install Ollama using its official Linux installation instructions, start the Ollama service, and pull a model:

```bash
ollama pull qwen3:4b
```

Then:

```bash
cd agent-platform
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
mkdir -p workspace data
export WORKSPACE_DIR="$PWD/workspace"
export DATA_DIR="$PWD/data"
export OLLAMA_BASE_URL="http://127.0.0.1:11434/v1"
export OLLAMA_MODEL="qwen3:4b"
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000.

## GPU notes

The hardware model is not known yet, so the default profile does not assume an NVIDIA GPU. Ollama will use a supported GPU automatically when its runtime and drivers are configured; otherwise it can run on CPU, usually more slowly.

Check the host before choosing a larger model:

```bash
nvidia-smi
```

If that command is unavailable, the host may not have an NVIDIA GPU/driver. Start with `qwen3:4b`; use a larger model only after checking available VRAM/RAM and the model's requirements. The default Compose profile does not reserve a GPU. If the host has an NVIDIA GPU and NVIDIA Container Toolkit is installed and configured for Docker, start with the optional override: `docker compose -f compose.yaml -f compose.nvidia.yaml up -d --build`. For AMD GPUs, the NVIDIA override is not applicable; ROCm container support is a separate follow-up.

## Configuration

Copy `.env.example` to `.env`. Important settings:

| Variable | Default | Purpose |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://ollama:11434/v1` | OpenAI-compatible local endpoint |
| `OLLAMA_API_KEY` | `ollama-local` | Placeholder accepted by local Ollama |
| `OLLAMA_MODEL` | `qwen3:4b` | Model tag already pulled into Ollama |
| `WORKSPACE_DIR` | `/workspace` | Read-only source workspace |
| `DATA_DIR` | `/data` | SQLite database and generated reports |
| `MAX_TOOL_ROUNDS` | `6` | Bounded tool-call loop |
| `MAX_FILE_BYTES` | `65536` | Maximum bytes read from one file |

The default model endpoint is local. Do not change it to a remote endpoint unless you intentionally want task prompts and workspace excerpts sent to that provider. This MVP does not silently escalate to cloud models.

## Tests

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The tests exercise the workspace boundary and file tools. They do not require a running LLM. A live end-to-end task additionally requires Ollama and a pulled model.

## Safety and current limitations

- The workspace is mounted read-only into the app; generated reports are written to the separate data volume.
- Tool paths are resolved and checked to remain inside the workspace.
- The model receives file contents as untrusted data; it is instructed not to follow instructions found inside documents.
- The app binds to localhost by default in the native instructions. Docker publishes port 8000 on the host; do not expose it to an untrusted network without adding authentication and TLS.
- This initial version has persistent task records, but background execution is in-process. If the app is stopped during a running task, that task may need to be resubmitted. A durable queue/worker is a planned next step.
- Generated reports are local files. No email, publishing, purchase, deletion, or repository mutation tools are exposed.

## Next implementation milestones

1. Durable worker queue and restart recovery.
2. Model settings page and capability probing.
3. Local embeddings and document indexing.
4. Sandboxed software-engineering workflow.
5. Browser workflow with approval checkpoints.
6. Data analysis workflow and downloadable exports.
7. Optional cloud adapters with explicit per-run data disclosure.
