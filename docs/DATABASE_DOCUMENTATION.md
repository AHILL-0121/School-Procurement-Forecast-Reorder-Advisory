# Database Documentation — School Procurement Workbench

The relational schema consists of **27 normalized tables** managed via SQLAlchemy ORM (`backend/app/models/`) targeting **MySQL 8 (InnoDB, utf8mb4)**. Currency columns use fixed-precision `DECIMAL(12,2)` / `DECIMAL(14,2)` (never floating-point).

## Table Summary

1. **`schools`** — Master records for the 3 schools (`school_code` unique).
2. **`roles`** — `purchase_officer`, `store_keeper`, `principal`, `admin`.
3. **`users`** — Accounts with bcrypt `password_hash`, `role_id`, nullable `assigned_school_id`.
4. **`system_config`** — Key-value runtime parameters (`po_approval_threshold = 25000`).
5. **`audit_logs`** — Immutable user action log across workflows, logins, imports & assistant queries.
6. **`item_categories`** — `STN`, `LAB`, `CLN`, `SPT`.
7. **`items`** — Master catalogue (156 seeded items) with `base_unit`, `pack_unit`, `pack_size`, `moq`, `standard_gst_rate`, `reference_unit_cost`.
8. **`school_item_settings`** — Unique `(school_id, item_id)` storing `safety_stock`, `minimum_level`, `opening_balance`.
9. **`suppliers`** — Supplier master (10 seeded) with validated unique `gstin` and `payment_terms`.
10. **`supplier_items`** — Unique `(supplier_id, item_id)` mapping `lead_time_days`, pack/MOQ overrides, GST-exclusive price.
11. **`inventory_movements`** — Immutable stock ledger (`received`, `issued`, `adjusted` with `signed_quantity`).
12. **`usage_imports`** — CSV batch audit log with SHA-256 `file_hash`, counts, and JSON row-level rejection report.
13. **`monthly_usage`** — Unique `(school_id, item_id, usage_month)` preventing duplicate imports regardless of filename.
14. **`school_calendar`** — Terms, exams, holidays, and vacations (`school_id` NULL for all-school events).
15. **`purchase_requests`** / **`purchase_request_items`** — School-scoped procurement requests.
16. **`quotations`** / **`quotation_items`** — Uploaded quotation documents, OCR text, extraction & item-match confidence, manual verification audit fields, normalized `effective_base_unit_price_incl_gst`, and JSON advisory flags.
17. **`purchase_orders`** / **`purchase_order_items`** — Full PO lifecycle (`draft`, `approved`, `sent`, `partly_received`, `received`, `closed`, `cancelled`), GST totals, `requires_principal_approval`, `is_principal_approved`, and `received_qty` / `cancelled_qty` tracking.
18. **`purchase_order_approvals`** — Approval/rejection/invalidation audit history with comments and approver.
19. **`goods_receipts`** / **`goods_receipt_items`** — Partial & full delivery GRNs linked to PO lines.
20. **`forecasts`** — Unique `(school_id, item_id, target_month, model_version)` storing predictions, bounds, baseline, and explanation.
21. **`forecast_evaluations`** — Holdout test MAE comparison per category and overall (`winner` = `ml_model` or `baseline`).
22. **`reorder_recommendations`** — Shortage predictions, suggested/final quantities, dismissal reasons, and linked draft PO IDs.
23. **`supplier_evaluations`** — Periodic supplier on-time delivery rate, sample count `n`, provisional flag, price score, and composite score.

## Key Integrity Constraints
- Foreign keys enforce referential integrity across all entities.
- Unique keys: `uq_school_item_setting`, `uq_supplier_item`, `uq_monthly_usage_school_item_month`, `uq_forecast_school_item_month_ver`.
- MySQL row locking (`SELECT ... FOR UPDATE`) guards stock balance checks during concurrent movements.
- Read-only MySQL user DDL is provided in `database/schema/mysql_readonly_user.sql`.
