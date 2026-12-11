from __future__ import annotations

import os
from pathlib import Path

import pytest

from agent_platform.mcp.approval_store import SQLiteApprovalStore


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW"), reason="O_NOFOLLOW is platform-specific")
def test_database_symlink_is_rejected_without_changing_target_permissions(tmp_path: Path) -> None:
    target = tmp_path / "valuable.txt"
    target.write_text("keep me", encoding="utf-8")
    target.chmod(0o644)
    link = tmp_path / "approvals.sqlite3"
    link.symlink_to(target)

    with pytest.raises(OSError):
        SQLiteApprovalStore(str(link))

    assert target.read_text(encoding="utf-8") == "keep me"
    assert (target.stat().st_mode & 0o777) == 0o644


def test_database_file_is_created_with_private_permissions(tmp_path: Path) -> None:
    database = tmp_path / "approvals.sqlite3"
    SQLiteApprovalStore(str(database))
    assert database.is_file()
    assert (database.stat().st_mode & 0o777) == 0o600
