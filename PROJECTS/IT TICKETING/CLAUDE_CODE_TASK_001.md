# TASK-001: Initialize the secure Django + PostgreSQL Docker foundation

**Project:** NEXUS Helpdesk  
**Task type:** First implementation task  
**Scope:** Local development scaffold only  
**Production deployment:** Explicitly out of scope

## Objective

Create the initial, runnable development foundation for NEXUS Helpdesk. This task is limited to project scaffolding, secure configuration defaults, PostgreSQL connectivity, health checks, and documentation. Do not implement the full ticket workflow or deploy anything to the hospital server yet.

Before starting, read `NEXUS_HELPDESK_TECHNICAL_SPEC.md` completely. That document is the product source of truth.

## Before changing files

1. Inspect the current repository and report its existing structure, files, and Git status.
2. If the repository already contains work, preserve it. Do not overwrite, delete, reset, or reformat unrelated files.
3. Do not connect to the hospital production server, inspect its data, or change existing Docker containers, volumes, networks, n8n workflows, firewall rules, or router configuration.
4. Use dummy local development configuration only. Never request or write real Telegram tokens, hospital credentials, or production secrets.

## Implement

1. Create a Django project using a currently supported stable Django release and a compatible supported Python version. Pin all dependency versions. Explain the versions selected and why they are compatible.
2. Use Django templates as the rendering foundation. Prepare the project so HTMX can be introduced without requiring a separate SPA build system.
3. Create the initial app/module structure:
   - `accounts` — define a custom user model now, before the first migration.
   - `organizations` — placeholder app for departments, locations, queues, and the service catalog.
   - `tickets` — placeholder app for ticket workflow.
   - `notifications` — placeholder app for the future transactional outbox and dispatcher.
   - `audit` — placeholder app for audit events.
4. Configure PostgreSQL through environment-based settings. Do not hardcode credentials in source code.
5. Add a `compose.yaml` for local development with at least:
   - Django web service.
   - PostgreSQL service with a persistent named volume.
   - PostgreSQL health check.
   - Application health check or documented readiness check.
   - A private Compose network.
   - No published PostgreSQL port.
6. For local development only, expose the web service on loopback (for example, `127.0.0.1:8000`) rather than binding it to all host interfaces by default.
7. Build a Docker image that runs the application as a non-root user where practical.
8. Add `.env.example` containing only safe placeholder values. Add `.env`, local secret files, database files, caches, and generated artifacts to `.gitignore`.
9. Add two simple endpoints:
   - `/healthz/` — returns a simple healthy response without exposing internals.
   - `/readyz/` — verifies that the application can reach PostgreSQL and returns a safe readiness response.
10. Add initial automated tests for both health endpoints and for the custom user model configuration.
11. Add a `README.md` with prerequisites, local startup commands, migration commands, test commands, how to create a development superuser, and how to stop the stack safely.
12. Add a short `ARCHITECTURE_NOTES.md` documenting the scaffold and explicit non-goals of Task 001.

## Security and engineering constraints

- Do not use Django `runserver` as the production server. It may be used for local development only if the development Compose setup deliberately uses it; document that it is not production-ready. Prefer a production-capable app server configuration and separate development command if reasonable.
- `DEBUG` must be environment-controlled and default to a safe value outside local development.
- Configure explicit `ALLOWED_HOSTS`; do not use an unrestricted wildcard as a shortcut.
- Read `SECRET_KEY` from environment or a mounted secret file. Fail safely if a production secret is missing. A clearly marked local-only development fallback is acceptable only in the development configuration.
- Keep CSRF middleware enabled.
- Do not commit `.env` or any secret values.
- Do not expose PostgreSQL to the LAN.
- Do not add the Docker socket mount.
- Do not use floating `latest` image tags.
- Add dependency and image version pinning and document how to update them.
- Do not add file uploads, patient-data fields, external analytics, or third-party frontend CDNs.
- Do not include live Telegram or ntfy integrations in this task.
- Do not alter the existing n8n deployment.

## Acceptance criteria

Task 001 is complete only when:

1. A developer can clone the repository, copy `.env.example` to `.env`, and follow the README to start the local stack.
2. Django starts and can connect to PostgreSQL.
3. Database migrations run successfully, including the custom user model's initial migration.
4. `/healthz/` returns a successful response.
5. `/readyz/` returns success when PostgreSQL is available and a safe failure response when it is unavailable.
6. Automated tests pass.
7. `docker compose config` validates the Compose configuration.
8. PostgreSQL has no host-published port.
9. Git does not contain secrets or local data files.
10. The README clearly states that this is a development scaffold and is not approved for production deployment.

## Required final response from Claude Code

When finished, report:

- Files created or changed.
- Architecture and dependency versions selected.
- Commands run and their results.
- Test results.
- Any known issues or deviations from the specification.
- Exact commands the developer should run locally to verify the result.
- A suggested, narrowly scoped TASK-002 for review before implementation.

Do not claim that the application is production-ready or compliant with hospital requirements.
