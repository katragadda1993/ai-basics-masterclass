from .tools import list_workspace_files, read_workspace_file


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
        return ("# Draft preview (offline demo)\n\n"
                f"**Request:** {prompt}\n\n## Workspace context\n" +
                ("\n".join(excerpts) if excerpts else "No readable workspace context found.") +
                "\n\n## Next step\nReplace this preview with a model-generated draft. Verify all facts before use.\n")
    return ("# Workspace inspection (offline demo)\n\n"
            f"**Request:** {prompt}\n\n## Files inspected\n" +
            ("\n".join(f"- `{p}`" for p in files) if files else "No readable files found.") +
            "\n\n## Evidence excerpts\n" +
            ("\n".join(excerpts) if excerpts else "No non-empty readable text found.") +
            "\n\n## Limitations\nDeterministic preview only: no language model, internet access, or synthesized conclusions.\n")
