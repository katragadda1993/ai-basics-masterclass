from pathlib import Path
import json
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
    db.add_event(task_id, "started", "Offline demo started; checkpoint recovery enabled")
    try:
        if db.cancellation_requested(task_id):
            db.update_task(task_id, status="cancelled", error="Task cancelled by user")
            db.add_event(task_id, "cancelled", "Offline demo cancelled before report generation")
            return

        report_input = json.dumps({"workflow": workflow, "prompt": prompt})
        report_step = db.start_step(task_id, "build_report", 1, report_input)
        if report_step["status"] == "completed" and report_step.get("output_json"):
            report = json.loads(report_step["output_json"])["report"]
            db.add_event(task_id, "checkpoint_reused", "Reused completed report-generation step")
        else:
            if not report_step["claimed"]:
                raise RuntimeError("Report checkpoint is already running in another execution")
            report = build_demo_report(workflow, prompt)
            if db.cancellation_requested(task_id):
                db.update_task(task_id, status="cancelled", error="Task cancelled by user")
                db.add_event(task_id, "cancelled", "Offline demo cancelled before report checkpoint")
                return
            if not db.complete_step(task_id, "build_report", json.dumps({"report": report}, ensure_ascii=False), report_step["claim_token"]):
                raise RuntimeError("Report checkpoint claim was lost before completion")

        if db.cancellation_requested(task_id):
            db.update_task(task_id, status="cancelled", error="Task cancelled by user")
            db.add_event(task_id, "cancelled", "Offline demo cancelled before artifact write")
            return

        artifact_step = db.start_step(task_id, "write_artifact", 2, json.dumps({"task_id": task_id}))
        if artifact_step["status"] != "completed" and not artifact_step["claimed"]:
            raise RuntimeError("Artifact checkpoint is already running in another execution")
        output_dir = DATA_DIR / "reports"
        output_dir.mkdir(parents=True, exist_ok=True)
        artifact = output_dir / f"{task_id}.md"
        if artifact_step["status"] != "completed" or not artifact.is_file():
            artifact.write_text(report + "\n", encoding="utf-8")
            if not db.complete_step(task_id, "write_artifact", json.dumps({"artifact_path": str(artifact)}), artifact_step["claim_token"]):
                raise RuntimeError("Artifact checkpoint claim was lost before completion")
        else:
            db.add_event(task_id, "checkpoint_reused", "Reused completed report artifact")

        if db.cancellation_requested(task_id):
            db.update_task(task_id, status="cancelled", error="Task cancelled by user")
            db.add_event(task_id, "cancelled", "Offline demo cancelled before task finalization")
            return
        db.update_task(task_id, status="completed", result=report, artifact_path=str(artifact), error=None)
        db.add_event(task_id, "completed", "Offline preview report saved")
    except Exception as exc:
        active_step = locals().get("artifact_step") or locals().get("report_step")
        if active_step and active_step.get("claimed"):
            step_key = "write_artifact" if "artifact_step" in locals() and active_step is locals().get("artifact_step") else "build_report"
            db.fail_step(task_id, step_key, "Offline workflow step failed", active_step.get("claim_token"))
        public_error = "Offline workflow failed. Inspect protected local server logs for details."
        db.update_task(task_id, status="failed", error=public_error)
        db.add_event(task_id, "failed", public_error)
