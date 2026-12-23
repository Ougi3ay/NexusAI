from __future__ import annotations

import ast
import operator
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from nexus.modules.rag.context import (
    current_rag_run_id,
    current_rag_service,
    current_rag_user_id,
)
from nexus.modules.rag.schemas import RagQueryRequest
from nexus.modules.tools.registry import ToolRegistry

_BIN_OPS: dict[type[ast.AST], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS: dict[type[ast.AST], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


class CalculatorArgs(BaseModel):
    expression: str = Field(min_length=1, max_length=200)


def _eval_calc_node(node: ast.AST) -> float | int:
    if isinstance(node, ast.Expression):
        return _eval_calc_node(node.body)
    if (
        isinstance(node, ast.Constant)
        and isinstance(node.value, (int, float))
        and not isinstance(node.value, bool)
    ):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_calc_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_calc_node(node.left)
        right = _eval_calc_node(node.right)
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise ZeroDivisionError("Division by zero")
        return _BIN_OPS[type(node.op)](left, right)
    raise ValueError("Unsupported math expression")


def calculate_handler(args: CalculatorArgs) -> dict[str, Any]:
    tree = ast.parse(args.expression, mode="eval")
    return {"expression": args.expression, "result": _eval_calc_node(tree)}


class UtcNowArgs(BaseModel):
    format: Literal["iso", "date"] = "iso"


def utc_now_handler(args: UtcNowArgs) -> dict[str, str]:
    now = datetime.now(UTC)
    value = now.date().isoformat() if args.format == "date" else now.isoformat()
    return {"utc": value}


class KnowledgeSearchArgs(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    mode: Literal["hybrid", "vector", "keyword"] = "hybrid"
    document_ids: list[UUID] | None = None


async def knowledge_search_handler(args: KnowledgeSearchArgs) -> dict[str, Any]:
    rag_service = current_rag_service.get()
    user_id = current_rag_user_id.get()
    run_id = current_rag_run_id.get()

    if rag_service is None or user_id is None:
        return {
            "query": args.query,
            "mode": args.mode,
            "citations": [],
            "context_text": "",
            "error": "RAG context not bound for current request",
        }

    response = await rag_service.query(
        user_id=user_id,
        req=RagQueryRequest(
            query=args.query,
            top_k=args.top_k,
            mode=args.mode,
            document_ids=args.document_ids,
            run_id=run_id,
        ),
    )

    return {
        "query": response.query,
        "mode": response.mode,
        "citations": [c.model_dump(mode="json") for c in response.citations],
        "context_text": response.context_text,
    }


def register_builtin_tools(registry: ToolRegistry) -> None:
    registry.register(
        name="calculator",
        description="Evaluate a basic arithmetic expression (+, -, *, /, //, %, **).",
        args_schema=CalculatorArgs,
        handler=calculate_handler,
        timeout_seconds=5.0,
    )
    registry.register(
        name="utc_now",
        description="Return the current UTC timestamp in ISO-8601 or date format.",
        args_schema=UtcNowArgs,
        handler=utc_now_handler,
        timeout_seconds=2.0,
    )
    registry.register(
        name="knowledge_search",
        description="Search indexed documents for grounded context before answering.",
        args_schema=KnowledgeSearchArgs,
        handler=knowledge_search_handler,
        timeout_seconds=15.0,
    )