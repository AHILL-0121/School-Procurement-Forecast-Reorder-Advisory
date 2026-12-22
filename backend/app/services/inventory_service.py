from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import func
from app.extensions import db
from app.models.catalogue import Item, SchoolItemSetting, SupplierItem
from app.models.inventory import InventoryMovement
from app.models.procurement import PurchaseOrder, PurchaseOrderItem


def get_current_stock(school_id: int, item_id: int) -> int:
    """
    SRS 6.1:
    Current Stock = Opening Balance + Received - Issued + Signed Adjustments
    Since received is stored as +qty, issued as -qty, adjusted as signed qty:
    Current Stock = opening_balance + SUM(signed_quantity)
    """
    setting = SchoolItemSetting.query.filter_by(school_id=school_id, item_id=item_id).first()
    opening = int(setting.opening_balance) if setting else 0
    movement_sum = (
        db.session.query(func.coalesce(func.sum(InventoryMovement.signed_quantity), 0))
        .filter_by(school_id=school_id, item_id=item_id)
        .scalar()
    )
    return int(opening + int(movement_sum or 0))


def get_stock_map(school_id=None):
    """
    Returns dict {(school_id, item_id): current_stock} using efficient aggregate queries.
    """
    settings_q = SchoolItemSetting.query
    mov_q = db.session.query(
        InventoryMovement.school_id,
        InventoryMovement.item_id,
        func.coalesce(func.sum(InventoryMovement.signed_quantity), 0),
    )
    if school_id is not None:
        settings_q = settings_q.filter(SchoolItemSetting.school_id == school_id)
        mov_q = mov_q.filter(InventoryMovement.school_id == school_id)

    stock = {}
    for s in settings_q.all():
        stock[(s.school_id, s.item_id)] = int(s.opening_balance or 0)

    mov_q = mov_q.group_by(InventoryMovement.school_id, InventoryMovement.item_id)
    for sc_id, it_id, qty_sum in mov_q.all():
        stock[(sc_id, it_id)] = stock.get((sc_id, it_id), 0) + int(qty_sum or 0)
    return stock


def get_on_order_qty_map(school_id=None, arrival_before_date=None):
    """
    Returns dict {(school_id, item_id): outstanding_qty} for open POs in
    ('draft', 'approved', 'sent', 'partly_received') — wait, for reorder projection
    we count committed/in-transit orders ('approved', 'sent', 'partly_received').
    Optionally filters by promised_delivery_date <= arrival_before_date so orders arriving
    too late are NOT subtracted from near-term stock (SRS 6.4 / FR-087).
    """
    q = (
        db.session.query(
            PurchaseOrder.school_id,
            PurchaseOrderItem.item_id,
            func.sum(
                PurchaseOrderItem.ordered_qty
                - PurchaseOrderItem.received_qty
                - PurchaseOrderItem.cancelled_qty
            ),
        )
        .join(PurchaseOrderItem, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrder.status.in_(["approved", "sent", "partly_received"]))
    )
    if school_id is not None:
        q = q.filter(PurchaseOrder.school_id == school_id)
    if arrival_before_date is not None:
        q = q.filter(
            (PurchaseOrder.promised_delivery_date.is_(None))
            | (PurchaseOrder.promised_delivery_date <= arrival_before_date)
        )
    q = q.group_by(PurchaseOrder.school_id, PurchaseOrderItem.item_id)
    result = {}
    for sc_id, it_id, qty in q.all():
        val = int(qty or 0)
        if val > 0:
            result[(sc_id, it_id)] = val
    return result


def get_on_order_lines(school_id: int, item_id: int):
    """
    Returns list of dicts with expected arrival date and remaining qty for shortage simulation.
    """
    rows = (
        db.session.query(PurchaseOrder, PurchaseOrderItem)
        .join(PurchaseOrderItem, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(
            PurchaseOrder.school_id == school_id,
            PurchaseOrderItem.item_id == item_id,
            PurchaseOrder.status.in_(["approved", "sent", "partly_received"]),
        )
        .all()
    )
    lines = []
    for po, poi in rows:
        rem = max(0, int(poi.ordered_qty) - int(poi.received_qty) - int(poi.cancelled_qty))
        if rem > 0:
            lines.append({
                "po_id": po.id,
                "po_number": po.po_number,
                "status": po.status,
                "remaining_qty": rem,
                "expected_date": po.promised_delivery_date,
            })
    return sorted(lines, key=lambda x: (x["expected_date"] is None, x["expected_date"]))


def record_stock_movement(
    school_id: int,
    item_id: int,
    movement_type: str,
    quantity: int,
    performed_by: int,
    reason: str = None,
    unit_cost=None,
    reference_type: str = "manual",
    reference_id: int = None,
    reference_code: str = None,
    movement_date=None,
    auto_commit: bool = True,
):
    """
    Atomically validates non-negative stock (SRS 6.2) and inserts an immutable ledger entry.
    - For 'received': quantity must be > 0 -> signed_quantity = +abs(quantity)
    - For 'issued': quantity must be > 0 -> signed_quantity = -abs(quantity)
    - For 'adjusted': quantity is non-zero signed integer; reason is mandatory
    """
    if movement_type not in ("received", "issued", "adjusted"):
        raise ValueError("Invalid movement_type. Must be received, issued, or adjusted.")

    qty = int(quantity)
    if qty == 0:
        raise ValueError("Quantity must be non-zero.")

    if movement_type == "received":
        if qty < 0:
            raise ValueError("Received quantity must be positive.")
        signed_qty = qty
    elif movement_type == "issued":
        if qty < 0:
            raise ValueError("Issued quantity must be entered as a positive integer.")
        signed_qty = -qty
    else:
        if not reason or not str(reason).strip():
            raise ValueError("A reason is required for stock adjustments.")
        signed_qty = qty

    # Acquire row-level lock on SchoolItemSetting when supported (MySQL/InnoDB).
    setting_q = SchoolItemSetting.query.filter_by(school_id=school_id, item_id=item_id)
    if db.engine.dialect.name == "mysql":
        setting_q = setting_q.with_for_update()
    setting = setting_q.first()

    if not setting:
        setting = SchoolItemSetting(
            school_id=school_id,
            item_id=item_id,
            safety_stock=10,
            minimum_level=5,
            opening_balance=0,
        )
        db.session.add(setting)
        db.session.flush()

    opening = int(setting.opening_balance or 0)
    mov_sum = (
        db.session.query(func.coalesce(func.sum(InventoryMovement.signed_quantity), 0))
        .filter_by(school_id=school_id, item_id=item_id)
        .scalar()
    )
    current = opening + int(mov_sum or 0)
    new_balance = current + signed_qty

    if new_balance < 0:
        raise ValueError(
            f"Insufficient stock: current available balance is {current}, "
            f"cannot apply movement of {signed_qty} (would result in {new_balance})."
        )

    if unit_cost is None:
        item = db.session.get(Item, item_id)
        unit_cost = item.reference_unit_cost if item else Decimal("0.00")

    movement = InventoryMovement(
        school_id=school_id,
        item_id=item_id,
        movement_type=movement_type,
        signed_quantity=signed_qty,
        unit_cost=unit_cost,
        reference_type=reference_type,
        reference_id=reference_id,
        reference_code=reference_code,
        reason=(reason or "").strip() or None,
        performed_by=performed_by,
        movement_date=movement_date or datetime.now(timezone.utc),
    )
    db.session.add(movement)
    if auto_commit:
        db.session.commit()
    else:
        db.session.flush()
    return movement, new_balance
