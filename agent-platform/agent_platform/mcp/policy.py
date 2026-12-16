from __future__ import annotations
from dataclasses import dataclass
from enum import Enum

class ToolRisk(str, Enum):
    READ = "read"
    WRITE = "write"
    CONSEQUENTIAL = "consequential"

class Decision(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"

@dataclass(frozen=True, slots=True)
class ToolGrant:
    server_id: str
    tool_name: str
    risk: ToolRisk
    allow_write: bool = False
    allow_consequential: bool = False

    def permits(self, server_id: str, tool_name: str, risk: ToolRisk) -> bool:
        if self.server_id != server_id or self.tool_name != tool_name or self.risk is not risk:
            return False
        if risk is ToolRisk.READ:
            return True
        if risk is ToolRisk.WRITE:
            return self.allow_write
        return self.allow_consequential
