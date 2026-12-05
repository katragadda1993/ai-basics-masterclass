from pathlib import Path
import os

from . import db
from .tools import list_workspace_files, read_workspace_file

DATA_DIR = Path(os.getenv("DATA_DIR", "./data")).expanduser().resolve()


def build_demo_report(workflow: str, prompt: str) -> str:
    files = list_workspace_files()
    excerpts = []
    for relative in files[:20]:
        try:
            lines = [line.strip() for line in read_workspace_file(relative).splitlines() if line.strip()]
        except (OSError, ValueError):
            continue
        if lines:
            excerpts.append(f"- **{relative}** — " + " ".join(lines[:3])[:500])
    if workflow == "document_draft":
        return ("# Draft preview (offline demo)\n\n" + f"**Request:** {prompt}\n\n## Workspace context\n" +
                ("\n".join(excerpts) if excerpts else "No readable workspace context found.") +
                "\n\n## Next step\nReplace this preview with a model-generated draft. Verify all facts before use.\n")
    return ("# Workspace inspection (offline demo)\n\n" + f"**Request:** {prompt}\n\n## Files inspected\n" +
            ("\n".join(f"- `{p}`" for p in files) if files else "No readable files found.") +
            "\n\n## Evidence excerpts\n" + ("\n".join(excerpts) if excerpts else "No non-empty readable text found.") +
            "\n\n## Limitations\nDeterministic preview only: no language model, internet access, or synthesized conclusions.\n")


async def run_demo_task(task_id: str, workflow: str, prompt: str) -> None:
    db.update_task(task_id, status="running", model="offline-demo")
    db.add_event(task_id, "started", "Offline demo started; no model/network calls")
    try:
        if db.cancellation_requested(task_id):
            db.update_task(task_id, status="cancelled", error="Task cancelled by user")
            db.add_event(task_id, "cancelled", "Offline demo cancelled before report generation")
            return
        report = build_demo_report(workflow, prompt)
        if db.cancellation_requested(task_id):
            db.update_task(task_id, status="cancelled", error="Task cancelled by user")
            db.add_event(task_id, "cancelled", "Offline demo cancelled before artifact write")
            return
        output_dir = DATA_DIR / "reports"
        output_dir.mkdir(parents=True, exist_ok=True)
        artifact = output_dir / f"{task_id}.md"
        artifact.write_text(report + "\n", encoding="utf-8")
        db.update_task(task_id, status="completed", result=report, artifact_path=str(artifact), error=None)
        db.add_event(task_id, "completed", "Offline preview report saved")
    except Exception as exc:
        db.update_task(task_id, status="failed", error=str(exc))
        db.add_event(task_id, "failed", str(exc))
