---
name: build-fastapi-services
description: "Builds, extends, migrates, tests, and reviews production FastAPI services using the team's Python 3.12+, uv, Pydantic, Vaulty AppRole, Toolbox, RFC 9457, request-context, RBAC, health-check, lifespan, Docker, and GitLab CI patterns. Use for new FastAPI services, endpoint and dependency work, configuration, auth, error handling, template adaptation, service tests, and FastAPI architecture changes."
---

# Build FastAPI Services

Adapt the internal template instead of rebuilding shared infrastructure. Preserve repository-specific versions and public contracts.

## Workflow

1. Define the service contract, dependencies, authentication boundary, resource lifecycle, and deployment target.
2. Read [the architecture reference](references/architecture.md).
3. For a new service or broad migration, read [the adaptation checklist](references/adaptation-checklist.md).
4. Reuse Toolbox and Vaulty for infrastructure concerns.
5. Implement typed schemas, routers, dependencies, configuration, errors, liveness, readiness, and tests.
6. Run the repository's Ruff, mypy, pytest, and relevant API/security checks.
7. Review the final service for public endpoints, resource leaks, blocking I/O, secret exposure, and deployment drift.

## Rules

- Build the app through a testable factory and manage shared resources in lifespan.
- Model configuration with Pydantic and obtain secrets lazily through Vaulty AppRole.
- Put typed authorization dependencies next to protected endpoints.
- Return typed schemas and RFC 9457 problem details without raw validation input or server exceptions.
- Keep liveness independent of external systems and readiness cheap and meaningful.
- Propagate request IDs and use module loggers instead of print.

## Adjacent skills

Hand off when the skill is installed; otherwise apply this skill's own rules and continue: $secure-applications (auth or secret work), $instrument-observability (telemetry), $containerize-python-apps (Docker and Compose), $configure-gitlab-ci (pipelines).
