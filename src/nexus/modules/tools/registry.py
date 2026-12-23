from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError


class ToolNotFoundError(LookupError):
    """Raised when a requested tool is not registered."""


class ToolValidationError(ValueError):
    """Raised when LLM/client arguments fail the tool's Pydantic schema."""


@dataclass(slots=True)
class RegisteredTool:
    name: str
    description: str
    args_schema: type[BaseModel]
    handler: Callable[[BaseModel], Any]
    requires_approval: bool = False
    timeout_seconds: float = 15.0

    def to_openai_tool(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.args_schema.model_json_schema(),
            },
        }


class ToolRegistry:
    """Thread-safe in-memory registry of callable tools."""

    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}

    def register(
        self,
        *,
        name: str,
        description: str,
        args_schema: type[BaseModel],
        handler: Callable[[BaseModel], Any],
        requires_approval: bool = False,
        timeout_seconds: float = 15.0,
    ) -> None:
        self._tools[name] = RegisteredTool(
            name=name,
            description=description,
            args_schema=args_schema,
            handler=handler,
            requires_approval=requires_approval,
            timeout_seconds=timeout_seconds,
        )

    def get(self, name: str) -> RegisteredTool:
        tool = self._tools.get(name)
        if tool is None:
            raise ToolNotFoundError(f"Tool '{name}' is not registered")
        return tool

    def list_tools(self) -> list[RegisteredTool]:
        return list(self._tools.values())

    def export_openai_schemas(self, names: list[str] | None = None) -> list[dict[str, Any]]:
        selected = (
            [self.get(n) for n in names]
            if names is not None
            else list(self._tools.values())
        )
        return [t.to_openai_tool() for t in selected]

    async def invoke(self, name: str, raw_args: dict[str, Any]) -> Any:
        tool = self.get(name)
        try:
            validated = tool.args_schema.model_validate(raw_args)
        except ValidationError as exc:
            raise ToolValidationError(f"Invalid arguments for '{name}': {exc}") from exc

        result = tool.handler(validated)
        if inspect.isawaitable(result):
            return await result
        return result