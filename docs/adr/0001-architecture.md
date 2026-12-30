# ADR 0001 — Module boundaries, dependency rules, W0 baseline

Status: accepted (W0).

## Context

ScamStop is a fraud intelligence and prevention platform. W0 fixes the module
boundaries before any feature code is written so the Risk Core never gains
privileges it does not need.

## Modules and allowed dependencies

| Module | Responsibility | May import | Must not import |
|---|---|---|---|
| `app.domain` | DecisionRecord, reason codes, lifecycle transitions | stdlib, pydantic | FastAPI, DB, Redis, HTTP |
| `app.security` | HMAC identifiers, keyring parsing | stdlib | FastAPI, DB, HTTP |
| `app.core` | settings, logging, error envelope, readiness probes | stdlib, FastAPI, DB drivers | `app.api`, `app.domain` |
| `app.db` | SQLAlchemy models and session plumbing | SQLAlchemy | FastAPI |
| `app.main` | app factory, middleware, health/readiness | all of the above | — |
| `tests` | unit and integration tests | any public module | private helpers |

Dependency direction is one-way: `main -> core/db`, `core -> readiness drivers`,
`domain/security` depend on nothing internal. A future `Risk Core` lives in its
own module and gets read-only feature access only; it never imports `app.db`
write paths or any shell/HTTP execution helper.

## Trust boundaries

1. Client (untrusted) -> API edge: TLS, request limits, auth.
2. API -> quarantine storage: uploads written untouched, never parsed in API process.
3. Quarantine -> analyzer workers: isolated, no DB credentials, egress via proxy.
4. API/Risk Core -> data stores: separate pseudonymous indicator store and
   encrypted evidence/PII store.
5. Operations -> admin dashboard: MFA, RBAC, four-eyes on evidence export.

## Consequences

- W0 implements only shared contracts + health/readiness + initial schema.
- Product endpoints (`/api/v1/checks`, device auth) are added in W1–2 against
  the generated OpenAPI contract; no placeholder routes are created.
