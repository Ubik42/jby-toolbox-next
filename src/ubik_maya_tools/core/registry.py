"""Explicit, lazy registration of migrated tools only."""
from dataclasses import dataclass
from importlib import import_module
from typing import Callable, Optional


@dataclass(frozen=True)
class ToolSpec:
    id: str
    label: str
    category: str
    entrypoint: Optional[str] = None
    source_ids: tuple[str, ...] = ()
    status: str = 'planned'


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if spec.id in self._tools:
            raise ValueError(f'工具标识重复：{spec.id}')
        if spec.entrypoint and not spec.entrypoint.startswith('ubik_maya_tools.'):
            raise ValueError('工具入口必须属于统一工程。')
        self._tools[spec.id] = spec

    def list_tools(self) -> tuple[ToolSpec, ...]:
        return tuple(self._tools.values())

    def resolve(self, tool_id: str) -> Callable:
        spec = self._tools[tool_id]
        if spec.status != 'ready' or not spec.entrypoint:
            raise RuntimeError(f'工具尚未完成迁移：{spec.label}')
        module_name, function_name = spec.entrypoint.split(':', 1)
        function = getattr(import_module(module_name), function_name)
        if not callable(function):
            raise TypeError(f'工具入口不可调用：{spec.entrypoint}')
        return function
