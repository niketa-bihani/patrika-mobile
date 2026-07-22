# Patrika API Layer

The third automation layer, alongside mobile (`../`) and web (`../patrika-web/`).
Async, built on **Playwright's APIRequestContext**, **GraphQL-first** (single
article fetches), with a JWT login (access + refresh token) in front.

It reads the **same root `.env`** as the other layers, via the shared
`config/` package.

```
patrika-api/
├── client/
│   ├── api_client.py   # async wrapper: get/post/graphql, timing, 401->refresh->retry
│   └── auth.py         # JWTAuth: login, refresh, Authorization header
├── queries/
│   └── articles.py     # GraphQL documents  ⚠️ placeholder fields — see below
├── schemas/
│   └── article.py      # expected response shapes  ⚠️ placeholder — see below
├── utils/
│   └── validation.py   # dependency-free schema/type validator
├── tests/
│   ├── test_scaffolding.py       # no network — validates the helpers themselves
│   ├── test_auth.py              # login, token shape, refresh, rejection
│   └── test_articles_graphql.py  # status, schema, contract, negative, perf
├── conftest.py         # async fixtures + skip-until-configured guards
└── pytest.ini          # async config + markers
```

## Design in one paragraph

One request context and **one login** are created per session and shared — a JWT
is expensive to mint and cheap to reuse. `ApiClient` attaches the token to every
call; on a `401` it asks `JWTAuth` to refresh (falling back to a full re-login if
there is no refresh token) and retries once. Every call is timed, so the
response-time budget is asserted from `result.elapsed_ms` rather than a stopwatch
in each test. Where tokens sit in the login JSON is **not hardcoded**:
`API_TOKEN_FIELD` / `API_REFRESH_FIELD` are dotted paths (`accessToken`,
`data.tokens.access`, …).

## Skip-until-configured

With no endpoints in `.env`, every test that needs the network **skips** with a
clear reason — the layer sits in the repo green, waiting for the spec. Only
`test_scaffolding.py` runs (and passes) with no configuration.

## Running

```powershell
cd patrika-api
..\.venv\Scripts\python.exe -m pytest                 # whole API suite
..\.venv\Scripts\python.exe -m pytest -m "not perf"   # skip the timing test
..\.venv\Scripts\python.exe -m pytest tests\test_scaffolding.py   # offline only
```

## Going live — what to fill in

1. **Endpoints & credentials** in the root `.env`:
   `API_GRAPHQL_URL`, `API_LOGIN_URL`, `API_REFRESH_URL`, `API_BASE_URL`,
   `API_USERNAME`, `API_PASSWORD`, and a real `API_SAMPLE_ARTICLE_ID`.
2. **Login field mapping**, if the API differs from the defaults:
   `API_USER_FIELD` (email / username / mobile), `API_PASSWORD_FIELD`,
   `API_TOKEN_FIELD`, `API_REFRESH_FIELD`, `API_REFRESH_REQUEST_FIELD`.
3. **The real GraphQL query** in [`queries/articles.py`](queries/articles.py) —
   the operation name, the argument (`id` vs `slug`, `ID!` vs `String!`), and the
   selected fields are placeholders.
4. **The real response shape** in [`schemas/article.py`](schemas/article.py) —
   keep it in step with the fields the query selects. Mark nullable fields with
   `Optional(...)`.

Nothing in the test bodies hardcodes field names, so steps 3–4 are edits to those
two files only.

## Notes

- REST endpoints can be exercised with `api.get()` / `api.post()`; the client is
  not GraphQL-only. Per the brief, REST performance is primarily validated
  in-app, with GraphQL the focus here.
- The four requested focus areas map to markers: `schema`, `contract`,
  `negative`, `perf` (plus `auth`, `graphql`, `smoke`, `regression`).
