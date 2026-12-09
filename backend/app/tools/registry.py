"""The registry of tools the platform knows. Only tools registered here can ever run."""

from functools import lru_cache

from app.tools.base import ToolSpec
from app.tools.builtin import approval, artifacts, external, tasks


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._tools:
            raise ValueError(f"Tool {spec.name!r} is already registered.")
        self._tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def all(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def names(self) -> list[str]:
        return list(self._tools)

    def __contains__(self, name: object) -> bool:
        return name in self._tools


def build_default_registry() -> ToolRegistry:
    registry = ToolRegistry()
    for spec in (
        tasks.CREATE_TASK,
        tasks.LIST_TASKS,
        tasks.UPDATE_TASK,
        external.SEARCH_INFORMATION,
        artifacts.GENERATE_EMAIL_DRAFT,
        artifacts.CREATE_MEETING_AGENDA,
        artifacts.GENERATE_REPORT,
        approval.REQUEST_HUMAN_APPROVAL,
        external.SEND_EMAIL,
    ):
        registry.register(spec)
    return registry


@lru_cache
def get_registry() -> ToolRegistry:
    return build_default_registry()
