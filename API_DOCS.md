# ELCP REST API Reference

Base URL: `http://127.0.0.1:5001/api`  
Authentication: `Authorization: Bearer <access_token>`

## Health & Auth
- `GET /api/health` — Service health status
- `POST /api/auth/login` — Authenticate and receive JWT access/refresh tokens + user permissions
- `POST /api/auth/refresh` — Refresh access token
- `GET /api/auth/me` — Current user profile, active roles, permissions, and customer scope
- `POST /api/auth/logout` — Log out and write audit entry
- `PUT /api/auth/preferences` — Save dashboard widget layout

## Dashboard, Reports & Audit
- `GET /api/dashboard/summary` — Role- and customer-scoped KPIs, charts, department summaries, pending approvals, activity
- `GET /api/reports/analytics` — Defect Pareto, failure trends, on-time delivery, PO spend
- `GET /api/audit` — Paginated audit log trail (`audit.view`)

## Administration (RBAC & Multi-Tenancy)
- `GET /api/users` / `POST /api/users` / `PUT /api/users/:id` — User management (`admin.*`)
- `POST /api/users/:id/roles` / `DELETE /api/users/:id/roles/:urId` — Assign (with optional expiry) & revoke roles
- `POST /api/users/:id/customers` / `DELETE /api/users/:id/customers/:caId` — Grant & revoke customer access
- `GET /api/roles` / `POST /api/roles` / `PUT /api/roles/:id` — Custom roles & granular permissions
- `GET /api/roles/permissions` — Complete module × action permission catalog
- `GET /api/roles/history` — Permission change history

## Customers & Projects
- `GET /api/customers` / `GET /api/customers/:id` / `POST /api/customers` / `PUT /api/customers/:id`
- `GET /api/projects` / `GET /api/projects/:id` / `POST /api/projects` / `PUT /api/projects/:id`
- `POST /api/projects/:id/milestones` / `PUT /api/projects/milestones/:mid`
- `POST /api/projects/:id/tasks` / `POST /api/projects/:id/risks`

## Engineering & NPI
- `GET /api/engineering/products` · `GET /api/engineering/bom` · `GET /api/engineering/requirements`
- `GET /api/engineering/ecos` / `POST /api/engineering/ecos`
- `POST /api/engineering/ecos/:id/decision` — Approve/Reject ECO (`engineering.approve`), updates product revision
- `GET /api/npi` / `POST /api/npi` / `PUT /api/npi/:id`

## Production & Manufacturing
- `GET /api/production/work-centers`
- `GET /api/production/orders` / `POST /api/production/orders` / `PUT /api/production/orders/:id`
- `GET /api/manufacturing/updates` / `POST /api/manufacturing/updates` — Updates linked ProductionOrder yield/qty
- `GET /api/manufacturing/pareto`

## Quality & Compliance
- `GET /api/quality/inspections` / `POST /api/quality/inspections` / `POST /api/quality/inspections/:id/approve`
- `GET /api/quality/ncrs` / `POST /api/quality/ncrs` / `PUT /api/quality/ncrs/:id` (5-Why, Fishbone, 8D)
- `GET /api/quality/audits`
- `GET /api/compliance/documents` / `POST /api/compliance/documents` (visibility-filtered)

## Supply Chain & Logistics
- `GET /api/procurement/suppliers` / `POST /api/procurement/suppliers`
- `GET /api/procurement/purchase-orders` / `POST /api/procurement/purchase-orders` / `PUT /api/procurement/purchase-orders/:id`
- `GET /api/inventory` / `PUT /api/inventory/:id`
- `GET /api/logistics/overview`
- `GET /api/shipments` / `POST /api/shipments` / `PUT /api/shipments/:id`

## After-Sales Service
- `GET /api/service/tickets` / `GET /api/service/tickets/:id` / `POST /api/service/tickets` / `PUT /api/service/tickets/:id`
- `POST /api/service/tickets/:id/repairs`
- `GET /api/service/spare-parts`

## Collaboration, Notifications, Search & Bulk ZIP Exports
- `GET /api/collaboration/comments` / `POST /api/collaboration/comments` (strict `internal_only` separation)
- `GET /api/collaboration/attachments` / `POST /api/collaboration/attachments` / `GET /api/collaboration/attachments/:id/download`
- `GET /api/collaboration/knowledge` / `POST /api/collaboration/knowledge`
- `GET /api/notifications` / `POST /api/notifications/:id/read` / `POST /api/notifications/read-all` / `GET|PUT /api/notifications/preferences`
- `GET /api/search` / `GET|POST /api/search/saved` / `DELETE /api/search/saved/:id`
- `GET /api/exports` / `POST /api/exports` / `GET /api/exports/:id` / `GET /api/exports/:id/download`

## Real-Time Socket.IO Events
Connect with `{ auth: { token: "<jwt>" } }`.
- `notification_created` — Pushed to `user:<id>`
- `entity_updated` — Pushed to `internal:all`, `customer:<id>:internal`, and `customer:<id>:public` (only when `customer_safe=True`)
- `comment_added` — Strictly respects `internal_only` vs `customer_visible` room isolation
- `export_ready` — Fired when background ZIP package finishes
