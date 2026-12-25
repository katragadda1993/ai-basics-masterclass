"""Regression tests for conservative MCP mutation-risk inference."""
import pytest

from agent_platform.mcp.catalog import CatalogCache


def tool(name, *, annotations=None):
    row = {
        "name": name,
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    }
    if annotations is not None:
        row["annotations"] = annotations
    return row


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("add_issue_labels", "write"),
        ("assign_issue", "write"),
        ("request_review", "write"),
        ("resolve_review_thread", "write"),
        ("unlock_issue_conversation", "write"),
        ("reopen_issue", "write"),
        ("watch_repository", "write"),
        ("unstar_repository", "write"),
        ("submit_review", "write"),
        ("create_pull_request", "consequential"),
        ("merge_pull_request", "consequential"),
        ("archive_repository", "consequential"),
        ("delete_branch", "consequential"),
        ("github.setLabel", "write"),
        ("issues.replaceAssignees", "write"),
        ("repository.rename_default_branch", "write"),
        ("projects.reset_status", "write"),
        ("collaborators.inviteUser", "consequential"),
        ("repository.fork", "consequential"),
        ("pulls.createPullRequest", "consequential"),
        ("git.pushBranch", "consequential"),
        ("actions.dispatchWorkflow", "consequential"),
        ("github.workflow_dispatch", "consequential"),
        ("repository.push_changes", "consequential"),
        ("deploy_application", "consequential"),
        ("create_deployment", "consequential"),
        ("actions.runWorkflow", "consequential"),
        ("automation.trigger_workflow", "consequential"),
        ("workflow.startWorkflow", "consequential"),
        ("workflow.schedule_workflow", "consequential"),
        ("ci.runPipeline", "consequential"),
        ("jobs.execute_job", "consequential"),
        ("release.launchDeployment", "consequential"),
        ("deployment.start_deployment", "consequential"),
        ("workflow.executeWorkflow", "consequential"),
        ("jobs.run_job", "consequential"),
        ("pipeline.startPipeline", "consequential"),
        ("pipeline.trigger_pipeline", "consequential"),
        ("scheduler.schedule_job", "consequential"),
        ("automation.launchWorkflow", "consequential"),
        ("ci.rerun_workflow", "consequential"),
        ("jobs.rerun_job", "consequential"),
    ],
)
def test_common_external_mutations_cannot_be_downgraded_to_read(name, expected):
    catalog = CatalogCache()
    catalog.update("server", [tool(name)], risk_overrides={name: "read"})
    assert catalog.find("server", name)["_risk"] == expected


def test_read_only_operator_classification_remains_available_for_non_mutating_tools():
    catalog = CatalogCache()
    catalog.update(
        "server",
        [tool("get_issue"), tool("search_repositories")],
        risk_overrides={"get_issue": "read", "search_repositories": "read"},
    )
    assert catalog.find("server", "get_issue")["_risk"] == "read"
    assert catalog.find("server", "search_repositories")["_risk"] == "read"


def test_destructive_annotation_only_raises_risk():
    catalog = CatalogCache()
    catalog.update(
        "server",
        [tool("inspect_record", annotations={"destructiveHint": True, "readOnlyHint": True})],
        risk_overrides={"inspect_record": "read"},
    )
    assert catalog.find("server", "inspect_record")["_risk"] == "consequential"
