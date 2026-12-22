# API Documentation — School Procurement Workbench

Base URL: `http://localhost:5000/api`  
Auth: `Authorization: Bearer <JWT>` (except `POST /auth/login` and `GET /health`).

## Authentication, Schools, Users & Audit
| Method | Endpoint | Roles | Description |
|---|---|---|---|
| `GET` | `/health` | Public | API health, DB dialect, approval threshold |
| `POST` | `/auth/login` | Public | Authenticate & receive JWT + user profile |
| `GET` | `/auth/me` | Any | Current authenticated user |
| `POST` | `/auth/logout` | Any | Audit logout event |
| `GET` | `/roles` | Any | List system roles |
| `GET` | `/schools` | Any (scoped) | List authorized schools |
| `POST/PUT` | `/schools` / `/schools/:id` | Admin | Create / update school |
| `GET/POST/PUT` | `/users` / `/users/:id` | Admin | Manage user accounts, roles, school scope |
| `GET` | `/audit-logs` | Admin, PO | Paginated audit trail |
| `GET/PUT` | `/config` | Any / Admin | System configuration parameters |

## Catalogue & Suppliers
| Method | Endpoint | Roles | Description |
|---|---|---|---|
| `GET` | `/categories` | Any | List item categories |
| `GET/POST/PUT` | `/items` / `/items/:id` | Any / Admin, PO | Search, paginate, create, edit items |
| `PUT` | `/items/:id/school-settings` | Admin, PO, SK | Update school-specific safety stock |
| `GET/POST/PUT` | `/suppliers` / `/suppliers/:id` | Any / Admin, PO | Manage suppliers (GSTIN validated) |
| `POST` | `/suppliers/:id/items` | Admin, PO | Map supplier-item lead time & price |
| `POST` | `/suppliers/evaluate` | Admin, PO | Recompute on-time rates & composite scores |
| `GET` | `/suppliers/compare-item/:id` | Any | Compare eligible suppliers with trade-offs |

## Inventory, CSV Import & Calendar
| Method | Endpoint | Roles | Description |
|---|---|---|---|
| `GET` | `/inventory` | Any (scoped) | Calculated ledger balances & low-stock flags |
| `GET/POST` | `/inventory/movements` | Any / SK, PO, Admin | Movement history & atomic stock posting |
| `GET` | `/usage/template` | Any | Download monthly usage CSV template |
| `POST` | `/usage/import` | Admin, PO | Validate & import CSV (deduplicated) |
| `GET` | `/usage/imports` / `/:id/report` | Admin, PO | Import batch history & CSV error report |
| `GET/POST/DELETE` | `/calendar` / `/calendar/:id` | Any / Admin, PO, Principal | Academic term, exam & holiday events |

## Procurement Workflow
| Method | Endpoint | Roles | Description |
|---|---|---|---|
| `GET/POST` | `/purchase-requests` | Any / PO, Admin | List / create school-scoped PRs |
| `GET` | `/quotations` / `/:id` / `/:id/file` | PO, Admin, Principal | List, inspect & download quotation docs |
| `POST` | `/quotations/upload` | PO, Admin | Upload PDF/JPG/PNG (≤10MB), extract & validate |
| `PUT` | `/quotations/:id/verify` | PO, Admin | Correct OCR fields, confirm & re-validate |
| `GET` | `/quotations/compare?item_id=X` | PO, Admin, Principal | Side-by-side normalized quote comparison |
| `GET/POST/PUT` | `/purchase-orders` / `/:id` | Any (scoped) / PO, Admin | PO lifecycle management & GST totals |
| `POST` | `/purchase-orders/:id/approve` | Principal, PO, Admin | Approve/reject (>₹25k strictly Principal) |
| `POST` | `/purchase-orders/:id/status` | PO, Admin | Validated transitions (`sent`, `closed`, `cancelled`) |
| `GET/POST` | `/goods-receipts` | Any / SK, PO, Admin | Record partial/full GRN & auto-post stock |

## Analytics, Forecasting, Reorders & Assistant
| Method | Endpoint | Roles | Description |
|---|---|---|---|
| `GET` | `/dashboard` | Any (scoped) | Live KPIs & charts with filters |
| `POST` | `/forecasts/run` | PO, Admin | Train ML model, evaluate holdout & predict 3m |
| `GET` | `/forecasts/evaluation` | Any | Category MAE comparison vs. baseline |
| `GET` | `/forecasts` | Any (scoped) | Item-school forecasts & historical usage |
| `GET` | `/reorder-recommendations` | PO, Admin, Principal | List shortage & reorder advisories |
| `POST` | `/reorder-recommendations/generate` | PO, Admin | Regenerate pending reorder suggestions |
| `POST` | `/reorder-recommendations/:id/decision` | PO, Admin | `accept`, `edit`, or `dismiss` (reason required) |
| `GET` | `/reports/supplier-performance` | Any | Supplier scorecard report |
| `POST` | `/assistant/query` | PO, Admin, Principal | Read-only NL procurement query assistant |
