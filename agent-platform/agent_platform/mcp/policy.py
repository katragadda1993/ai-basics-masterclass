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

    def __post_init__(self) -> None:
        # Grants are a security boundary, not loosely typed configuration.
        # Reject truthy strings/integers so a deserializer cannot accidentally
        # turn an explicit denial into permission.
        if not isinstance(self.server_id, str) or not self.server_id.strip():
            raise ValueError("server_id must be a non-empty string")
        if not isinstance(self.tool_name, str) or not self.tool_name.strip():
            raise ValueError("tool_name must be a non-empty string")
        if not isinstance(self.risk, ToolRisk):
            raise ValueError("risk must be a ToolRisk value")
        if type(self.allow_write) is not bool:
            raise ValueError("allow_write must be a boolean")
        if type(self.allow_consequential) is not bool:
            raise ValueError("allow_consequential must be a boolean")

    def permits(self, server_id: str, tool_name: str, risk: ToolRisk) -> bool:
        if self.server_id != server_id or self.tool_name != tool_name or self.risk is not risk:
            return False
        if risk is ToolRisk.READ:
            return True
        if risk is ToolRisk.WRITE:
            return self.allow_write
        if risk is ToolRisk.CONSEQUENTIAL:
            return self.allow_consequential
        return False
