from pydantic import BaseModel, Field


class EvalCaseInput(BaseModel):
    case_id: str = Field(min_length=1, max_length=128)
    prompt: str = Field(min_length=1)
    answer: str = Field(min_length=1)
    expected_keywords: list[str] = Field(default_factory=list)
    context_snippets: list[str] = Field(default_factory=list)
    require_citations: bool = False
    max_tokens_allowed: int = Field(default=4096, ge=1)
    tokens_used: int = Field(default=0, ge=0)


class EvalCaseResult(BaseModel):
    case_id: str
    passed: bool
    keyword_coverage: float
    citation_present: bool
    within_token_budget: bool
    reasons: list[str]


class EvalRunRequest(BaseModel):
    suite_name: str = Field(min_length=1, max_length=128)
    cases: list[EvalCaseInput] = Field(min_length=1, max_length=100)


class EvalRunResponse(BaseModel):
    suite_name: str
    total_cases: int
    passed_cases: int
    pass_rate: float
    results: list[EvalCaseResult]
