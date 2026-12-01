---
name: containerize-python-apps
description: "Containerizes, configures, hardens, tests, troubleshoots, and reviews Python applications using the team's Dockerfile, .dockerignore, Docker Compose, Portainer, non-root runtime, uv, health-check, resource-limit, image-versioning, external-network, and secret-handling conventions. Use when adding or changing Docker builds, local containers, test or production Compose stacks, Portainer deployment files, health checks, image contents, or container runtime settings."
---

# Containerize Python Apps

Build a reproducible non-root image and keep local, test, and production runtime concerns explicit. Take the Dockerfile, .dockerignore, and Compose files from the team's Docker template repository, which holds the current versions.

## Workflow

1. Identify the application entrypoint, Python version, dependency extras, port, health contract, required files, runtime user, resources, registry, network, and secret injection.
2. Read [the container patterns](references/container-patterns.md) for the template source and per-file rules.
3. Take the required templates from the Docker template repository, then replace every placeholder or default that does not match the application.
4. Resolve the image name from the CI pipeline that builds it, not from a name invented here.
5. Build with the lock file frozen and without dev dependencies.
6. Inspect the build context and resulting image for secrets, unnecessary files, root execution, and mutable production tags.
7. When the application and container runtime are available, run the container and verify startup, health, shutdown, filesystem permissions, and resource behavior. Otherwise perform static validation and list the runtime checks not executed.
8. Keep deployment execution separate; do not deploy to Portainer or production unless explicitly authorized.

## Rules

- The Docker template repository is the only source of the templates. This skill ships no copies.
- When that repository is unreachable, report it and limit changes to what the project already contains. Do not reconstruct the templates from memory.
- The image a Compose file references is the image the CI pipeline builds: same registry path, same name. Compose consumes that image, it does not define a new one.
- Keep the image name in one place, the CI variable, and reference it from Compose instead of hardcoding a second spelling.
- Production Compose requires an immutable tag; never let it fall back to a mutable one.

## Adjacent skills

Hand off when the skill is installed; otherwise apply this skill's own rules and continue: $secure-applications (secrets and container hardening), $build-fastapi-services (the HTTP service itself), $configure-gitlab-ci (the pipeline that builds and names the image).
