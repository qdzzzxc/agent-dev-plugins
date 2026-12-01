---
name: secure-applications
description: "Designs, implements, hardens, tests, and reviews application security with emphasis on secrets, HashiCorp Vault and Vaulty, authentication, API keys, RBAC, FastAPI error handling, CI/CD credentials, Docker, logging, external input, and data exposure. Use when building or changing auth, authorization, secret handling, public endpoints, deployment configuration, CI variables, containers, security tests, or other security-sensitive application behavior."
---

# Secure Applications

Build secure defaults within the authorized repository scope. Do not access real secret material to prove a control.

## Safety boundary

- Do not read .env, .env.*, private keys, certificates, or SSH directories. Use examples, schemas, and references.
- Do not make network requests, execute untrusted artifacts, push, or deploy unless the user explicitly requests and authorizes it.
- Never reproduce a credential. Identify its location and type, remove it safely, and recommend rotation.

## Workflow

1. Identify protected assets, trust boundaries, identities, attacker-controlled inputs, sensitive sinks, and deployment context.
2. Read [the security baseline](references/security-baseline.md).
3. Choose deny-by-default authentication, authorization, secret, error, logging, and deployment controls.
4. Implement the control close to the protected operation and avoid parallel custom infrastructure when Vaulty or Toolbox already provides it.
5. Add positive and negative tests for missing, invalid, unauthorized, malformed, and failure cases.
6. Inspect every locally available response, log, trace, metric, image, CI output, and artifact for sensitive data. List inaccessible surfaces as unverified.

## Audit mode

When asked to review security, report only plausible attack paths or explicit control violations. Include severity, file and line, preconditions, impact, minimal remediation, and a verification test. Separate exploitable defects from defense-in-depth and policy findings.

## Adjacent skills

Hand off when the skill is installed; otherwise apply this skill's own rules and continue: $configure-gitlab-ci (CI variables and credentials), $containerize-python-apps (container hardening), $build-fastapi-services (auth dependencies and error handling).
