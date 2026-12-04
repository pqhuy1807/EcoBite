# Goal Contract — AI-2 Scoring & Search (Gemini Live)

> Linked feature: [spec.md](./spec.md). This goal completes only the EC5-02/EC5-03
> scoring, justification, and semantic-search service behavior requested for this task.

## 1. Outcome

- **One-sentence goal**: We will complete the AI-2 recommendation and semantic-search backend for EcoBite consumers so that safe dishes are ranked and explained with Gemini when available and deterministic fallback otherwise.
- **Work type**: feature
- **Owner / decision maker**: EcoBite product owner
- **Date opened**: 2026-12-04
- **Linked artifacts**: `specs/006-ai-smart-recommendation-search/spec.md`, EC5-02, EC5-03

## 2. Why now

- **User problem**: Recommendations currently use deterministic scoring but have no production Gemini adapter/cache, and semantic-search logic remains in the router.
- **Business / technical value**: Provide usable Vietnamese discovery while keeping allergen filtering mandatory and serving requests through provider outages.
- **Cost of not doing it**: AI-2 remains incomplete; semantic search can apply allergen rules after SQL retrieval instead of as a hard query boundary.

## 3. Scope

### In scope

- [X] Preserve the in-progress `config.py` and `docker-compose.yml` edits; validate their Python/YAML syntax and complete the two safe environment templates.
- [X] Add an async Google GenAI adapter, bounded recommendation-call timeout, normalized preference/dish Redis justification cache, and deterministic fallback.
- [X] Move semantic intent extraction, Vietnamese regex/keyword fallback, filtering, scoring, and response construction into `RecommendationService`.
- [X] Keep existing personalized item DTOs and return semantic `{items, total, extracted_filters, is_fallback}`.
- [X] Enforce allergens in SQL for both personalized recommendations and semantic search, including query-stated exclusions and composite seafood exclusions.
- [X] Add focused tests and run the offline AI-2 evaluation harness.

### Out of scope (explicit)

- Reworking consumer preference CRUD or other API domains.
- Changing frontend behavior or the existing personalized `items[]` item schema.
- Adding dependencies or changing database schema/migrations.
- Printing or adding real credentials; `.env` files remain untouched.

### Parking lot (deferred, not lost)

- Revise older spec examples that use `recommendations`/`results` instead of the implemented `items` contract — deferred because this task preserves the current backend/frontend DTO.
- Run a real Gemini network smoke test — deferred unless a valid configured key is already available; mocked async success and offline evaluation remain required.

## 4. Constraints

- **Architecture**: Router -> Service -> Repository; SQL allergen exclusion stays in `recommendation_repo.py`.
- **Security**: Never log or commit API keys; blank/placeholder keys trigger fallback.
- **Data integrity**: SQL `WHERE NOT EXISTS` allergen filters apply before scoring or Gemini prompts for both search flows.
- **Compatibility**: Existing `DishRecommendationItem` and personalized response remain unchanged; semantic response adds `is_fallback` and preserves `items`, `total`, and `extracted_filters`.
- **Performance**: Every Gemini recommendation/intent call is bounded by `GEMINI_RECOMMENDATION_TIMEOUT_SECONDS` (default 2.0 seconds); fallback is deterministic.
- **Dependencies**: Reuse the pinned `google-genai` and `redis` packages; no new dependencies.

## 5. Acceptance criteria

| ID | Criterion (observable) | Evidence (command / file / test) | Status |
| --- | --- | --- | --- |
| AC-1 | Both `.env.example` templates contain blank `GEMINI_API_KEY` and `GEMINI_RECOMMENDATION_TIMEOUT_SECONDS=2.0`, without changing any real `.env`; current config and compose edits parse successfully. | Template assertions, Python compile/config validation, and `docker compose config --quiet` | PASS |
| AC-2 | Async Gemini justification uses configured model/key and the configured timeout; successful structured output is returned, Redis hits skip duplicate Gemini calls, and missing/placeholder key or provider timeout/error returns deterministic fallback. Redis errors bypass cache without crashing; unconfigured Gemini skips Redis I/O. | Focused recommendation-service tests with fake async SDK and Redis; timeout/cache/error cases pass | PASS |
| AC-3 | Semantic search is invoked through the service; live structured extraction and Vietnamese fallback map query budget/categories/dietary/keywords/exclusions to filters, with `is_fallback=True` on missing key/error/timeout. | Focused service and endpoint contract tests pass | PASS |
| AC-4 | No dish containing a consumer- or query-excluded allergen appears in either endpoint, with `"hải sản"` excluding `CRUSTACEANS`, `MOLLUSCS`, and `FISH`; SQL `NOT EXISTS` runs before both Gemini and regex-fallback result construction. | `backend/tests/test_allergen_invariant.py` and SQL exclusion assertions pass | PASS |
| AC-5 | `GET /recommendations/personalized` keeps `items[]` compatible with `DishRecommendationItem`; `POST /dishes/search-semantic` keeps its `{query, lat, lng, radius_km}` request and returns `{items[], extracted_filters, is_fallback}` (plus compatible metadata). | `backend/tests/integration/test_api_recommendations.py` passes | PASS |
| AC-6 | AI-2 focused test coverage is at least 80%, the complete backend test suite passes, and the offline evaluation runner exits successfully while reporting its KPI metrics. | Focused tests: 39 passed, 90.30% combined coverage; full suite: 479 passed; offline evaluator: all KPIs pass | PASS |

## 6. Verification plan

| Layer | Command | Expected result |
| --- | --- | --- |
| Focused tests & coverage | `pytest --cov=app.services.recommendation_service --cov=app.repositories.recommendation_repo --cov-report=term-missing --cov-fail-under=80 tests/test_allergen_invariant.py tests/unit/test_recommendation_service.py tests/unit/test_recommendation_repo.py tests/integration/test_api_recommendations.py` | exit 0; measured coverage >= 80% |
| Backend tests | `pytest tests/ -v` | all pass |
| Offline evaluator | `python ..\ml\eval\eval_ai2_recommendation.py` (from `backend\`) | exit 0 and all five KPI metrics reported |
| Backend quality | `ruff check app/ tests/`; `ruff format --check app/ tests/`; `mypy app/` | exit 0 |
| Environment syntax | Python compile/config checks; `docker compose config` if Docker CLI is available | no syntax/config errors |

## 7. Milestones

| Milestone | Outcome | Files | Checks | Depends on | Rollback |
| --- | --- | --- | --- | --- | --- |
| M1 | Establish behavioral tests for Redis/Gemini/fallback, semantic extraction, API response shape, and SQL allergen invariant | `backend/tests/` | Focused tests demonstrate missing behavior | — | Revert only newly added test changes |
| M2 | Implement config templates, adapter/cache, semantic service, router delegation, and SQL-safe query exclusions | `backend/app/`, `.env.example`, `backend/.env.example` | Focused tests, coverage, lint/types | M1 | Revert only task-owned implementation hunks; retain pre-existing user edits |
| M3 | Verify full backend and KPI harness; update contract evidence | `specs/006-ai-smart-recommendation-search/goal.md` | Full tests, quality checks, evaluator | M2 | No data migrations or destructive operations |

## 8. Risks

| Risk | Likelihood | Impact | Mitigation | Trigger to escalate |
| --- | --- | --- | --- | --- |
| Gemini SDK async/config API differs from adapter assumptions | medium | medium | Verify against installed pinned SDK and test adapter with injected fake | SDK mismatch remains after two targeted attempts |
| Redis unavailable in local tests/runtime | medium | low | Cache failures are logged and bypassed; Gemini/fallback path remains functional | Cache failure affects response correctness |
| Existing older spec text conflicts with current endpoint schemas | high | medium | Preserve tested current DTOs and the explicit request contract; avoid unrelated spec rewrites | Existing FE expects incompatible response keys |

## 9. Stop conditions

- [ ] Conflicting requirements or allergen guardrail violation.
- [ ] Destructive/irreversible action without approval.
- [ ] A real Gemini credential is required to proceed.
- [ ] Same failure after 2 fix attempts.
- [ ] Scope cannot be verified in this goal.

## 10. Decision log

| Date | Decision | Alternatives considered | Rationale | Approved by |
| --- | --- | --- | --- | --- |
| 2026-12-04 | Keep the current `items` response DTOs; add `is_fallback` to semantic search. | Replace keys with older spec examples (`recommendations`/`results`). | User explicitly requires preserving current BE/FE contract and names the semantic fallback boolean. | User request |
| 2026-12-04 | Preserve existing uncommitted `config.py` and compose edits. | Reset/recreate those files. | Worktree already contains user-owned changes; edits must not be discarded. | Repository instruction |

## 11. Completion

- **Status**: `DONE`
- **AC evidence**: AC-1 through AC-6 passed. `ruff check app/ tests/`, `ruff format --check app/ tests/`, `mypy app/`, full backend tests, focused AI-2 coverage tests, offline evaluator, and `docker compose config --quiet` passed. `git diff --check` passes.
- **Deviations**: A live Gemini network smoke test was not run because no valid key was supplied; provider behavior was verified with async test doubles and the evaluator used offline fallback. `pre-commit run --all-files` auto-fixed whitespace in unrelated files and returned nonzero; those hook-only edits were reversed. Run pre-commit only on task-owned files for the final scoped check.
- **Follow-ups**: Run a real Gemini smoke test only if credentials are configured. Offline evaluation metrics: allergen leakage 0.00%; NDCG@3 0.9928 (target >=0.85); semantic intent 91.67% (target >=90%); faithfulness 100%; hallucinated numbers 0%; P95 150.1 ms (<2.5 s); fallback P95 0 ms (<300 ms).
