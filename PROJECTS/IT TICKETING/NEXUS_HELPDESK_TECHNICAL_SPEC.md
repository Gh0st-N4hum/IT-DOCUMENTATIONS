# NEXUS Helpdesk — Technical Specification

**Document status:** Draft v0.1  
**Prepared:** 7 December 2026  
**Product type:** Self-hosted, LAN-first hospital service desk and request-management platform  
**Working name:** NEXUS Helpdesk (name can change)

> This document is the initial source of truth for product scope, architecture, security requirements, and implementation direction. Treat it as a living specification. Do not deploy to the hospital production network until the hospital's authorized IT/security/privacy stakeholders review and approve the design.

---

## 1. Project overview

NEXUS Helpdesk will be an internal web application hosted on the organization's existing Ubuntu Docker server. Employees will access it through a browser over the office LAN to submit and track operational incidents and service requests. Authorized service teams will triage, assign, update, and resolve requests through a staff dashboard.

The system is **hospital-wide**, not IT-only. It must support multiple service queues and teams. IT Support is one queue among others. The initial service catalog should be configurable so the organization can adjust departments, categories, services, locations, and routing rules without redesigning the application.

The application and its database remain on the internal network. Notification integrations may make outbound connections to Telegram and the self-hosted ntfy service. The system must not require inbound public Internet access.

### 1.1 Confirmed product decisions

| Decision | Agreed direction |
|---|---|
| Scope | All hospital departments / operational service areas |
| Submitters | All employees may submit requests |
| Ticket management | Restricted to authorized service agents, queue managers, and system administrators |
| Notifications | Telegram and Windows PC notifications |
| Hosting | Existing Ubuntu Docker host |
| Access | Internal LAN through a browser |
| Automation | Reuse the existing n8n installation where practical; do not replace or overwrite it |
| Initial UI | Responsive, accessible web interface; desktop-first but usable on phones |

### 1.2 Product goals

1. Provide one consistent place for staff to submit operational problems and service requests.
2. Route requests to the correct service team instead of creating one unmanageable IT-only inbox.
3. Give service teams a shared queue, ownership, status, and resolution history.
4. Notify the appropriate operations/IT recipients through Telegram and Windows desktop notifications.
5. Preserve a searchable history for accountability, recurring-issue analysis, and reporting.
6. Run reliably on the existing Ubuntu/Docker infrastructure with recoverable backups.
7. Keep the system maintainable by the internal IT team.

### 1.3 Non-goals and safety boundary

NEXUS is an **operational service desk**, not a clinical information system, emergency dispatch system, patient-safety reporting system, incident-command platform, or replacement for existing hospital escalation procedures.

The following must not be reported or managed through NEXUS:

- Medical emergencies or situations requiring immediate clinical action.
- Patient adverse events, clinical deterioration, medication errors, or patient-safety incidents that must follow an approved clinical reporting process.
- Patient-identifiable information, medical records, diagnoses, treatment details, PhilHealth information, or patient images.
- Staff passwords, access tokens, private keys, or other credentials.

The submission form must display a clear warning: **Do not include patient names, patient identifiers, medical details, passwords, or other sensitive information. For urgent clinical or patient-safety matters, use the hospital's approved emergency/escalation/reporting procedure.**

Do not assume that a warning alone guarantees privacy compliance. Use access control, data minimization, training, retention rules, and organizational review. If the organization later needs patient-related incident reporting, that must be treated as a separate project with its own approved governance and controls.

---

## 2. Users, roles, and permissions

All employees should be able to submit requests, but not everyone should be able to view or manage every ticket.

### 2.1 Roles

| Role | Permissions |
|---|---|
| Requester | Create tickets; view their own tickets; add replies to their own tickets; see status and resolution notes intended for the requester |
| Service Agent | View tickets in assigned service queues; take ownership; update status; add internal notes; add requester-visible replies; resolve assigned tickets |
| Queue Manager | All Service Agent permissions for managed queues; assign/reassign tickets; manage queue workload; view queue reports; manage queue-specific service catalog entries if authorized |
| System Administrator | Manage users, roles, queues, service catalog, locations, system settings, and global access; view system audit events |
| Auditor / Read-only (optional) | Read-only access to specifically authorized queues and reports; no ticket modification |

### 2.2 Identity and account provisioning

- Authentication is required. Do not permit anonymous ticket creation in the initial release.
- All employees may be eligible requesters, but accounts should be provisioned by an authorized administrator or through an approved onboarding process.
- Do not assume an Active Directory, LDAP, SSO, or HR identity integration exists. Keep the authentication design extensible so one can be added after the organization's identity infrastructure is confirmed.
- Use Django's authentication framework and a custom user model from the beginning.
- Enforce least privilege and server-side authorization for every ticket, comment, queue, and administrative action.
- Do not rely on hiding buttons in the browser as an authorization control.

### 2.3 Access rules

- A requester may view only tickets they submitted unless a documented organizational policy grants additional access.
- An agent may view tickets only in queues to which they are assigned.
- Queue managers may manage their own queues, not all system settings.
- Only system administrators may manage global users, roles, and system configuration.
- Internal notes must never be visible to requesters.
- Every privilege change must be recorded in an audit log.

---

## 3. Service catalog and ticket model

### 3.1 Initial service queues

These are suggested seed queues only. Confirm the actual service owners and department names with hospital management before production deployment.

- IT Support
- Facilities and Maintenance
- Biomedical Engineering / Equipment Maintenance (non-clinical maintenance coordination only)
- Housekeeping and Environmental Services
- Materials Management / Supplies / Logistics
- General Administration
- Security and General Services
- Other / Needs Triage

A queue is a service team responsible for handling a type of operational request. A hospital department and a service queue are different concepts: a requester belongs to a department, while a ticket is routed to a service team.

### 3.2 Initial request categories

The catalog should be configurable. Example categories include:

- IT: workstation, printer, network, account/access, application, telephone, peripheral, shared folder, other.
- Facilities: electrical, plumbing, air-conditioning, building repair, furniture, other.
- Biomedical equipment: equipment maintenance coordination, inspection request, non-urgent technical service request.
- Housekeeping: cleaning request, waste-area concern, sanitation support, other.
- Materials / Logistics: stock request, delivery coordination, supply issue, other.
- Administration: document/process support, general administrative request, other.
- Security / General Services: access/facility concern, non-emergency security service request, other.

Do not present these examples as a substitute for approved clinical escalation workflows.

### 3.3 Ticket fields

Minimum fields for a ticket:

| Field | Required | Notes |
|---|---:|---|
| Ticket number | System-generated | Example: `NEX-2026-000001`; unique and generated safely under concurrent submissions |
| Requester | Yes | Authenticated employee account |
| Requester department | Yes | From a managed department list |
| Location | Yes | From a managed list, with an optional controlled free-text detail if needed |
| Service queue | Yes | Selected from active service catalog; may be auto-suggested by category |
| Category / service | Yes | Configurable catalog entry |
| Subject | Yes | Short summary; validate length |
| Description | Yes | Explain the operational issue; show privacy warning |
| Requested priority | Optional | Requester may indicate urgency, but final priority is assigned/confirmed by an authorized agent |
| Operational priority | Yes | P1 Critical, P2 High, P3 Normal, P4 Low; governed by the service desk's operational policy |
| Status | Yes | Controlled workflow state |
| Assigned team | Yes | Queue/service team |
| Assigned agent | Optional | An individual owner when assigned |
| Created / updated timestamps | System-generated | Store timezone-aware timestamps in UTC; display local time in Asia/Manila |
| Resolution summary | Required to resolve | Requester-visible explanation of what was done, where appropriate |
| Resolved / closed timestamps | System-generated | Used for reporting and service metrics |

Do not add patient name, patient number, diagnosis, medical record number, room/bed patient details, or other patient-identifiable fields.

### 3.4 Ticket number generation

Use a database-safe sequence or equivalent transaction-safe mechanism. Do not generate ticket numbers by counting existing rows; concurrent requests could receive duplicates. Ticket IDs must not contain employee names, patient details, or other personal data.

### 3.5 Status lifecycle

Initial status model:

1. `NEW` — submitted and awaiting triage.
2. `TRIAGED` — category, queue, and priority checked.
3. `ASSIGNED` — assigned to a service agent or team member.
4. `IN_PROGRESS` — work has started.
5. `PENDING_REQUESTER` — waiting for information or action from the requester.
6. `RESOLVED` — service team has provided a resolution.
7. `CLOSED` — requester or authorized policy confirms closure, or the closure rule is met.
8. `CANCELLED` — duplicate, withdrawn, or invalid request with a recorded reason.

Transitions must be validated on the server. Do not allow arbitrary status changes. Reopening a resolved/closed ticket should be controlled and recorded.

### 3.6 Priority definitions

The following are operational service-desk priorities, not clinical acuity levels:

- **P1 — Critical:** Major operational service interruption affecting a critical non-clinical service or multiple areas. Follow the organization's operational escalation process in parallel.
- **P2 — High:** Significant service disruption or time-sensitive operational issue affecting a department.
- **P3 — Normal:** Standard request or issue with a workable alternative.
- **P4 — Low:** Minor issue, routine request, or improvement request.

The requester may suggest urgency, but an authorized agent should confirm the final priority. P1 must trigger a distinct notification and escalation policy once approved by the organization. Never let NEXUS replace immediate phone/radio escalation for emergencies.

---

## 4. Functional requirements

### 4.1 Employee portal

- Login and logout.
- Clear landing page with a prominent **Submit a Request** action.
- Responsive request form with department, location, service/category, subject, description, and optional requested priority.
- Privacy / emergency warning displayed before submission and near the description field.
- Confirmation page with generated ticket number.
- My Requests page with status, queue, creation date, and latest update.
- Ticket details page with requester-visible conversation and resolution information.
- Requester can add a follow-up message to their own ticket.
- Requester cannot see internal notes or tickets belonging to other employees.

### 4.2 Service team dashboard

- Queue-specific dashboard.
- Filters for status, priority, category, department, location, assigned agent, and date range.
- Ticket detail view with full history authorized for the current agent.
- Assign / reassign ticket and change queue where permitted.
- Change priority and status through validated transitions.
- Add internal notes and requester-visible replies as separate message types.
- Record resolution summary before moving to `RESOLVED`.
- Display ticket age and time since last update.
- Search by ticket number and subject. Avoid broad search indexes over sensitive free text unless approved.

### 4.3 Administration

- Manage users and roles.
- Manage departments, locations, queues, categories, and services.
- Assign agents and queue managers to queues.
- Enable / disable catalog entries without deleting historical ticket references.
- Configure notification recipients and operational priorities.
- View an audit log of privileged actions and ticket state changes.

### 4.4 Reporting (after MVP)

- Ticket count by queue, department, category, priority, and status.
- Open / overdue ticket list.
- Median and average first-response time and resolution time.
- Recurring issue and location trends.
- Export only to authorized users and avoid exporting unnecessary personal data.

### 4.5 Accessibility and usability

- Use semantic HTML labels and controls.
- Keyboard-accessible navigation and forms.
- Visible focus states and sufficient color contrast.
- Do not communicate priority or status using color alone; include text labels.
- Forms must show useful validation errors and preserve safe user input after validation failures.
- Avoid unnecessary animations and large client-side dependencies.

---

## 5. Notifications and automation

### 5.1 Required notification channels

1. **Telegram:** Send notifications to an authorized private IT/operations Telegram chat using a Telegram bot.
2. **Windows PC:** Use a self-hosted ntfy server and the ntfy Windows/browser client or an approved desktop subscription on the IT workstation.

Notification recipients should be configurable by service queue and priority. The initial configuration may send all new-ticket alerts to the central IT/operations recipient while queue ownership is being established, but the design must support routing to the appropriate service team later.

### 5.2 Data minimization in notifications

Telegram and desktop notifications must contain only the minimum operational metadata needed to prompt an authorized person to open the internal application. Example:

- New ticket received
- Ticket number
- Queue
- Operational priority
- Creation time
- Internal ticket URL

**Never send the full ticket description, free-text comments, attachments, patient information, credentials, or other sensitive details to Telegram or ntfy.** Ticket subjects can contain sensitive information too, so the safest initial notification should omit the subject and use a generic message.

### 5.3 Notification flow

Recommended flow:

1. Django validates the request and saves the ticket in PostgreSQL.
2. In the same database transaction, Django writes a notification event to a durable outbox table.
3. A background dispatcher reads pending outbox events and sends a minimal, authenticated HTTP payload to an n8n production webhook.
4. n8n branches the event to Telegram and the internal ntfy server.
5. The dispatcher records delivery/acknowledgement state and retries failures using bounded exponential backoff.
6. The ticket remains saved and usable even when n8n, Telegram, ntfy, or the Internet is unavailable.

Do not make notification delivery a prerequisite for successful ticket creation. Do not make the browser wait for Telegram or ntfy to respond.

### 5.4 Reliability requirements

- Use a transactional outbox pattern; do not send notifications before the ticket transaction commits.
- Each event must have a unique event ID / idempotency key.
- Use HTTP timeouts and bounded retries with backoff.
- Avoid duplicate alerts where possible; the n8n workflow should be idempotent for the event ID.
- Record attempts, timestamps, and sanitized error codes. Do not store secrets in logs.
- Provide a way for an administrator to inspect failed notifications and retry them.
- If notification services are down, ticket submission must still succeed.

### 5.5 Integration security

- Secure the n8n webhook with header authentication or an equivalent shared-secret mechanism; restrict network access to the application/dispatcher host where possible.
- Keep Telegram bot tokens and webhook secrets out of source control, workflow exports, screenshots, and logs.
- Store secrets in Docker secrets or a protected host-side secret file with restrictive permissions. A local `.env` file is for development only and must never be committed.
- Configure ntfy authentication and per-topic ACLs. Do not use a guessable public topic as the only protection.
- Keep n8n's editor/admin interface restricted to authorized administrators and internal networks.
- The NEXUS application should connect to the existing n8n instance through its internal address if available; do not create a second n8n instance or alter existing workflows without explicit approval.

---

## 6. Proposed technical architecture

### 6.1 Application stack

| Layer | Recommended technology | Reason |
|---|---|---|
| Backend | Django (current supported stable release at implementation time) | Built-in authentication, permissions, forms, ORM, admin, migrations, mature security features |
| Frontend | Django templates + HTMX + accessible HTML/CSS | Interactive pages without an unnecessarily complex SPA |
| Database | PostgreSQL (supported stable major release) | Relational integrity, transactions, concurrency-safe ticket numbering, backups |
| App server | Gunicorn (WSGI) or a supported ASGI server if asynchronous features are genuinely needed | Production application server; never use Django `runserver` in production |
| Reverse proxy | Caddy | Internal HTTPS termination and reverse proxy |
| Containers | Docker Compose | Reproducible services and isolated networking |
| Workflow automation | Existing n8n instance | Telegram and ntfy notification branching |
| Desktop notifications | Self-hosted ntfy | LAN-hosted push notification endpoint |
| Source control | Git | Version history, review, rollback, collaboration |

Do not select exact dependency or image versions by guessing. At implementation time, choose currently supported stable versions, pin them, record the choice, and document the upgrade procedure. Avoid floating `latest` tags in production.

### 6.2 Logical topology

```text
Employee browsers (office LAN)
          |
          | HTTPS / internal DNS
          v
     Caddy reverse proxy
          |
          v
       Django app  --------------------> PostgreSQL
          |                                  |
          |                                  +-- durable ticket / audit / outbox data
          |
          v
 Notification dispatcher
          |
          | authenticated internal webhook
          v
      Existing n8n
        /      \
       /        \
 Telegram       Self-hosted ntfy
                  |
                  v
            IT Windows PC client
```

### 6.3 Deployment boundaries

- NEXUS should be a separate Docker Compose project with its own service names, network, and persistent volumes.
- Do not rename, delete, recreate, or modify existing Docker containers, volumes, networks, or n8n workflows as part of NEXUS setup.
- PostgreSQL must not publish its port to the office LAN. Only the Django application should connect to it over a private Compose network.
- n8n and ntfy should be reached through controlled internal endpoints; do not expose their admin interfaces to the general employee network.
- The application should be reachable only from approved internal network segments.
- Do not configure public router port forwarding for NEXUS.
- Use an internal DNS name selected by the organization. Confirm DNS and certificate strategy before production. For an internal-only hostname, configure a trusted internal CA / Caddy internal certificate and install the trusted root certificate on managed client devices, or use an organization-controlled domain with an approved certificate process.

### 6.4 Suggested application modules

```text
nexus-helpdesk/
├── config/                 # Django project settings, URLs, ASGI/WSGI
├── apps/
│   ├── accounts/            # Custom user model, roles, provisioning
│   ├── organizations/       # Departments, locations, queues, service catalog
│   ├── tickets/             # Tickets, comments, assignment, status workflow
│   ├── notifications/       # Outbox, dispatcher, delivery attempts
│   └── audit/               # Security and business audit events
├── templates/               # Django templates
├── static/                  # Local CSS, JS, icons
├── tests/                   # Automated tests
├── deploy/                  # Caddy and deployment examples
├── Dockerfile
├── compose.yaml
├── .env.example
├── .gitignore
├── pyproject.toml or requirements lock files
└── README.md
```

The first implementation task should create the foundation only. Add functional ticket features in later, separately reviewable tasks.

---

## 7. Initial data model (conceptual)

The actual Django models and migrations may refine these names, but preserve the relationships and permissions.

- `User`: employee identity, active flag, role/group membership, department reference where appropriate.
- `Department`: organizational department or unit.
- `Location`: building, floor, room, or approved location label. Do not store patient names or bed-level patient information.
- `ServiceQueue`: team responsible for a class of requests.
- `ServiceCategory`: category / service under a queue.
- `QueueMembership`: user-to-queue role assignment.
- `Ticket`: requester, department, location, queue, category, subject, description, requested priority, confirmed priority, status, assignee, timestamps, and resolution summary.
- `TicketComment`: ticket, author, body, visibility (`INTERNAL` or `REQUESTER_VISIBLE`), created timestamp.
- `TicketEvent` / `AuditEvent`: actor, action, object, safe before/after metadata, timestamp.
- `NotificationOutbox`: event ID, ticket reference, event type, safe payload, status, attempt count, next attempt time, created/sent timestamps, sanitized last error.
- `NotificationAttempt`: outbox reference, destination, attempt timestamp, outcome, safe response code / error summary.

Use database constraints and indexes for ticket number uniqueness, active queue lookup, requester history, queue/status filtering, and timestamp-based reporting. Avoid storing duplicated or unnecessary personal data.

---

## 8. Security, privacy, and operational requirements

### 8.1 Application security

- `DEBUG=False` in production.
- A unique, randomly generated `SECRET_KEY` per environment; never commit it.
- Explicit `ALLOWED_HOSTS` and CSRF trusted origins; no wildcard shortcuts.
- HTTPS for all authenticated browser sessions.
- Secure, HttpOnly, appropriately configured SameSite session cookies.
- CSRF protection enabled for state-changing browser requests.
- Passwords handled only by Django's supported password hashers; never log or store plaintext passwords.
- Rate-limit login and sensitive endpoints using an appropriate implementation.
- Validate all input server-side; use parameterized ORM queries and context-appropriate output escaping.
- Apply authorization checks on every request and object lookup.
- Keep dependencies patched and pinned; review security advisories.
- Run Django's deployment checks against production settings before release.
- Use a production WSGI/ASGI server, not `manage.py runserver`.

### 8.2 Network and container security

- LAN-only access, deny-by-default firewall rules, and no public port forwarding.
- Separate Compose networks; only necessary services share a network.
- Do not publish PostgreSQL to the host/LAN.
- Run the application container as a non-root user where practical.
- Use read-only filesystems and dropped Linux capabilities where compatible.
- Pin container image versions and rebuild regularly for security updates.
- Keep Docker Engine and host OS patched.
- Restrict Docker socket access; never mount `/var/run/docker.sock` into the application container.
- Use health checks and restart policies, but do not mistake container restarts for backups or high availability.

### 8.3 Privacy and records management

- Obtain approval from the organization's privacy officer / DPO and relevant management before production use.
- Define a lawful purpose, data inventory, data retention schedule, access review, and incident response procedure.
- Collect only employee and operational information needed to fulfill the request.
- Keep patient-identifiable and clinical information out of ticket data and notifications.
- Do not add file attachments in the MVP. If attachment support is considered later, add file-type validation, size limits, malware scanning, storage isolation, access control, retention, and safe download handling first.
- Define who can export data and how exports are protected.
- Use privacy-preserving logs and redact secrets and sensitive data.

### 8.4 Backups and recovery

- Persist PostgreSQL data in a named Docker volume or controlled host path.
- Establish automated database backups to storage outside the application container and preferably outside the Ubuntu host.
- Encrypt backups at rest and restrict restore access.
- Back up configuration and required deployment files without including live secrets in Git.
- Document recovery steps and test database restoration on a schedule.
- Define recovery point objective (RPO) and recovery time objective (RTO) with hospital management; do not invent these targets.
- Monitor free disk space, container health, backup success, and certificate expiry.

### 8.5 Auditability

Record at minimum:

- Ticket creation, assignment, queue changes, priority changes, status changes, and resolution / closure.
- Internal notes versus requester-visible replies.
- User, role, queue, and service-catalog administration changes.
- Notification attempts and failures without recording tokens or full ticket narratives.

Audit records must not be editable by ordinary requesters or agents. Define retention and access policy with the organization.

---

## 9. Non-functional requirements

| Area | Requirement |
|---|---|
| Availability | Best-effort service on the existing server; ticket submission must not depend on notification provider availability |
| Performance | Normal ticket pages should be responsive on the office LAN; establish measurable targets after baseline testing |
| Reliability | Database transactions, unique ticket IDs, durable notification outbox, retries, health checks |
| Maintainability | Clear module boundaries, tests, pinned dependencies, documented deployment and upgrade process |
| Usability | Simple submission flow for non-technical staff; responsive interface and clear validation |
| Security | Authenticated use, least privilege, HTTPS, secure secrets, audit logs, no public exposure |
| Recoverability | Tested database backup and restore process |
| Observability | Structured application logs, health/readiness checks, backup and notification failure visibility |
| Localization | Display dates and times in `Asia/Manila`; store timestamps timezone-aware (prefer UTC in database) |

Do not claim a particular uptime, SLA, throughput, or compliance certification until it has been measured, approved, and documented.

---

## 10. Delivery plan

### Phase 0 — Discovery and approval

- Confirm the exact service teams, queue owners, departments, locations, and routing rules.
- Confirm the Ubuntu host's capacity, Docker/Compose versions, current ports, DNS, firewall, and existing containers/volumes.
- Confirm whether the hospital has LDAP/AD/SSO or an approved employee identity source.
- Confirm the privacy officer / DPO and records-retention requirements.
- Confirm who receives Telegram and PC alerts and who owns each queue.
- Approve the emergency / clinical reporting exclusion text.

### Phase 1 — Foundation / MVP preparation

- Create the Django project scaffold, custom user model, environment configuration, Docker Compose development stack, PostgreSQL service, health checks, test harness, and README.
- No real staff data or production secrets.

### Phase 2 — Core ticketing MVP

- Departments, locations, queues, service catalog.
- Authentication and roles.
- Ticket submission, ticket number, requester ticket history.
- Agent queue dashboard, assignment, status workflow, comments, resolution summary.
- Audit log and server-side permission tests.

### Phase 3 — Notifications

- Durable notification outbox and dispatcher.
- Authenticated n8n webhook integration.
- Telegram bot alert and private recipient configuration.
- Self-hosted ntfy integration and Windows PC subscription.
- Retry and notification-failure monitoring.

### Phase 4 — Pilot and hardening

- Pilot with a small group and dummy or approved non-sensitive operational requests.
- Test permissions, concurrency, backups, restore, notifications, and failure scenarios.
- Conduct security review and privacy review.
- Correct usability issues before wider roll-out.

### Phase 5 — Production rollout and improvement

- Obtain sign-off from authorized hospital stakeholders.
- Configure internal DNS and trusted HTTPS.
- Provision staff and queue memberships.
- Train employees and service agents.
- Monitor, patch, back up, and review access periodically.
- Add reports and additional workflows only after the MVP is stable.

---

## 11. Definition of done for the first release

The first usable release is not complete until all of the following are demonstrated:

- An authenticated employee can submit a non-clinical operational request.
- A unique ticket number is produced under concurrent submissions.
- The requester can view their own ticket and cannot view another employee's ticket.
- An agent can view and manage only authorized queues.
- Internal notes are hidden from requesters.
- Status transitions and assignment changes are validated and audited.
- Ticket creation succeeds even when n8n, Telegram, or ntfy is unavailable.
- Notification messages contain no ticket free text or sensitive information.
- Notification retries and failures are visible to an authorized administrator.
- PostgreSQL is not exposed to the office LAN.
- No production secrets are committed to Git.
- Backup and restore are tested.
- Privacy, security, and operational owners approve production deployment.

---

## 12. Official technical references

Use the current supported documentation for the versions selected during implementation. Confirm compatibility rather than copying old version numbers from examples.

- Django deployment checklist: <https://docs.djangoproject.com/en/stable/howto/deployment/checklist/> (select the documentation version matching the chosen Django release).
- Django deployment overview: <https://docs.djangoproject.com/en/stable/howto/deployment/>
- Docker Compose secrets: <https://docs.docker.com/compose/how-tos/use-secrets/>
- n8n Webhook node: <https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/>
- n8n webhook workflow development: <https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/workflow-development/>
- ntfy publishing: <https://docs.ntfy.sh/publish/>
- ntfy authentication and access control configuration: <https://docs.ntfy.sh/config/>
- PostgreSQL documentation: <https://www.postgresql.org/docs/>
- Caddy documentation: <https://caddyserver.com/docs/>

---

# Appendix A — First Claude Code implementation task

Copy the task below into Claude Code after opening the NEXUS repository. Claude should read this entire specification first and treat it as the project source of truth.

## TASK-001: Initialize the secure Django + PostgreSQL Docker foundation

### Objective

Create the initial, runnable development foundation for NEXUS Helpdesk. This task is limited to project scaffolding, secure configuration defaults, PostgreSQL connectivity, health checks, and documentation. Do not implement the full ticket workflow or deploy anything to the hospital server yet.

### Before changing files

1. Inspect the current repository and report its existing structure, files, and Git status.
2. If the repository already contains work, preserve it. Do not overwrite, delete, reset, or reformat unrelated files.
3. Read `NEXUS_HELPDESK_TECHNICAL_SPEC.md` fully.
4. Do not connect to the hospital production server, inspect its data, or change existing Docker containers, volumes, networks, n8n workflows, firewall rules, or router configuration.
5. Use dummy local development configuration only. Never request or write real Telegram tokens, hospital credentials, or production secrets.

### Implement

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

### Security and engineering constraints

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

### Acceptance criteria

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

### Required final response from Claude Code

When finished, report:

- Files created or changed.
- Architecture and dependency versions selected.
- Commands run and their results.
- Test results.
- Any known issues or deviations from this specification.
- Exact commands the developer should run locally to verify the result.
- A suggested, narrowly scoped TASK-002 for review before implementation.

Do not claim that the application is production-ready or compliant with hospital requirements.

---

## Appendix B — Working rules for GPT / Claude collaboration

1. This specification is the shared product source of truth. If a design change is needed, propose it and update the document rather than silently drifting from it.
2. Claude Code is responsible for repository inspection, implementation, running tests, and reporting changed files.
3. GPT acts as architecture reviewer, requirements reviewer, test-plan designer, and debugging partner. It does not have direct visibility into Claude's local repository unless files or diffs are provided in the conversation.
4. Work in small, reviewable tasks. Do not ask Claude to build the entire platform in one prompt.
5. Use Git commits or reviewable diffs between tasks. Never have two agents edit the same working tree simultaneously without coordination.
6. Use synthetic test data only. Do not paste real employee records, patient information, credentials, production database dumps, or private tokens into either assistant.
7. No production deployment until security, privacy, backup/restore, access-control, and service-owner reviews are complete.
