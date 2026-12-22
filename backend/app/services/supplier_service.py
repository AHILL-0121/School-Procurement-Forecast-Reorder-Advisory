from datetime import date, timedelta
from decimal import Decimal
from sqlalchemy import func
from app.extensions import db
from app.models.catalogue import Item, Supplier, SupplierItem
from app.models.procurement import PurchaseOrder, PurchaseOrderItem, Quotation, QuotationItem
from app.models.analytics import SupplierEvaluation


def evaluate_all_suppliers(period_days: int = 540):
    """
    SRS 6.6:
    On-time rate = completed orders received in full on or before promised date
                   / completed orders with a valid promised date * 100.
    Shows sample count and flags low-sample (< 3 orders) as provisional.
    """
    today = date.today()
    period_start = today - timedelta(days=period_days)

    suppliers = Supplier.query.filter_by(is_active=True).all()
    results = []

    for supplier in suppliers:
        completed_pos = (
            PurchaseOrder.query.filter(
                PurchaseOrder.supplier_id == supplier.id,
                PurchaseOrder.status.in_(["received", "closed"]),
                PurchaseOrder.promised_delivery_date.isnot(None),
                PurchaseOrder.order_date >= period_start,
            ).all()
        )
        total = len(completed_pos)
        on_time = 0
        late = 0
        delay_days_list = []

        for po in completed_pos:
            actual = po.actual_completion_date or po.promised_delivery_date
            diff = (actual - po.promised_delivery_date).days
            if diff <= 0:
                on_time += 1
                delay_days_list.append(0)
            else:
                late += 1
                delay_days_list.append(diff)

        on_time_rate = round((on_time / total) * 100.0, 2) if total > 0 else None
        avg_delay = round(sum(delay_days_list) / len(delay_days_list), 2) if delay_days_list else 0.0
        is_provisional = total < 3

        # Price competitiveness score: compare supplier's GST-incl price vs catalogue item median
        s_items = SupplierItem.query.filter_by(supplier_id=supplier.id).all()
        ratios = []
        for si in s_items:
            if not si.item or float(si.item.reference_unit_cost or 0) <= 0:
                continue
            ref_incl = float(si.item.reference_unit_cost) * (1 + float(si.item.standard_gst_rate or 0) / 100.0)
            sup_incl = float(si.base_price_excl_gst) * (1 + float(si.gst_rate or 0) / 100.0)
            if ref_incl > 0:
                ratios.append(sup_incl / ref_incl)

        if ratios:
            avg_ratio = sum(ratios) / len(ratios)
            # 0.90 -> ~100, 1.00 -> ~80, 1.20 -> ~40
            price_score = max(0.0, min(100.0, round(100.0 - (avg_ratio - 0.90) * 200.0, 2)))
        else:
            price_score = None

        # Composite score: 55% delivery reliability + 45% price competitiveness
        if on_time_rate is not None and price_score is not None:
            overall = round(0.55 * on_time_rate + 0.45 * price_score, 2)
        elif on_time_rate is not None:
            overall = round(on_time_rate, 2)
        elif price_score is not None:
            overall = round(price_score, 2)
        else:
            overall = None

        existing = SupplierEvaluation.query.filter_by(
            supplier_id=supplier.id, period_end=today
        ).first()
        if existing:
            ev = existing
        else:
            ev = SupplierEvaluation(
                supplier_id=supplier.id,
                period_start=period_start,
                period_end=today,
            )
            db.session.add(ev)

        ev.period_start = period_start
        ev.total_completed_orders = total
        ev.on_time_orders = on_time
        ev.late_orders = late
        ev.on_time_rate = Decimal(str(on_time_rate)) if on_time_rate is not None else None
        ev.avg_delay_days = Decimal(str(avg_delay))
        ev.price_competitiveness_score = Decimal(str(price_score)) if price_score is not None else None
        ev.overall_score = Decimal(str(overall)) if overall is not None else None
        ev.is_provisional = is_provisional
        ev.notes = (
            f"Provisional score (n={total} completed orders < 3)."
            if is_provisional
            else f"Based on {total} completed orders with valid promised dates ({period_start} to {today})."
        )
        results.append(ev)

    db.session.commit()
    return results


def get_latest_supplier_metrics(supplier_id: int):
    ev = (
        SupplierEvaluation.query.filter_by(supplier_id=supplier_id)
        .order_by(SupplierEvaluation.evaluated_at.desc())
        .first()
    )
    if ev:
        return ev.to_dict()
    # Compute live fallback
    completed = PurchaseOrder.query.filter(
        PurchaseOrder.supplier_id == supplier_id,
        PurchaseOrder.status.in_(["received", "closed"]),
        PurchaseOrder.promised_delivery_date.isnot(None),
    ).all()
    total = len(completed)
    on_time = sum(
        1 for po in completed
        if (po.actual_completion_date or po.promised_delivery_date) <= po.promised_delivery_date
    )
    late = total - on_time
    rate = round(on_time / total * 100.0, 2) if total > 0 else None
    return {
        "supplier_id": supplier_id,
        "total_completed_orders": total,
        "on_time_orders": on_time,
        "late_orders": late,
        "on_time_rate": rate,
        "avg_delay_days": 0.0,
        "is_provisional": total < 3,
    }


def compare_suppliers_for_item(item_id: int, required_by_date: date = None, today: date = None):
    """
    SRS 5.10 / FR-090..092, FR-097:
    Compares eligible suppliers using:
      1. Normalized price per base unit after GST and pack conversion
      2. Pack size / MOQ
      3. Delivery lead time vs required-by date
      4. Historical on-time delivery performance (with sample count)
    Explains recommendation AND trade-offs clearly.
    """
    today = today or date.today()
    item = db.session.get(Item, item_id)
    if not item:
        return {"error": "Item not found"}

    mappings = (
        SupplierItem.query.join(Supplier, SupplierItem.supplier_id == Supplier.id)
        .filter(SupplierItem.item_id == item_id, Supplier.is_active.is_(True))
        .all()
    )

    if not mappings:
        return {
            "item": item.to_dict(),
            "suppliers": [],
            "recommended_supplier_id": None,
            "explanation": "Insufficient data: no active suppliers are mapped to this catalogue item.",
            "trade_offs": None,
        }

    # Gather latest verified quotation override if any
    latest_quotes = {}
    q_rows = (
        db.session.query(Quotation, QuotationItem)
        .join(QuotationItem, Quotation.id == QuotationItem.quotation_id)
        .filter(
            QuotationItem.matched_item_id == item_id,
            Quotation.supplier_id.isnot(None),
        )
        .order_by(Quotation.quotation_date.desc())
        .all()
    )
    for q, qi in q_rows:
        if q.supplier_id not in latest_quotes:
            latest_quotes[q.supplier_id] = (q, qi)

    candidates = []
    for si in mappings:
        metrics = get_latest_supplier_metrics(si.supplier_id)
        pack_size = si.supplier_pack_size or item.pack_size or 1
        moq = si.supplier_moq or item.moq or 1
        unit_price_excl = float(si.base_price_excl_gst or 0)
        gst_rate = float(si.gst_rate or item.standard_gst_rate or 0)
        source = "catalogue_contract"

        if si.supplier_id in latest_quotes:
            q, qi = latest_quotes[si.supplier_id]
            if qi.is_verified:
                if qi.gst_inclusive:
                    unit_price_excl = round(float(qi.unit_price) / (1 + float(qi.gst_rate) / 100.0), 2)
                else:
                    unit_price_excl = float(qi.unit_price)
                gst_rate = float(qi.gst_rate)
                source = f"verified_quote:{q.quotation_number}"

        price_incl_gst = round(unit_price_excl * (1 + gst_rate / 100.0), 2)
        # SupplierItem stores price per base unit in our normalized model.
        # Effective pack price is explicitly returned for clarity.
        effective_base_unit_price = round(price_incl_gst, 4)
        expected_arrival = today + timedelta(days=int(si.lead_time_days))
        meets_deadline = True
        if required_by_date:
            meets_deadline = expected_arrival <= required_by_date

        on_time_rate = metrics.get("on_time_rate")
        sample_count = metrics.get("total_completed_orders", 0)
        is_provisional = metrics.get("is_provisional", True)

        candidates.append({
            "supplier_id": si.supplier_id,
            "supplier_code": si.supplier.supplier_code,
            "supplier_name": si.supplier.name,
            "payment_terms": si.supplier.payment_terms,
            "unit_price_excl_gst": round(unit_price_excl, 2),
            "gst_rate": round(gst_rate, 2),
            "effective_price_incl_gst": round(effective_base_unit_price, 2),
            "pack_size": pack_size,
            "pack_price_incl_gst": round(effective_base_unit_price * pack_size, 2),
            "moq": moq,
            "lead_time_days": int(si.lead_time_days),
            "expected_arrival_date": expected_arrival.isoformat(),
            "meets_required_date": meets_deadline,
            "on_time_delivery_rate": on_time_rate,
            "completed_orders_sample": sample_count,
            "is_provisional_rating": is_provisional,
            "price_source": source,
            "is_preferred_flag": si.is_preferred,
        })

    # Scoring (lower price better, meets deadline strongly favored, higher on-time rate better)
    min_price = min(c["effective_price_incl_gst"] for c in candidates if c["effective_price_incl_gst"] > 0) if any(
        c["effective_price_incl_gst"] > 0 for c in candidates
    ) else 1.0

    for c in candidates:
        price = c["effective_price_incl_gst"]
        price_score = (min_price / price * 100.0) if price > 0 else 50.0
        reliability = c["on_time_delivery_rate"] if c["on_time_delivery_rate"] is not None else 60.0
        deadline_bonus = 25.0 if c["meets_required_date"] else -35.0
        # Weighted score: 45% price + 40% reliability + 15% speed/deadline
        speed_score = max(0.0, 100.0 - c["lead_time_days"] * 3.5)
        composite = 0.45 * price_score + 0.40 * reliability + 0.15 * speed_score + deadline_bonus
        c["composite_score"] = round(composite, 2)

    candidates.sort(key=lambda x: x["composite_score"], reverse=True)
    best = candidates[0]
    cheapest = min(candidates, key=lambda x: x["effective_price_incl_gst"])
    most_reliable = max(
        candidates,
        key=lambda x: (x["on_time_delivery_rate"] if x["on_time_delivery_rate"] is not None else -1),
    )

    trade_offs = []
    if cheapest["supplier_id"] != best["supplier_id"]:
        pct_diff = 0.0
        if cheapest["effective_price_incl_gst"] > 0:
            pct_diff = round(
                (best["effective_price_incl_gst"] - cheapest["effective_price_incl_gst"])
                / cheapest["effective_price_incl_gst"] * 100.0,
                1,
            )
        reason_bits = []
        if required_by_date and not cheapest["meets_required_date"] and best["meets_required_date"]:
            reason_bits.append("meets the required delivery date whereas the cheapest option does not")
        if (best["on_time_delivery_rate"] or 0) > (cheapest["on_time_delivery_rate"] or 0):
            reason_bits.append(
                f"has higher delivery reliability ({best['on_time_delivery_rate']}% vs {cheapest['on_time_delivery_rate']}%)"
            )
        if best["lead_time_days"] < cheapest["lead_time_days"]:
            reason_bits.append(
                f"delivers faster ({best['lead_time_days']}d vs {cheapest['lead_time_days']}d)"
            )
        joined = " and ".join(reason_bits) if reason_bits else "offers a stronger combined balance"
        trade_offs.append(
            f"{cheapest['supplier_name']} offers the lowest price (₹{cheapest['effective_price_incl_gst']:.2f}/{item.base_unit} incl. GST), "
            f"while {best['supplier_name']} (+{pct_diff}%) {joined}."
        )
    elif most_reliable["supplier_id"] != best["supplier_id"]:
        trade_offs.append(
            f"{best['supplier_name']} offers the lowest effective price (₹{best['effective_price_incl_gst']:.2f}/{item.base_unit}), "
            f"while {most_reliable['supplier_name']} leads on delivery reliability ({most_reliable['on_time_delivery_rate']}% on-time)."
        )
    else:
        trade_offs.append(
            f"{best['supplier_name']} leads on both effective GST-inclusive price (₹{best['effective_price_incl_gst']:.2f}/{item.base_unit}) "
            f"and overall reliability ({best['on_time_delivery_rate'] if best['on_time_delivery_rate'] is not None else 'N/A'}%)."
        )

    explanation = (
        f"Recommended: {best['supplier_name']} at ₹{best['effective_price_incl_gst']:.2f}/{item.base_unit} incl. GST "
        f"(lead time {best['lead_time_days']} days, on-time rate "
        f"{str(best['on_time_delivery_rate']) + '%' if best['on_time_delivery_rate'] is not None else 'N/A'}, "
        f"n={best['completed_orders_sample']}). " + " ".join(trade_offs)
    )

    return {
        "item": item.to_dict(),
        "required_by_date": required_by_date.isoformat() if required_by_date else None,
        "suppliers": candidates,
        "recommended_supplier_id": best["supplier_id"],
        "recommended_supplier_name": best["supplier_name"],
        "explanation": explanation,
        "trade_offs": trade_offs,
    }
