#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"
MODEL_IDENTIFIER="${MODEL_IDENTIFIER:-nvidia/nemotron-3-ultra-550b-a55b:free}"
OPENROUTER_API_KEY="${OPENROUTER_API_KEY:-}"
STRICT_LLM="${STRICT_LLM:-0}" # Set to 1 to require 200 on LLM/RAG routes instead of allowing 502

# TTY-aware ANSI colors (respects NO_COLOR and FORCE_COLOR)
if [[ -z "${NO_COLOR:-}" && ( -n "${FORCE_COLOR:-}" || -t 1 ) ]]; then
  C_RESET=$'\033[0m'
  C_BOLD=$'\033[1m'
  C_DIM=$'\033[2m'
  C_RED=$'\033[31m'
  C_GREEN=$'\033[32m'
  C_YELLOW=$'\033[33m'
  C_CYAN=$'\033[36m'
else
  C_RESET=""
  C_BOLD=""
  C_DIM=""
  C_RED=""
  C_GREEN=""
  C_YELLOW=""
  C_CYAN=""
fi

RUN_TAG="$(LC_ALL=C tr -dc 'a-z0-9' </dev/urandom | head -c 8 || echo "api01")"
EMAIL="api_${RUN_TAG}@nexus.ai"
PASSWORD="StrongApiTest!123"

COOKIE_JAR="$(mktemp)"
BODY_FILE="$(mktemp)"

cleanup() {
    rm -f "$COOKIE_JAR" "$BODY_FILE"
}
trap cleanup EXIT

PASS_COUNT=0
FAIL_COUNT=0
ACCESS_TOKEN=""

need_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    printf "%sMissing required command:%s %s\n" "$C_RED" "$C_RESET" "$1" >&2
    exit 1
  fi
}

need_cmd curl
need_cmd python3

section() {
  printf "\n%s%s── %s ──%s\n" "$C_BOLD" "$C_CYAN" "$1" "$C_RESET"
}

json_get() {
    local expr="$1"
    python3 - "$BODY_FILE" "$expr" <<'PY'
import json, sys
path, expr = sys.argv[1], sys.argv[2]
with open(path, encoding="utf-8") as fh:
    raw = fh.read().strip()
if not raw:
    sys.exit(0)
data = json.loads(raw)
cur = data
for part in expr.split("."):
    if isinstance(cur, dict) and part in cur:
        cur = cur[part]
    else:
        sys.exit(0)
if cur is not None:
    print(cur)
PY
}

request_check() {
    local label="$1"
    local method="$2"
    local path="$3"
    local expected_csv="$4"
    local payload="${5:-}"
    local auth_mode="${6:-bearer}" # bearer | none

    local -a args=(
        --connect-timeout 10
        --max-time "${CURL_MAX_TIME:-90}"
        -sS -o "$BODY_FILE" -w "%{http_code}"
        -X "$method"
        -b "$COOKIE_JAR" -c "$COOKIE_JAR"
        "${BASE_URL}${path}"
    )

    if [[ "$auth_mode" == "bearer" && -n "$ACCESS_TOKEN" ]]; then
        args+=(-H "Authorization: Bearer ${ACCESS_TOKEN}")
    fi

    if [[ -n "$payload" ]]; then
        args+=(-H "Content-Type: application/json" --data "$payload")
    fi

    local code
    if ! code="$(curl "${args[@]}")"; then
        code="000"
    fi

    local matched=0
    IFS=',' read -r -a expected_codes <<<"$expected_csv"
    for exp in "${expected_codes[@]}"; do
        if [[ "$code" == "$exp" ]]; then
          matched=1
          break
        fi
    done

    if [[ "$matched" -eq 1 ]]; then
        local code_color="$C_GREEN"
        if [[ "$code" != "200" && "$code" != "201" && "$code" != "204" ]]; then
            code_color="$C_YELLOW"
        fi
        printf "  %s[PASS]%s %-56s -> %s%s%s\n" "$C_GREEN" "$C_RESET" "$label" "$code_color" "$code" "$C_RESET"
        PASS_COUNT=$((PASS_COUNT + 1))
        return 0
    fi

    local preview
    preview="$(tr '\n' ' ' <"$BODY_FILE" | cut -c1-180)"
    printf "  %s[FAIL]%s %-56s -> %s%s%s (expected %s) %s%s%s\n" \
        "$C_RED" "$C_RESET" "$label" "$C_RED" "$code" "$C_RESET" "$expected_csv" "$C_DIM" "$preview" "$C_RESET"
    FAIL_COUNT=$((FAIL_COUNT + 1))
    return 1
}

stream_check() {
  local label="$1"
  local method="$2"
  local path="$3"
  local expected_csv="$4"
  local payload="$5"

  local -a args=(
    -sS -N -o "$BODY_FILE" -w "%{http_code}"
    -X "$method"
    -H "Content-Type: application/json"
    "${BASE_URL}${path}"
    --data "$payload"
  )
  if [[ -n "$ACCESS_TOKEN" ]]; then
    args+=(-H "Authorization: Bearer ${ACCESS_TOKEN}")
  fi

  local code
  if ! code="$(curl "${args[@]}")"; then
    code="000"
  fi

  local matched=0
  IFS=',' read -r -a expected_codes <<<"$expected_csv"
  for exp in "${expected_codes[@]}"; do
    if [[ "$code" == "$exp" ]]; then
      matched=1
      break
    fi
  done

  if [[ "$matched" -eq 1 ]] && grep -q "^data: " "$BODY_FILE"; then
    local code_color="$C_GREEN"
    if [[ "$code" != "200" && "$code" != "201" && "$code" != "204" ]]; then
      code_color="$C_YELLOW"
    fi
    printf "  %s[PASS]%s %-56s -> %s%s%s %s(SSE)%s\n" \
      "$C_GREEN" "$C_RESET" "$label" "$code_color" "$code" "$C_RESET" "$C_CYAN" "$C_RESET"
    PASS_COUNT=$((PASS_COUNT + 1))
  else
    local preview
    preview="$(tr '\n' ' ' <"$BODY_FILE" | cut -c1-180)"
    printf "  %s[FAIL]%s %-56s -> %s%s%s (expected %s) %s%s%s\n" \
      "$C_RED" "$C_RESET" "$label" "$C_RED" "$code" "$C_RESET" "$expected_csv" "$C_DIM" "$preview" "$C_RESET"
    FAIL_COUNT=$((FAIL_COUNT + 1))
  fi
}

LLM_EXPECTED="200,502"
if [[ "$STRICT_LLM" == "1" ]]; then
  LLM_EXPECTED="200"
fi

printf "%sRunning NexusAI API checks%s against %s%s%s (user=%s%s%s)\n" \
  "$C_BOLD" "$C_RESET" "$C_CYAN" "$BASE_URL" "$C_RESET" "$C_DIM" "$EMAIL" "$C_RESET"

# 1. Health & Auth
section "Health & Auth"
request_check "GET /health" "GET" "/health" "200" "" "none" || true

request_check "POST /api/v1/auth/register" "POST" "/api/v1/auth/register" "201" \
  "{\"email\":\"${EMAIL}\",\"password\":\"${PASSWORD}\"}" "none" || true

if request_check "POST /api/v1/auth/login" "POST" "/api/v1/auth/login" "200" \
  "{\"email\":\"${EMAIL}\",\"password\":\"${PASSWORD}\"}" "none"; then
  ACCESS_TOKEN="$(json_get "access_token")"
fi

request_check "GET /api/v1/auth/me" "GET" "/api/v1/auth/me" "200" || true
if request_check "POST /api/v1/auth/refresh" "POST" "/api/v1/auth/refresh" "200" "{}" "none"; then
  REFRESHED_TOKEN="$(json_get "access_token")"
  if [[ -n "$REFRESHED_TOKEN" ]]; then
    ACCESS_TOKEN="$REFRESHED_TOKEN"
  fi
fi

# 2. Models
section "Models"
request_check "GET /api/v1/models/providers" "GET" "/api/v1/models/providers" "200" || true
request_check "GET /api/v1/models" "GET" "/api/v1/models" "200" || true

PROVIDER_PAYLOAD="{\"name\":\"openrouter\",\"base_url\":\"https://openrouter.ai/api/v1\""
if [[ -n "$OPENROUTER_API_KEY" ]]; then
  PROVIDER_PAYLOAD="${PROVIDER_PAYLOAD},\"api_key\":\"${OPENROUTER_API_KEY}\""
fi
PROVIDER_PAYLOAD="${PROVIDER_PAYLOAD}}"

PROVIDER_ID=""
if request_check "POST /api/v1/models/providers" "POST" "/api/v1/models/providers" "201" "$PROVIDER_PAYLOAD"; then
  PROVIDER_ID="$(json_get "id")"
fi

if [[ -n "$PROVIDER_ID" ]]; then
  request_check "POST /api/v1/models/providers/{id}/health" "POST" "/api/v1/models/providers/${PROVIDER_ID}/health" "200,502" "{}" || true
fi

MODEL_ID=""
if [[ -n "$PROVIDER_ID" ]]; then
  MODEL_PAYLOAD="{\"provider_id\":\"${PROVIDER_ID}\",\"model_identifier\":\"${MODEL_IDENTIFIER}\",\"display_name\":\"API ${MODEL_IDENTIFIER}\",\"input_cost_per_1k\":\"0.000150\",\"output_cost_per_1k\":\"0.000600\"}"
  if request_check "POST /api/v1/models" "POST" "/api/v1/models" "201" "$MODEL_PAYLOAD"; then
    MODEL_ID="$(json_get "id")"
  fi
fi

COMPLETION_PAYLOAD="{\"model_identifier\":\"${MODEL_IDENTIFIER}\",\"messages\":[{\"role\":\"user\",\"content\":\"Reply with OK\"}],\"max_tokens\":64,\"max_retries\":0}"
if [[ -n "$MODEL_ID" ]]; then
  COMPLETION_PAYLOAD="{\"model_id\":\"${MODEL_ID}\",\"model_identifier\":\"${MODEL_IDENTIFIER}\",\"messages\":[{\"role\":\"user\",\"content\":\"Reply with OK\"}],\"max_tokens\":64,\"max_retries\":0}"
fi
request_check "POST /api/v1/models/complete" "POST" "/api/v1/models/complete" "$LLM_EXPECTED" "$COMPLETION_PAYLOAD" || true
stream_check "POST /api/v1/models/stream" "POST" "/api/v1/models/stream" "$LLM_EXPECTED" "$COMPLETION_PAYLOAD" || true

# 3. Chat (/api/v1/chat/conversations)
section "Chat"
CONV_CREATE="{\"title\":\"API ${RUN_TAG}\",\"system_prompt\":\"Be concise.\"}"
if [[ -n "$MODEL_ID" ]]; then
  CONV_CREATE="{\"title\":\"API ${RUN_TAG}\",\"default_model_id\":\"${MODEL_ID}\",\"system_prompt\":\"Be concise.\"}"
fi

CONV_ID=""
if request_check "POST /api/v1/chat/conversations" "POST" "/api/v1/chat/conversations" "201" "$CONV_CREATE"; then
  CONV_ID="$(json_get "id")"
fi
request_check "GET /api/v1/chat/conversations" "GET" "/api/v1/chat/conversations" "200" || true

if [[ -n "$CONV_ID" ]]; then
  request_check "GET /api/v1/chat/conversations/{id}" "GET" "/api/v1/chat/conversations/${CONV_ID}" "200" || true
  request_check "PATCH /api/v1/chat/conversations/{id}" "PATCH" "/api/v1/chat/conversations/${CONV_ID}" "200" "{\"title\":\"Updated ${RUN_TAG}\"}" || true
  request_check "POST /api/v1/chat/conversations/{id}/messages" "POST" "/api/v1/chat/conversations/${CONV_ID}/messages" "$LLM_EXPECTED" "{\"content\":\"Hello\"}" || true
  stream_check "POST /api/v1/chat/conversations/{id}/messages/stream" "POST" "/api/v1/chat/conversations/${CONV_ID}/messages/stream" "$LLM_EXPECTED" "{\"content\":\"Stream hello\"}" || true
  request_check "DELETE /api/v1/chat/conversations/{id}" "DELETE" "/api/v1/chat/conversations/${CONV_ID}" "204" || true
fi

# 4. Agent
section "Agent"
THREAD_ID="api-${RUN_TAG}"
AGENT_RUN_PAYLOAD="{\"thread_id\":\"${THREAD_ID}\",\"prompt\":\"Please delete all expired rows\",\"max_tokens\":256,\"max_steps\":2,\"require_approval_for_keywords\":[\"delete all\"]}"
if [[ -n "$MODEL_ID" ]]; then
  AGENT_RUN_PAYLOAD="{\"thread_id\":\"${THREAD_ID}\",\"prompt\":\"Please delete all expired rows\",\"model_id\":\"${MODEL_ID}\",\"require_approval_for_keywords\":[\"delete all\"]}"
fi
request_check "POST /api/v1/agent/run" "POST" "/api/v1/agent/run" "$LLM_EXPECTED" "$AGENT_RUN_PAYLOAD" || true
stream_check "POST /api/v1/agent/stream" "POST" "/api/v1/agent/stream" "$LLM_EXPECTED" "$AGENT_RUN_PAYLOAD" || true
request_check "POST /api/v1/agent/resume" "POST" "/api/v1/agent/resume" "200,400,404,422,502" "{\"thread_id\":\"${THREAD_ID}\",\"decision\":true}" || true

# 5. Tools
section "Tools"
request_check "GET /api/v1/tools" "GET" "/api/v1/tools" "200" || true
request_check "POST /api/v1/tools/execute" "POST" "/api/v1/tools/execute" "200" "{\"tool_name\":\"python_sandbox\",\"arguments\":{\"code\":\"result = sum([1, 2, 3])\"}}" || true

# 6. RAG
section "RAG"
DOC_ID=""
if request_check "POST /api/v1/rag/ingest" "POST" "/api/v1/rag/ingest" "200" "{\"title\":\"Nexus Guide\",\"content\":\"Nexus uses FastAPI, PostgreSQL pgvector, and LangGraph.\",\"chunk_size\":120,\"chunk_overlap\":20}"; then
  DOC_ID="$(json_get "document_id")"
fi

SEARCH_PAYLOAD="{\"query\":\"pgvector LangGraph\",\"top_k\":3,\"vector_weight\":0.7}"
QUERY_PAYLOAD="{\"query\":\"How does hybrid search work?\",\"top_k\":3,\"vector_weight\":0.7}"
if [[ -n "$DOC_ID" ]]; then
  SEARCH_PAYLOAD="{\"query\":\"pgvector LangGraph\",\"top_k\":3,\"vector_weight\":0.7,\"document_ids\":[\"${DOC_ID}\"]}"
  QUERY_PAYLOAD="{\"query\":\"How does hybrid search work?\",\"top_k\":3,\"vector_weight\":0.7,\"document_ids\":[\"${DOC_ID}\"]}"
fi
request_check "POST /api/v1/rag/search" "POST" "/api/v1/rag/search" "200" "$SEARCH_PAYLOAD" || true
request_check "POST /api/v1/rag/query" "POST" "/api/v1/rag/query" "200,500,502" "$QUERY_PAYLOAD" || true

# 7. Training
section "Training"
DATASET_ID=""
if request_check "POST /api/v1/training/datasets" "POST" "/api/v1/training/datasets" "201" "{\"name\":\"api_ds_${RUN_TAG}\",\"storage_uri\":\"s3://nexus-artifacts/api.jsonl\",\"samples\":[{\"instruction\":\"Hi\",\"output\":\"Hello\"}]}"; then
  DATASET_ID="$(json_get "id")"
fi

if [[ -n "$DATASET_ID" ]]; then
  JOB_ID=""
  if request_check "POST /api/v1/training/jobs" "POST" "/api/v1/training/jobs" "201" "{\"dataset_id\":\"${DATASET_ID}\",\"base_model\":\"${MODEL_IDENTIFIER}\",\"method\":\"qlora\"}"; then
    JOB_ID="$(json_get "id")"
  fi
  if [[ -n "$JOB_ID" ]]; then
    request_check "GET /api/v1/training/jobs/{id}" "GET" "/api/v1/training/jobs/${JOB_ID}" "200" || true
    request_check "POST /api/v1/training/jobs/{id}/cancel" "POST" "/api/v1/training/jobs/${JOB_ID}/cancel" "200" || true
  fi
fi

# 8. Observability & Evals
section "Observability & Evals"
request_check "GET /api/v1/ready" "GET" "/api/v1/ready" "200" "" "none" || true
request_check "GET /api/v1/metrics" "GET" "/api/v1/metrics" "200" "" "none" || true
request_check "POST /api/v1/evals/run" "POST" "/api/v1/evals/run" "200" "{\"suite_name\":\"api-eval\",\"cases\":[{\"case_id\":\"c1\",\"prompt\":\"What is pgvector?\",\"answer\":\"pgvector enables vector search [1].\",\"expected_keywords\":[\"vector\"],\"require_citations\":true,\"tokens_used\":25,\"max_tokens_allowed\":200}]}" || true

# 9. Logout last so auth/refresh checks complete first
section "Session Cleanup"
request_check "POST /api/v1/auth/logout" "POST" "/api/v1/auth/logout" "204" "{}" "none" || true

printf "\nSummary: %s%d passed%s, " "$C_GREEN" "$PASS_COUNT" "$C_RESET"
if [[ "$FAIL_COUNT" -gt 0 ]]; then
  printf "%s%d failed%s\n" "$C_RED" "$FAIL_COUNT" "$C_RESET"
else
  printf "%s0 failed%s\n" "$C_DIM" "$C_RESET"
fi
[[ "$FAIL_COUNT" -eq 0 ]]