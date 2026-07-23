# API test-data

`ApiTests.csv` is the scenario source for the API suite (GraphQL-first, some
REST). Fill in rows; I turn each automatable row into a test.

| Column | What to put |
| --- | --- |
| TC_ID | Unique id, e.g. `TC-API-08` |
| Module | Article, Auth, Search, Category, … |
| Test Case Title | One line describing the check |
| Priority | High / Medium / Low |
| Automatable | Yes / No (only `Yes` rows become scripts) |
| Test Type | Positive / Negative / Performance |
| API Type | GraphQL or REST |
| Operation | The call, e.g. `mobileStoryById_v1(id)` or `POST /login` |
| Auth Required | Yes / No (Yes needs the login endpoint set in `.env`) |
| Request Variables/Body | JSON, e.g. `{"id": 20544794}` — double the quotes inside CSV |
| Expected Status | `200`, `4xx`, … |
| Expected Result | The pass condition: fields present, schema, error, timing |
| Actual Result / Status | Leave blank — filled on run |

Notes: for GraphQL, `Operation` is the resolver name and `Expected Status` is the
HTTP transport code (GraphQL usually answers 200 even for a logical miss — put
that behaviour in Expected Result). Discover more resolvers by introspecting
`https://patrika-be-develop.go-vip.net/graphql`. Auth rows stay skipped until the
login endpoint is configured.
