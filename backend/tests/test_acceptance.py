"""
Comprehensive backend API & business-rule test suite verifying SRS Acceptance Scenarios AT-001..AT-018.
Uses an isolated in-memory SQLite database via TestConfig.
"""
import io
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app
from app.extensions import db
from app.models.core import School, Role, User
from app.models.catalogue import ItemCategory, Item, SchoolItemSetting, Supplier, SupplierItem
from app.models.inventory import InventoryMovement, MonthlyUsage, SchoolCalendar
from app.models.procurement import PurchaseOrder, PurchaseOrderItem, Quotation, QuotationItem
from app.models.analytics import ReorderRecommendation
from app.services.inventory_service import get_current_stock
from app.services.quotation_service import validate_quotation
from app.utils.security import hash_password
from app.utils.validators import compute_reorder_qty
from config import TestConfig


@pytest.fixture()
def ctx(tmp_path):
    class _Cfg(TestConfig):
        UPLOAD_FOLDER = str(tmp_path / "uploads")

    app = create_app(_Cfg)
    with app.app_context():
        db.create_all()

        # Roles
        r_po = Role(name="purchase_officer", display_name="Purchase Officer")
        r_sk = Role(name="store_keeper", display_name="Store Keeper")
        r_pr = Role(name="principal", display_name="Principal")
        r_ad = Role(name="admin", display_name="Admin")
        db.session.add_all([r_po, r_sk, r_pr, r_ad])
        db.session.flush()

        # 2 Schools
        s1 = School(school_code="SCH-01", name="School One")
        s2 = School(school_code="SCH-02", name="School Two")
        db.session.add_all([s1, s2])
        db.session.flush()

        # Users
        u_po = User(username="officer", email="po@t.local", full_name="PO User", password_hash=hash_password("pass123"), role_id=r_po.id)
        u_sk1 = User(username="keeper1", email="sk1@t.local", full_name="SK1", password_hash=hash_password("pass123"), role_id=r_sk.id, assigned_school_id=s1.id)
        u_pr1 = User(username="pr1", email="pr1@t.local", full_name="PR1", password_hash=hash_password("pass123"), role_id=r_pr.id, assigned_school_id=s1.id)
        u_pr2 = User(username="pr2", email="pr2@t.local", full_name="PR2", password_hash=hash_password("pass123"), role_id=r_pr.id, assigned_school_id=s2.id)
        u_ad = User(username="admin", email="ad@t.local", full_name="Admin", password_hash=hash_password("pass123"), role_id=r_ad.id)
        db.session.add_all([u_po, u_sk1, u_pr1, u_pr2, u_ad])
        db.session.flush()

        cat = ItemCategory(code="STN", name="Stationery")
        db.session.add(cat)
        db.session.flush()

        item = Item(
            item_code="STN-001", name="A4 Paper Ream 70gsm", category_id=cat.id,
            base_unit="ream", pack_unit="box", pack_size=5, moq=10,
            standard_gst_rate=Decimal("0.00"), reference_unit_cost=Decimal("250.00"),
        )
        db.session.add(item)
        db.session.flush()

        db.session.add(SchoolItemSetting(school_id=s1.id, item_id=item.id, safety_stock=20, minimum_level=10, opening_balance=50))
        db.session.add(SchoolItemSetting(school_id=s2.id, item_id=item.id, safety_stock=20, minimum_level=10, opening_balance=40))

        sup = Supplier(supplier_code="SUP-01", name="Test Stationers", gstin="27AABCA1234F1Z5")
        db.session.add(sup)
        db.session.flush()

        db.session.add(SupplierItem(supplier_id=sup.id, item_id=item.id, lead_time_days=5, base_price_excl_gst=Decimal("250.00"), gst_rate=Decimal("0.00")))
        db.session.commit()

        client = app.test_client()

        def login(username):
            r = client.post("/api/auth/login", json={"username": username, "password": "pass123"})
            assert r.status_code == 200
            return {"Authorization": f"Bearer {r.get_json()['access_token']}"}

        yield {
            "app": app, "client": client, "login": login,
            "s1": s1, "s2": s2, "item": item, "sup": sup, "u_po": u_po,
        }
        db.session.remove()
        db.drop_all()


def test_reorder_rounding_rule():
    # SRS Appendix A.5: raw=73, pack=10, MOQ=20 -> 80; raw=0 -> 0
    assert compute_reorder_qty(73, 10, 20) == 80
    assert compute_reorder_qty(0, 10, 20) == 0
    assert compute_reorder_qty(-5, 10, 20) == 0
    assert compute_reorder_qty(3, 10, 20) == 20


def test_at001_store_keeper_cross_school_denied(ctx):
    headers = ctx["login"]("keeper1")
    res = ctx["client"].get(f"/api/inventory?school_id={ctx['s2'].id}", headers=headers)
    assert res.status_code == 403


def test_at002_at003_csv_duplicate_and_validation(ctx):
    headers = ctx["login"]("officer")
    csv_data = (
        "school_code,item_code,month,quantity_used\n"
        "SCH-01,STN-001,2026-08,45\n"
        "SCH-01,UNKNOWN-999,2026-08,10\n"
        "SCH-01,STN-001,2026-09,-5\n"
    ).encode("utf-8")

    # First import: 1 accepted, 2 rejected
    r1 = ctx["client"].post(
        "/api/usage/import",
        data={"file": (io.BytesIO(csv_data), "usage1.csv")},
        headers=headers,
        content_type="multipart/form-data",
    )
    assert r1.status_code == 201
    b1 = r1.get_json()["batch"]
    assert b1["accepted_rows"] == 1
    assert b1["rejected_rows"] == 2
    assert len(b1["errors"]) == 2
    assert b1["errors"][0]["row"] == 3

    # Re-import exact same file under different name: 0 accepted, 1 duplicate!
    r2 = ctx["client"].post(
        "/api/usage/import",
        data={"file": (io.BytesIO(csv_data), "usage_copy.csv")},
        headers=headers,
        content_type="multipart/form-data",
    )
    assert r2.status_code == 201
    b2 = r2.get_json()["batch"]
    assert b2["accepted_rows"] == 0
    assert b2["duplicate_rows"] == 1
    assert MonthlyUsage.query.count() == 1


def test_at004_prevent_negative_stock(ctx):
    headers = ctx["login"]("keeper1")
    # Current stock is 50; try issuing 51
    r = ctx["client"].post("/api/inventory/movements", json={
        "school_id": ctx["s1"].id,
        "item_id": ctx["item"].id,
        "movement_type": "issued",
        "quantity": 51,
        "reason": "Over-issue test",
    }, headers=headers)
    assert r.status_code == 400
    assert get_current_stock(ctx["s1"].id, ctx["item"].id) == 50


def test_at005_at006_po_approval_threshold_strict(ctx):
    h_po = ctx["login"]("officer")
    h_pr1 = ctx["login"]("pr1")

    # AT-005: PO = 25,001 -> requires Principal approval before Sent
    r_high = ctx["client"].post("/api/purchase-orders", json={
        "school_id": ctx["s1"].id,
        "supplier_id": ctx["sup"].id,
        "items": [{"item_id": ctx["item"].id, "ordered_qty": 1, "unit_price": 25001, "gst_rate": 0}],
    }, headers=h_po)
    assert r_high.status_code == 201
    po_high = r_high.get_json()["purchase_order"]
    assert po_high["requires_principal_approval"] is True

    # Officer trying to approve >25,000 must be forbidden (403)
    r_forbid = ctx["client"].post(f"/api/purchase-orders/{po_high['id']}/approve", json={"decision": "approved"}, headers=h_po)
    assert r_forbid.status_code == 403

    # Principal for School 2 cannot approve School 1's PO (AT-018)
    h_pr2 = ctx["login"]("pr2")
    r_cross = ctx["client"].post(f"/api/purchase-orders/{po_high['id']}/approve", json={"decision": "approved"}, headers=h_pr2)
    assert r_cross.status_code == 403

    # Principal for School 1 approves
    r_ok = ctx["client"].post(f"/api/purchase-orders/{po_high['id']}/approve", json={"decision": "approved", "comments": "OK"}, headers=h_pr1)
    assert r_ok.status_code == 200
    assert r_ok.get_json()["purchase_order"]["is_principal_approved"] is True

    # AT-006: PO = EXACTLY 25,000 -> does NOT trigger Principal approval
    r_exact = ctx["client"].post("/api/purchase-orders", json={
        "school_id": ctx["s1"].id,
        "supplier_id": ctx["sup"].id,
        "items": [{"item_id": ctx["item"].id, "ordered_qty": 100, "unit_price": 250, "gst_rate": 0}],
    }, headers=h_po)
    assert r_exact.status_code == 201
    po_exact = r_exact.get_json()["purchase_order"]
    assert po_exact["grand_total"] == 25000.0
    assert po_exact["requires_principal_approval"] is False

    # Officer can approve exact 25,000 PO directly
    r_po_ok = ctx["client"].post(f"/api/purchase-orders/{po_exact['id']}/approve", json={"decision": "approved"}, headers=h_po)
    assert r_po_ok.status_code == 200


def test_at007_at008_partial_and_over_receipt(ctx):
    h_po = ctx["login"]("officer")
    h_sk1 = ctx["login"]("keeper1")

    r_po = ctx["client"].post("/api/purchase-orders", json={
        "school_id": ctx["s1"].id,
        "supplier_id": ctx["sup"].id,
        "items": [{"item_id": ctx["item"].id, "ordered_qty": 100, "unit_price": 200, "gst_rate": 0}],
    }, headers=h_po)
    po = r_po.get_json()["purchase_order"]
    poi_id = po["items"][0]["id"]
    ctx["client"].post(f"/api/purchase-orders/{po['id']}/approve", json={"decision": "approved"}, headers=h_po)
    ctx["client"].post(f"/api/purchase-orders/{po['id']}/status", json={"status": "sent"}, headers=h_po)

    # Stock MUST NOT increase before goods receipt (FR-026)
    assert get_current_stock(ctx["s1"].id, ctx["item"].id) == 50

    # AT-007: Receive 101 against 100 -> rejected, stock unchanged
    r_over = ctx["client"].post("/api/goods-receipts", json={
        "purchase_order_id": po["id"],
        "items": [{"purchase_order_item_id": poi_id, "accepted_qty": 101, "rejected_qty": 0}],
    }, headers=h_sk1)
    assert r_over.status_code == 400
    assert get_current_stock(ctx["s1"].id, ctx["item"].id) == 50

    # AT-008: Receive 40 of 100 -> stock increases by 40 (50 -> 90), status = partly_received
    r_part = ctx["client"].post("/api/goods-receipts", json={
        "purchase_order_id": po["id"],
        "items": [{"purchase_order_item_id": poi_id, "accepted_qty": 40, "rejected_qty": 0}],
    }, headers=h_sk1)
    assert r_part.status_code == 201
    assert r_part.get_json()["purchase_order"]["status"] == "partly_received"
    assert get_current_stock(ctx["s1"].id, ctx["item"].id) == 90


def test_at009_quotation_upload_validation(ctx):
    h_po = ctx["login"]("officer")
    r_bad = ctx["client"].post(
        "/api/quotations/upload",
        data={"file": (io.BytesIO(b"hello"), "malware.exe")},
        headers=h_po,
        content_type="multipart/form-data",
    )
    assert r_bad.status_code == 400
    assert "Unsupported file format" in r_bad.get_json()["error"]


def test_at011_at012_price_variance_and_expired_quote(ctx):
    # Create historical PO at ₹200
    po = PurchaseOrder(
        po_number="PO-HIST-1", school_id=ctx["s1"].id, supplier_id=ctx["sup"].id,
        status="closed", order_date=date.today() - timedelta(days=30),
        subtotal=Decimal("2000"), gst_total=Decimal("0"), grand_total=Decimal("2000"),
        created_by=ctx["u_po"].id,
    )
    db.session.add(po)
    db.session.flush()
    db.session.add(PurchaseOrderItem(
        purchase_order_id=po.id, item_id=ctx["item"].id, ordered_qty=10, received_qty=10,
        unit_price=Decimal("200"), gst_rate=Decimal("0"),
        line_subtotal=Decimal("2000"), line_gst=Decimal("0"), line_total=Decimal("2000"),
    ))

    # Expired quotation with ₹260 (+30% above ₹200 reference!)
    qt = Quotation(
        quotation_number="QT-TEST-FLAG", supplier_id=ctx["sup"].id,
        file_path="dummy.pdf", original_filename="dummy.pdf", file_type="pdf",
        quotation_date=date.today() - timedelta(days=20),
        validity_date=date.today() - timedelta(days=2),
        uploaded_by=ctx["u_po"].id,
    )
    db.session.add(qt)
    db.session.flush()
    db.session.add(QuotationItem(
        quotation_id=qt.id, line_number=1, raw_description="A4 Paper Ream",
        matched_item_id=ctx["item"].id, match_confidence=Decimal("90"),
        unit="ream", quantity=Decimal("10"), unit_price=Decimal("260"),
        gst_rate=Decimal("0"), line_total=Decimal("2600"),
    ))
    db.session.flush()

    flags = validate_quotation(qt)
    flag_types = {f["flag_type"] for f in flags}
    assert "expired_validity" in flag_types
    assert "price_above_history" in flag_types


def test_at013_at014_reorder_dismiss_and_accept(ctx):
    h_po = ctx["login"]("officer")
    rec = ReorderRecommendation(
        school_id=ctx["s1"].id, item_id=ctx["item"].id, recommended_supplier_id=ctx["sup"].id,
        current_stock=5, on_order_qty=0, safety_stock=20, forecast_need_until_delivery=30,
        predicted_shortage_date=date.today(), lead_time_days=5, raw_shortfall_qty=45,
        suggested_qty=45, final_qty=45, pack_size=5, moq=10, urgency="critical",
        status="pending", explanation="Stock is below safety level.",
    )
    db.session.add(rec)
    db.session.commit()

    # AT-013: Dismiss without reason blocked
    r_block = ctx["client"].post(f"/api/reorder-recommendations/{rec.id}/decision", json={"decision": "dismiss"}, headers=h_po)
    assert r_block.status_code == 400

    # AT-014: Accept creates draft PO in school/supplier grouping
    r_acc = ctx["client"].post(f"/api/reorder-recommendations/{rec.id}/decision", json={"decision": "accept"}, headers=h_po)
    assert r_acc.status_code == 200
    po = r_acc.get_json()["purchase_order"]
    assert po["status"] == "draft"
    assert po["school_id"] == ctx["s1"].id
    assert po["supplier_id"] == ctx["sup"].id
    assert po["items"][0]["ordered_qty"] == 45


def test_at016_at017_assistant_readonly_and_no_fabrication(ctx):
    h_po = ctx["login"]("officer")

    # AT-017: Refuse SQL mutation
    r_mut = ctx["client"].post("/api/assistant/query", json={"question": "DELETE FROM purchase_orders WHERE id = 1;"}, headers=h_po)
    assert r_mut.status_code == 200
    assert r_mut.get_json()["refused"] is True

    # AT-016: Unknown/absent metric does not fabricate numbers
    r_abs = ctx["client"].post("/api/assistant/query", json={"question": "What was the electricity bill in 2019?"}, headers=h_po)
    assert r_abs.status_code == 200
    assert "unavailable" in r_abs.get_json()["answer"].lower() or "insufficient" in r_abs.get_json()["answer"].lower()
