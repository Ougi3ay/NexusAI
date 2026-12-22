import sys
import uuid

import httpx

API_BASE_URL = "http://localhost:8000"
EMAIL = "dev@nexus.ai"
PASSWORD = "StrongPassword123!"


def main() -> None:
    with httpx.Client(base_url=API_BASE_URL, timeout=60.0) as client:
        # 1. Authenticate and obtain Bearer access token
        login_res = client.post(
            "/api/v1/auth/login",
            json={"email": EMAIL, "password": PASSWORD},
        )
        login_res.raise_for_status()
        access_token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {access_token}"}

        # 2. Fetch registered models from PostgreSQL
        models_res = client.get("/api/v1/models", headers=headers)
        models_res.raise_for_status()
        models = models_res.json()
        if not models:
            print(
                "No models registered. Add an OpenRouter provider & model first.", file=sys.stderr
            )
            sys.exit(1)

        selected_model = next(
            (m for m in models if "nemotron" in m["model_identifier"].lower()),
            models[0],
        )
        model_id = selected_model["id"]
        print(
            f"Using model: {selected_model['display_name']} ({selected_model['model_identifier']})\n"
        )

        # 3. Direct stateless completion test (/api/v1/models/complete)
        complete_res = client.post(
            "/api/v1/models/complete",
            headers=headers,
            json={
                "model_id": model_id,
                "messages": [
                    {"role": "user", "content": "How many r's are in the word 'strawberry'?"}
                ],
                "temperature": 0.2,
                "max_tokens": 4096,
            },
        )
        print(f"[Direct /models/complete] HTTP {complete_res.status_code}")
        print(complete_res.json(), "\n")

        # 4. Stateful multi-turn agent chat (/api/v1/agent/run)
        thread_id = str(uuid.uuid4())
        turns = [
            "Hello! Introduce yourself in two sentences.",
            "Are you sure? Summarize what you just said in five words.",
        ]

        for prompt in turns:
            print(f"User: {prompt}")
            run_res = client.post(
                "/api/v1/agent/run",
                headers=headers,
                json={
                    "thread_id": thread_id,
                    "prompt": prompt,
                    "model_id": model_id,
                },
            )
            run_res.raise_for_status()
            payload = run_res.json()
            print(f"Agent payload: {payload}\n")

            # Handle HITL approval pause if the agent requests a gated tool
            pending = payload.get("pending_interrupt") or payload.get("interrupt")
            if pending:
                resume_res = client.post(
                    "/api/v1/agent/resume",
                    headers=headers,
                    json={
                        "thread_id": thread_id,
                        "interrupt_id": pending["interrupt_id"],
                        "approved": True,
                    },
                )
                resume_res.raise_for_status()
                print(f"Resumed payload: {resume_res.json()}\n")


if __name__ == "__main__":
    main()
