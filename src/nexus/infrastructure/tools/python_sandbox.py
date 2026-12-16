import ast
import asyncio
import json
import sys
from typing import Any

from pydantic import BaseModel, Field

ALLOWED_IMPORTS = {"math", "statistics", "json", "datetime", "collections", "itertools"}
FORBIDDEN_NAMES = {
    "__import__",
    "eval",
    "exec",
    "compile",
    "open",
    "input",
    "globals",
    "locals",
    "vars",
}


class PythonSandboxInput(BaseModel):
    code: str = Field(
        min_length=1, max_length=8000, description="Python snippet assigning `result`"
    )


class PythonSandboxOutput(BaseModel):
    result: Any
    stdout: str = ""


class CodeSafetyError(ValueError):
    """Raised when submitted Python code violates AST or import restrictions."""


def _validate_ast(code: str) -> None:
    tree = ast.parse(code, mode="exec")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_pkg = alias.name.split(".")[0]
                if root_pkg not in ALLOWED_IMPORTS:
                    raise CodeSafetyError(f"Import '{root_pkg}' is not allowed in sandbox")
        elif isinstance(node, ast.ImportFrom):
            root_pkg = (node.module or "").split(".")[0]
            if root_pkg not in ALLOWED_IMPORTS:
                raise CodeSafetyError(f"Import from '{root_pkg}' is not allowed in sandbox")
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            raise CodeSafetyError(f"Use of '{node.id}' is forbidden in sandbox")
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise CodeSafetyError("Dunder attribute access is forbidden in sandbox")


async def run_python_sandbox(
    payload: PythonSandboxInput, timeout_seconds: float = 5.0
) -> PythonSandboxOutput:
    """Validate and execute a restricted Python data snippet in a child process."""
    _validate_ast(payload.code)

    runner_code = (
        "import io, json, sys\n"
        "_orig_stdout = sys.__stdout__\n"
        "buf = io.StringIO()\n"
        "sys.stdout = buf\n"
        "ns = {'__builtins__': {'abs': abs, 'min': min, 'max': max, 'sum': sum, 'len': len, "
        "'round': round, 'sorted': sorted, 'enumerate': enumerate, 'zip': zip, 'range': range, "
        "'float': float, 'int': int, 'str': str, 'bool': bool, 'list': list, 'dict': dict, "
        "'set': set}}\n"
        f"exec({payload.code!r}, ns)\n"
        "sys.stdout = _orig_stdout\n"
        "print('__NEXUS_RESULT__:' + json.dumps(ns.get('result'), default=str), "
        "file=_orig_stdout, flush=True)\n"
    )

    proc = await asyncio.create_subprocess_exec(
        sys.executable,
        "-I",
        "-c",
        runner_code,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout_bytes, stderr_bytes = await asyncio.wait_for(
            proc.communicate(),
            timeout=timeout_seconds,
        )
    except TimeoutError:
        proc.kill()
        await proc.communicate()
        raise

    if proc.returncode != 0:
        err_msg = (
            stderr_bytes.decode("utf-8", errors="replace").strip() or "Sandbox execution failed"
        )
        raise RuntimeError(err_msg)

    raw_out = stdout_bytes.decode("utf-8", errors="replace")
    marker = "__NEXUS_RESULT__:"
    result_val: Any = None
    printed_lines: list[str] = []

    for line in raw_out.splitlines():
        if line.startswith(marker):
            result_val = json.loads(line.removeprefix(marker))
        else:
            printed_lines.append(line)

    return PythonSandboxOutput(result=result_val, stdout="\n".join(printed_lines))
