import argparse
import asyncio
import os
import sys
import uuid
from typing import Any

import httpx


def _extract_access_token(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    for key in ("access_token", "token"):
        if isinstance(payload.get(key), str) and payload[key]:
            return payload[key]
    for container in ("tokens", "data", "session"):
        nested = payload.get(container)
        if isinstance(nested, dict) and isinstance(nested.get("access_token"), str):
            return nested["access_token"]
    return None


class ApiTester:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client
        self.headers: dict[str, str] = {}
        self.results: list[tuple[str, str, int, str]] = []

    async def check(
        self,
        group: str,
        name: str,
        method: str,
        path: str,
        *,
        expected: tuple[int, ...] = (200,),
        json_body: dict[str, Any] | None = None,
        data_body: dict[str, Any] | None = None,
        stream: bool = False,
    ) -> Any:
        try:
            if not stream:
                resp = await self.client.request(
                    method,
                    path,
                    headers=self.headers,
                    json=json_body,
                    data=data_body,
                )
                ok = resp.status_code in expected
                body_preview = resp.text[:240].replace("\n", " ")
                self.results.append(
                    (group, name, resp.status_code, "PASS" if ok else f"FAIL: {body_preview}")
                )
                if not ok:
                    return None
                if "application/json" in resp.headers.get("content-type", ""):
                    return resp.json()
                return resp.text

            chunks: list[str] = []
            async with self.client.stream(
                method, path, headers=self.headers, json=json_body
            ) as resp:
                ok = resp.status_code in expected
                if ok:
                    async for line in resp.aiter_lines():
                        if line.startswith("data: "):
                            payload = line.removeprefix("data: ")
                            if payload == "[DONE]":
                                break
                            chunks.append(payload)
                    preview = "".join(chunks)[:120]
                else:
                    raw_body = await resp.aread()
                    preview = raw_body.decode("utf-8", errors="replace")[:200].replace("\n", " ")
                self.results.append(
                    (group, name, resp.status_code, "PASS" if ok else f"FAIL: {preview}")
                )
                return "".join(chunks) if ok else None
        except httpx.HTTPError as exc:
            self.results.append((group, name, 0, f"FAIL: {type(exc).__name__}: {exc}"))
            return None


async def _discover_chat_conversations_path(client: httpx.AsyncClient) -> str:
    """Resolve the mounted conversations collection path from OpenAPI if available."""
    preferred = "/api/v1/chat/conversations"
    fallback = "/api/v1/conversations"
    try:
        resp = await client.get("/openapi.json")
        if resp.status_code != 200:
            return preferred
        paths: dict[str, Any] = resp.json().get("paths", {})
        candidates = [
            p
            for p, methods in paths.items()
            if "conversations" in p and isinstance(methods, dict) and "post" in methods
        ]
        if preferred in candidates:
            return preferred
        if fallback in candidates:
            return fallback
        if candidates:
            return sorted(candidates, key=len)[0]
    except httpx.HTTPError:
        pass
    return preferred


async def run_suite(base_url: str, model_identifier: str, provider_api_key: str | None) -> int:
    run_tag = uuid.uuid4().hex[:8]
    email = f"smoke_{run_tag}@gmail.com"
    password = "StrongSmokePassword!123"

    async with httpx.AsyncClient(base_url=base_url, timeout=30.0) as client:
        t = ApiTester(client)
        chat_conv_path = await _discover_chat_conversations_path(client)

        # 0. Root health
        await t.check("app", "GET /health", "GET", "/health")

        # 1. Auth
        auth_data = await t.check(
            "auth",
            "POST /api/v1/auth/register",
            "POST",
            "/api/v1/auth/register",
            expected=(200, 201),
            json_body={"email": email, "password": password, "full_name": "Smoke User"},
        )
        token = _extract_access_token(auth_data)

        if not token:
            login_data = await t.check(
                "auth",
                "POST /api/v1/auth/login",
                "POST",
                "/api/v1/auth/login",
                expected=(200,),
                json_body={"email": email, "password": password},
            )
            token = _extract_access_token(login_data)

        if not token:
            form_login_data = await t.check(
                "auth",
                "POST /api/v1/auth/login (form)",
                "POST",
                "/api/v1/auth/login",
                expected=(200,),
                data_body={"username": email, "password": password},
            )
            token = _extract_access_token(form_login_data)

        if token:
            t.headers["Authorization"] = f"Bearer {token}"

        # 2. Models
        await t.check("models", "GET /api/v1/models/providers", "GET", "/api/v1/models/providers")
        await t.check("models", "GET /api/v1/models", "GET", "/api/v1/models")

        provider_body: dict[str, Any] = {
            "name": "openrouter",
            "base_url": "https://openrouter.ai/api/v1",
        }
        if provider_api_key:
            provider_body["api_key"] = provider_api_key

        provider = await t.check(
            "models",
            "POST /api/v1/models/providers",
            "POST",
            "/api/v1/models/providers",
            expected=(200, 201),
            json_body=provider_body,
        )
        model_id: str | None = None
        if provider and provider.get("id"):
            registered = await t.check(
                "models",
                "POST /api/v1/models",
                "POST",
                "/api/v1/models",
                expected=(200, 201),
                json_body={
                    "provider_id": provider["id"],
                    "model_identifier": model_identifier,
                    "display_name": f"Smoke {model_identifier}",
                },
            )
            model_id = (registered or {}).get("id")

        completion_payload = {
            "model_id": model_id,
            "model_identifier": model_identifier,
            "messages": [{"role": "user", "content": "Reply with OK"}],
            "max_tokens": 64,
        }
        await t.check(
            "models",
            "POST /api/v1/models/complete",
            "POST",
            "/api/v1/models/complete",
            expected=(200, 502),
            json_body=completion_payload,
        )
        await t.check(
            "models",
            "POST /api/v1/models/stream",
            "POST",
            "/api/v1/models/stream",
            expected=(200, 404, 502),
            json_body=completion_payload,
            stream=True,
        )

        # 3. Chat
        conv = await t.check(
            "chat",
            f"POST {chat_conv_path}",
            "POST",
            chat_conv_path,
            expected=(200, 201),
            json_body={"title": f"Smoke {run_tag}", "default_model_id": model_id},
        )
        if conv and conv.get("id"):
            cid = conv["id"]
            await t.check("chat", f"GET {chat_conv_path}", "GET", chat_conv_path)
            await t.check(
                "chat",
                f"GET {chat_conv_path}/{{id}}",
                "GET",
                f"{chat_conv_path}/{cid}",
            )
            await t.check(
                "chat",
                f"POST {chat_conv_path}/{{id}}/messages",
                "POST",
                f"{chat_conv_path}/{cid}/messages",
                expected=(200, 201, 502),
                json_body={
                    "content": "Summarize architecture in one line.",
                    "model_id": model_id,
                },
            )

        # 4. Agent (HITL run + optional resume)
        thread_id = f"smoke-{run_tag}"
        agent_run = await t.check(
            "agent",
            "POST /api/v1/agent/run",
            "POST",
            "/api/v1/agent/run",
            expected=(200, 201, 502),
            json_body={
                "thread_id": thread_id,
                "prompt": "Please delete all expired temp rows",
                "model_id": model_id,
                "approval_keywords": ["delete all"],
            },
        )
        if agent_run and agent_run.get("thread_id") and agent_run.get("status") == "interrupted":
            await t.check(
                "agent",
                "POST /api/v1/agent/resume",
                "POST",
                "/api/v1/agent/resume",
                expected=(200, 502),
                json_body={"thread_id": agent_run["thread_id"], "approved": True},
            )

        # 5. Tools
        await t.check("tools", "GET /api/v1/tools", "GET", "/api/v1/tools")
        await t.check(
            "tools",
            "POST /api/v1/tools/execute (sandbox)",
            "POST",
            "/api/v1/tools/execute",
            json_body={
                "tool_name": "python_sandbox",
                "arguments": {"code": "result = sum([1, 2, 3])"},
            },
        )

        # 6. RAG
        doc = await t.check(
            "rag",
            "POST /api/v1/rag/ingest",
            "POST",
            "/api/v1/rag/ingest",
            json_body={
                "title": "Nexus Architecture",
                "content": "Nexus uses FastAPI, PostgreSQL pgvector, and LangGraph checkpointing.",
            },
        )
        doc_ids = [doc["document_id"]] if doc and doc.get("document_id") else None
        await t.check(
            "rag",
            "POST /api/v1/rag/search",
            "POST",
            "/api/v1/rag/search",
            json_body={
                "query": "pgvector LangGraph",
                "top_k": 3,
                "document_ids": doc_ids,
            },
        )
        await t.check(
            "rag",
            "POST /api/v1/rag/query",
            "POST",
            "/api/v1/rag/query",
            expected=(200, 502),
            json_body={
                "query": "How does checkpointing work?",
                "model_id": model_id,
                "document_ids": doc_ids,
            },
        )

        # 7. Training
        ds = await t.check(
            "training",
            "POST /api/v1/training/datasets",
            "POST",
            "/api/v1/training/datasets",
            expected=(200, 201),
            json_body={
                "name": f"smoke_ds_{run_tag}",
                "storage_uri": "s3://nexus-artifacts/smoke.jsonl",
                "samples": [{"instruction": "Hi", "output": "Hello"}],
            },
        )
        if ds and ds.get("id"):
            job = await t.check(
                "training",
                "POST /api/v1/training/jobs",
                "POST",
                "/api/v1/training/jobs",
                expected=(200, 201),
                json_body={
                    "dataset_id": ds["id"],
                    "base_model": model_identifier,
                    "method": "qlora",
                },
            )
            if job and job.get("id"):
                jid = job["id"]
                await t.check(
                    "training",
                    "GET /api/v1/training/jobs/{id}",
                    "GET",
                    f"/api/v1/training/jobs/{jid}",
                )
                await t.check(
                    "training",
                    "POST /api/v1/training/jobs/{id}/cancel",
                    "POST",
                    f"/api/v1/training/jobs/{jid}/cancel",
                )

        # 8. Observability & Evals
        await t.check("observability", "GET /api/v1/ready", "GET", "/api/v1/ready")
        await t.check("observability", "GET /api/v1/metrics", "GET", "/api/v1/metrics")
        await t.check(
            "observability",
            "POST /api/v1/evals/run",
            "POST",
            "/api/v1/evals/run",
            json_body={
                "suite_name": "smoke-eval",
                "cases": [
                    {
                        "case_id": "c1",
                        "prompt": "What is pgvector?",
                        "answer": "pgvector enables vector search [1].",
                        "expected_keywords": ["vector"],
                        "require_citations": True,
                        "tokens_used": 25,
                        "max_tokens_allowed": 200,
                    }
                ],
            },
        )

    failures = 0
    print("\nRouter Smoke Results:")
    for group, name, code, status in t.results:
        print(f"  [{group:13}] {name:46} -> {code} ({status})")
        if status.startswith("FAIL"):
            failures += 1
    return 1 if failures else 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Smoke-test all NexusAI routers")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--model", default="nvidia/nemotron-3-ultra-550b-a55b:free")
    args = parser.parse_args()
    api_key = os.getenv("OPENROUTER_API_KEY")
    sys.exit(asyncio.run(run_suite(args.base_url, args.model, api_key)))


if __name__ == "__main__":
    main()
