"""Agent adapters used by the eval harness."""

from agentdoctor.agents.base import AgentRunResult, BaseAgentAdapter
from agentdoctor.agents.codex import CodexAdapter
from agentdoctor.agents.command import CommandAdapter
from agentdoctor.agents.manual import ManualAdapter

__all__ = [
    "AgentRunResult",
    "BaseAgentAdapter",
    "CodexAdapter",
    "CommandAdapter",
    "ManualAdapter",
]
