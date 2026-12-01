---
name: build-prefect-flows
description: "Builds, extends, tests, deploys, and reviews Prefect 3 flows using the team's Python 3.12+, uv, task caching, retries, run logging, Variables, Docker, test/prod deployment YAML, and GitLab CI conventions. Use for new scheduled pipelines, ETL flows, Prefect tasks, stateful runs, schedules, backfills, deployments, template adaptation, and Prefect production-readiness work."
---

# Build Prefect Flows

Use Prefect for new DAGs and make side effects explicit, observable, idempotent, and retry-safe.

## Workflow

1. Define inputs, outputs, schedule, state, side effects, idempotency, concurrency, backfill, and retry behavior.
2. Read [the Prefect patterns](references/prefect-patterns.md).
3. For deployment work, also read [the deployment reference](references/deployment.md).
4. Implement typed flow and task boundaries, state handling, logging, cache policy, and tests.
5. Adapt every template placeholder: metadata, names, image, entrypoint, work pool, network, API URL, and schedule.
6. Run locally twice when state comparison is involved, then run lint, type, and test checks.
7. Validate deployment files locally. Verify remote test or production state only when access exists, and do not apply production changes unless explicitly authorized.

## Rules

- Use @flow as the orchestration entry point and @task for meaningful observable work units.
- Use get_run_logger() inside flows and tasks.
- Disable caching for side-effecting or freshness-sensitive tasks; configure valid caching for pure expensive work.
- Make retries safe before enabling them.
- Use Variables for small state such as cursors, not large datasets or secrets.
- Use immutable production image versions and define a rollback path; test it only when a safe environment is available.

## Adjacent skills

Hand off when the skill is installed; otherwise apply this skill's own rules and continue: $develop-ml-systems (ML/data behavior), $develop-python (code conventions), $containerize-python-apps (runtime images and Compose), $configure-gitlab-ci (pipelines).
