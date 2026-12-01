---
name: configure-gitlab-ci
description: "Configures, extends, tests, troubleshoots, reviews, and releases the team's centralized GitLab CI templates for Python services, libraries, Prefect flows, and backend-plus-frontend plugins. Use when creating or editing .gitlab-ci.yml, selecting a template and pinned tag, configuring images and source paths, adding or overriding jobs, managing CI/CD secrets, diagnosing pipelines, or versioning central templates."
---

# Configure GitLab CI

Include the centralized template documented by the repository or supplied archive instead of copying its jobs into each project.

## Workflow

1. Classify the project as service, library, Prefect flow, or plugin.
2. Read [the template reference](references/templates.md).
3. Read [the variable reference](references/variables.md) before changing credentials, registries, deployment, or publishing.
4. Inspect the selected template contract from an accessible pinned source. If the source is unavailable, preserve the existing pin or use the documented archive snapshot and report that currency was not verified.
5. Keep project CI limited to include, project variables, and justified overrides or additional jobs.
6. Validate local YAML and variables. Validate inherited jobs, artifacts, and branch rules only when the resolved pipeline configuration is accessible.
7. Troubleshoot from available pipeline evidence. Do not claim a remote setting or job result was verified without access, and avoid triggering deployment unless explicitly authorized.

## Rules

- Never print CI variables or copy values into files, images, artifacts, logs, or command output.
- Store credentials at the documented group or project scope with Masked and, when required, Protected.
- Pass npm credentials to Docker builds as BuildKit secrets, not build arguments.
- Verify image variable names against the pinned template contract.
- Treat service-v*, library-v*, prefect-v*, and plugin-v* as independent release lines.

## Adjacent skills

Hand off when the skill is installed; otherwise apply this skill's own rules and continue: $containerize-python-apps (Dockerfile and Compose definitions), $manage-git-workflow (commits, tags, release notes, or merge requests).
