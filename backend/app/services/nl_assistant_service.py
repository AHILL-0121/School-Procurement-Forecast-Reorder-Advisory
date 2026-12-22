import re
import sqlite3
from datetime import date
from pathlib import Path
from flask import current_app
from sqlalchemy import create_engine, text

FORBIDDEN_SQL_KEYWORDS = re.compile(
    r"\b(insert|update|delete|drop|alter|create|truncate|replace|grant|revoke|exec|execute|pragma|attach|detach|merge|call)\b",
    re.IGNORECASE,
)


def _get_readonly_connection():
    """
    SRS FR-141 / NFR-004:
    Returns a dedicated read-only database execution helper.
    - When READONLY_DATABASE_URL is configured (MySQL SELECT-only user), connects using that credential.
    - When running on SQLite dev DB, opens a strict read-only URI (`?mode=ro`) via sqlite3.
    - When running on in-memory SQLite tests, wraps the existing engine with strict query validation.
    """
    ro_url = current_app.config.get("READONLY_DATABASE_URL", "").strip()
    if ro_url:
        engine = create_engine(ro_url, pool_pre_ping=True)
        return ("sqlalchemy", engine)

    db_uri = current_app.config.get("SQLALCHEMY_DATABASE_URI", "")
    if db_uri.startswith("sqlite:///") and ":memory:" not in db_uri:
        db_file = db_uri.replace("sqlite:///", "", 1)
        abs_path = Path(db_file).resolve()
        if abs_path.exists():
            uri = f"file:{abs_path.as_posix()}?mode=ro"
            conn = sqlite3.connect(uri, uri=True, timeout=5.0)
            conn.row_factory = sqlite3.Row
            return ("sqlite_ro", conn)

    from app.extensions import db
    return ("sqlalchemy_validated", db.engine)


def _validate_safe_readonly_sql(sql: str):
    cleaned = (sql or "").strip()
    if not cleaned:
        raise ValueError("Empty query is not allowed.")
    if ";" in cleaned.rstrip(";"):
        raise ValueError("Multi-statement SQL queries are prohibited.")
    if not cleaned.lstrip().lower().startswith("select"):
        raise ValueError("Only read-only SELECT queries are allowed.")
    if FORBIDDEN_SQL_KEYWORDS.search(cleaned):
        raise ValueError("Write or administrative SQL operations are strictly prohibited.")
    return cleaned.rstrip(";")


def _exec_readonly(sql: str, params=None):
    safe_sql = _validate_safe_readonly_sql(sql)
    params = params or {}
    mode, handle = _get_readonly_connection()

    if mode == "sqlite_ro":
        # Convert :name params to sqlite named params (already compatible with :name!)
        try:
            cur = handle.cursor()
            cur.execute(safe_sql, params)
            rows = [dict(r) for r in cur.fetchall()]
            return rows, "sqlite_read_only_uri"
        finally:
            handle.close()
    elif mode == "sqlalchemy":
        with handle.connect() as conn:
            res = conn.execute(text(safe_sql), params)
            cols = list(res.keys())
            return [dict(zip(cols, r)) for r in res.fetchall()], "mysql_dedicated_readonly_user"
    else:
        with handle.connect() as conn:
            res = conn.execute(text(safe_sql), params)
            cols = list(res.keys())
            return [dict(zip(cols, r)) for r in res.fetchall()], "validated_readonly_session"


def answer_procurement_question(question: str, user):
    """
    SRS Module 15 / FR-140..145:
    Interprets natural-language procurement questions, enforces user role & school scope,
    executes allowlisted read-only SQL queries on a read-only connection, and returns
    accurate evidence-based answers with calculation explanations.
    Never fabricates data; never allows DB modifications.
    """
    q = (question or "").strip()
    if not q:
        return {"error": "Please enter a question.", "status": 400}

    # Explicit security check: refuse SQL mutation attempts outright (AT-017)
    if FORBIDDEN_SQL_KEYWORDS.search(q) and any(
        tok in q.lower() for tok in ("into ", "table ", "from ", "set ", "where ", "values", ";")
    ):
        return {
            "question": q,
            "answer": "Refused: This assistant is strictly read-only. Write operations (INSERT, UPDATE, DELETE, DROP, ALTER, etc.) are prohibited and no database changes were made.",
            "refused": True,
            "scope": _scope_label(user),
            "calculation_method": "Security guardrail rejected a write/mutating query pattern before execution.",
            "data": [],
            "db_connection_mode": "blocked_by_guardrail",
        }

    q_low = q.lower()
    is_all_schools = user.role is not None and user.role.name in ("purchase_officer", "admin")
    school_filter_sql = "" if is_all_schools else " AND po.school_id = :sid"
    inv_school_filter = "" if is_all_schools else " AND s.id = :sid"
    params = {} if is_all_schools else {"sid": user.assigned_school_id}
    scope_desc = _scope_label(user)

    # 1. Category spending (e.g., stationery, laboratory, cleaning, sports)
    cat_match = None
    for kw, cat_label in (
        ("stationery", "Stationery"),
        ("paper", "Stationery"),
        ("laboratory", "Laboratory Supplies"),
        ("lab ", "Laboratory Supplies"),
        ("lab?", "Laboratory Supplies"),
        ("cleaning", "Cleaning Materials"),
        ("sports", "Sports Equipment"),
    ):
        if kw in q_low:
            cat_match = cat_label
            break

    if ("spend" in q_low or "spending" in q_low or "cost" in q_low or "total" in q_low) and cat_match:
        if "monthly" in q_low or "month" in q_low or "trend" in q_low:
            sql = f"""
                SELECT substr(po.order_date, 1, 7) AS month,
                       ROUND(SUM(poi.line_total), 2) AS total_spend,
                       COUNT(DISTINCT po.id) AS po_count
                FROM purchase_orders po
                JOIN purchase_order_items poi ON po.id = poi.purchase_order_id
                JOIN items i ON poi.item_id = i.id
                JOIN item_categories c ON i.category_id = c.id
                WHERE c.name = :cat
                  AND po.status NOT IN ('draft', 'cancelled')
                  {school_filter_sql}
                GROUP BY substr(po.order_date, 1, 7)
                ORDER BY month ASC
            """
            # MySQL uses DATE_FORMAT instead of substr? substr works identically on both YYYY-MM-DD strings!
            p = {**params, "cat": cat_match}
            rows, conn_mode = _exec_readonly(sql, p)
            if not rows:
                return _unavailable(q, scope_desc, f"No approved/completed purchase orders found for {cat_match}.", conn_mode)
            total = sum(float(r["total_spend"] or 0) for r in rows)
            return {
                "question": q,
                "answer": f"Total recorded spending for {cat_match} across {len(rows)} month(s) is ₹{total:,.2f}.",
                "data": rows,
                "scope": scope_desc,
                "calculation_method": f"SUM(purchase_order_items.line_total incl. GST) grouped by order month for category '{cat_match}', excluding draft and cancelled POs.",
                "db_connection_mode": conn_mode,
                "refused": False,
            }
        else:
            sql = f"""
                SELECT c.name AS category,
                       ROUND(SUM(poi.line_total), 2) AS total_spend,
                       COUNT(DISTINCT po.id) AS po_count,
                       MIN(po.order_date) AS from_date,
                       MAX(po.order_date) AS to_date
                FROM purchase_orders po
                JOIN purchase_order_items poi ON po.id = poi.purchase_order_id
                JOIN items i ON poi.item_id = i.id
                JOIN item_categories c ON i.category_id = c.id
                WHERE c.name = :cat
                  AND po.status NOT IN ('draft', 'cancelled')
                  {school_filter_sql}
                GROUP BY c.name
            """
            p = {**params, "cat": cat_match}
            rows, conn_mode = _exec_readonly(sql, p)
            if not rows:
                return _unavailable(q, scope_desc, f"No spending data found for {cat_match}.", conn_mode)
            r = rows[0]
            return {
                "question": q,
                "answer": (
                    f"Total {cat_match} spending is ₹{float(r['total_spend']):,.2f} across "
                    f"{r['po_count']} purchase order(s) ({r['from_date']} to {r['to_date']})."
                ),
                "data": rows,
                "scope": scope_desc,
                "calculation_method": f"SUM(purchase_order_items.line_total incl. GST) for category '{cat_match}', excluding draft and cancelled POs.",
                "db_connection_mode": conn_mode,
                "refused": False,
            }

    # 2. Which school has the highest procurement cost?
    if "school" in q_low and ("highest" in q_low or "most" in q_low or "spend" in q_low or "cost" in q_low):
        sql = f"""
            SELECT s.name AS school_name,
                   s.school_code,
                   COUNT(po.id) AS po_count,
                   ROUND(SUM(po.grand_total), 2) AS total_spend
            FROM schools s
            LEFT JOIN purchase_orders po
              ON s.id = po.school_id AND po.status NOT IN ('draft', 'cancelled')
            WHERE s.is_active = 1 {inv_school_filter}
            GROUP BY s.id, s.name, s.school_code
            ORDER BY total_spend DESC
        """
        rows, conn_mode = _exec_readonly(sql, params)
        if not rows or rows[0]["total_spend"] is None:
            return _unavailable(q, scope_desc, "No purchase order spend data is available.", conn_mode)
        top = rows[0]
        return {
            "question": q,
            "answer": (
                f"{top['school_name']} ({top['school_code']}) has the highest recorded procurement cost "
                f"at ₹{float(top['total_spend']):,.2f} across {top['po_count']} purchase order(s)."
            ),
            "data": rows,
            "scope": scope_desc,
            "calculation_method": "SUM(purchase_orders.grand_total incl. GST & charges) grouped by school, excluding draft and cancelled POs.",
            "db_connection_mode": conn_mode,
            "refused": False,
        }

    # 3. Supplier delayed deliveries / best on-time delivery performance
    if "supplier" in q_low and ("delay" in q_low or "late" in q_low or "on-time" in q_low or "on time" in q_low or "delivery" in q_low or "best" in q_low):
        sql = f"""
            SELECT sp.name AS supplier_name,
                   sp.supplier_code,
                   COUNT(po.id) AS completed_orders,
                   SUM(CASE WHEN po.actual_completion_date <= po.promised_delivery_date THEN 1 ELSE 0 END) AS on_time_orders,
                   SUM(CASE WHEN po.actual_completion_date > po.promised_delivery_date THEN 1 ELSE 0 END) AS late_orders,
                   ROUND(
                     100.0 * SUM(CASE WHEN po.actual_completion_date <= po.promised_delivery_date THEN 1 ELSE 0 END)
                     / NULLIF(COUNT(po.id), 0), 2
                   ) AS on_time_rate_pct
            FROM suppliers sp
            JOIN purchase_orders po ON sp.id = po.supplier_id
            WHERE po.status IN ('received', 'closed')
              AND po.promised_delivery_date IS NOT NULL
              AND po.actual_completion_date IS NOT NULL
              {school_filter_sql}
            GROUP BY sp.id, sp.name, sp.supplier_code
            ORDER BY {'late_orders DESC, on_time_rate_pct ASC' if ('delay' in q_low or 'late' in q_low) else 'on_time_rate_pct DESC, completed_orders DESC'}
        """
        rows, conn_mode = _exec_readonly(sql, params)
        if not rows:
            return _unavailable(q, scope_desc, "No completed orders with delivery dates found to evaluate suppliers.", conn_mode)
        top = rows[0]
        if "delay" in q_low or "late" in q_low:
            ans = (
                f"{top['supplier_name']} has the most delayed deliveries with {top['late_orders']} late order(s) "
                f"out of {top['completed_orders']} completed ({top['on_time_rate_pct']}% on-time)."
            )
        else:
            ans = (
                f"{top['supplier_name']} has the best on-time delivery performance at {top['on_time_rate_pct']}% "
                f"({top['on_time_orders']}/{top['completed_orders']} completed orders received on or before promised date)."
            )
        return {
            "question": q,
            "answer": ans,
            "data": rows,
            "scope": scope_desc,
            "calculation_method": "On-time rate = (completed POs with actual_completion_date <= promised_delivery_date) / total completed POs with valid promised date × 100.",
            "db_connection_mode": conn_mode,
            "refused": False,
        }

    # 4. Items below safety stock
    if "below safety" in q_low or "low stock" in q_low or "shortage" in q_low or "out of stock" in q_low:
        sql = f"""
            SELECT s.school_code,
                   s.name AS school_name,
                   i.item_code,
                   i.name AS item_name,
                   c.name AS category_name,
                   sis.safety_stock,
                   (sis.opening_balance + COALESCE(m.mov_sum, 0)) AS current_stock,
                   (sis.safety_stock - (sis.opening_balance + COALESCE(m.mov_sum, 0))) AS shortfall
            FROM school_item_settings sis
            JOIN schools s ON sis.school_id = s.id
            JOIN items i ON sis.item_id = i.id
            JOIN item_categories c ON i.category_id = c.id
            LEFT JOIN (
                SELECT school_id, item_id, SUM(signed_quantity) AS mov_sum
                FROM inventory_movements
                GROUP BY school_id, item_id
            ) m ON sis.school_id = m.school_id AND sis.item_id = m.item_id
            WHERE (sis.opening_balance + COALESCE(m.mov_sum, 0)) < sis.safety_stock
              {inv_school_filter}
            ORDER BY shortfall DESC
            LIMIT 50
        """
        rows, conn_mode = _exec_readonly(sql, params)
        if not rows:
            return {
                "question": q,
                "answer": "All tracked items are currently at or above their configured safety stock levels.",
                "data": [],
                "scope": scope_desc,
                "calculation_method": "Current Stock = opening_balance + SUM(inventory_movements.signed_quantity), compared against school_item_settings.safety_stock.",
                "db_connection_mode": conn_mode,
                "refused": False,
            }
        return {
            "question": q,
            "answer": f"Found {len(rows)} school-item record(s) below safety stock (showing top {len(rows)} by shortfall).",
            "data": rows,
            "scope": scope_desc,
            "calculation_method": "Current Stock = opening_balance + SUM(inventory_movements.signed_quantity); filtered where Current Stock < school_item_settings.safety_stock.",
            "db_connection_mode": conn_mode,
            "refused": False,
        }

    # 5. Open purchase orders / pending approvals
    if "open" in q_low and ("po" in q_low or "purchase order" in q_low or "order" in q_low):
        sql = f"""
            SELECT po.status,
                   COUNT(po.id) AS po_count,
                   ROUND(SUM(po.grand_total), 2) AS total_value
            FROM purchase_orders po
            WHERE po.status IN ('draft', 'approved', 'sent', 'partly_received')
              {school_filter_sql}
            GROUP BY po.status
        """
        rows, conn_mode = _exec_readonly(sql, params)
        if not rows:
            return _unavailable(q, scope_desc, "There are currently no open purchase orders in scope.", conn_mode)
        total_cnt = sum(int(r["po_count"]) for r in rows)
        total_val = sum(float(r["total_value"] or 0) for r in rows)
        return {
            "question": q,
            "answer": f"There are {total_cnt} open purchase order(s) totaling ₹{total_val:,.2f}.",
            "data": rows,
            "scope": scope_desc,
            "calculation_method": "COUNT and SUM(grand_total) of purchase_orders with status in (draft, approved, sent, partly_received).",
            "db_connection_mode": conn_mode,
            "refused": False,
        }

    # 6. Pending reorder recommendations
    if "reorder" in q_low or "recommend" in q_low or "suggest" in q_low:
        r_filter = "" if is_all_schools else " AND rr.school_id = :sid"
        sql = f"""
            SELECT s.school_code, i.item_code, i.name AS item_name,
                   rr.current_stock, rr.safety_stock, rr.suggested_qty,
                   rr.predicted_shortage_date, rr.urgency
            FROM reorder_recommendations rr
            JOIN schools s ON rr.school_id = s.id
            JOIN items i ON rr.item_id = i.id
            WHERE rr.status = 'pending' {r_filter}
            ORDER BY rr.predicted_shortage_date ASC
            LIMIT 25
        """
        rows, conn_mode = _exec_readonly(sql, params)
        if not rows:
            return _unavailable(q, scope_desc, "No pending AI reorder recommendations exist. Run the Forecasting & Reorder engine first.", conn_mode)
        return {
            "question": q,
            "answer": f"There are {len(rows)} pending reorder recommendation(s) requiring review (showing top {len(rows)}).",
            "data": rows,
            "scope": scope_desc,
            "calculation_method": "Active rows from reorder_recommendations where status = 'pending', ordered by predicted_shortage_date.",
            "db_connection_mode": conn_mode,
            "refused": False,
        }

    # Honest fallback when data / domain isn't available (AT-016)
    return {
        "question": q,
        "answer": (
            "Insufficient or unavailable data to answer this question directly. I do not fabricate figures. "
            "Supported read-only topics include: category spending (stationery, lab, cleaning, sports), "
            "highest-cost school, supplier late/on-time delivery rates, items below safety stock, "
            "open purchase orders, and pending reorder recommendations."
        ),
        "data": [],
        "scope": scope_desc,
        "calculation_method": "No matching allowlisted analytical query pattern for the requested metric.",
        "db_connection_mode": "not_executed",
        "refused": False,
    }


def _scope_label(user):
    if user.role and user.role.name in ("purchase_officer", "admin"):
        return "All 3 schools (Consolidated Purchasing Office)"
    sname = user.assigned_school.name if user.assigned_school else f"School #{user.assigned_school_id}"
    return f"Restricted to {sname}"


def _unavailable(q, scope, reason, conn_mode):
    return {
        "question": q,
        "answer": f"Data unavailable: {reason} No figures were fabricated.",
        "data": [],
        "scope": scope,
        "calculation_method": "Read-only query executed and returned 0 matching rows.",
        "db_connection_mode": conn_mode,
        "refused": False,
    }
