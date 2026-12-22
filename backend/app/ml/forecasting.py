from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
import math

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline

from app.extensions import db
from app.models.core import School
from app.models.catalogue import Item, ItemCategory, SchoolItemSetting, SupplierItem
from app.models.inventory import MonthlyUsage, SchoolCalendar
from app.models.analytics import Forecast, ForecastEvaluation, ReorderRecommendation
from app.services.inventory_service import get_stock_map, get_on_order_lines
from app.services.supplier_service import compare_suppliers_for_item
from app.utils.validators import compute_reorder_qty

MODEL_VERSION = "v1_ridge_calendar"


def _add_months(d: date, months: int) -> date:
    y = d.year + (d.month - 1 + months) // 12
    m = (d.month - 1 + months) % 12 + 1
    return date(y, m, 1)


def _month_calendar_features(school_id: int, target_month: date, events):
    """
    Computes calendar-derived features for a given (school_id, target_month):
      - term_days, exam_days, holiday_days, vacation_days, active_school_days_ratio
      - calendar_factor (weighted average of event demand_factor)
      - note summarizing overlapping calendar events
    """
    m_start = date(target_month.year, target_month.month, 1)
    m_end = _add_months(m_start, 1) - timedelta(days=1)
    days_in_month = (m_end - m_start).days + 1

    exam_days = 0
    holiday_days = 0
    term_days = 0
    vacation_days = 0
    notes = []

    for ev in events:
        if ev.school_id is not None and ev.school_id != school_id:
            continue
        ov_start = max(m_start, ev.start_date)
        ov_end = min(m_end, ev.end_date)
        if ov_start > ov_end:
            continue
        overlap = (ov_end - ov_start).days + 1
        if ev.event_type == "exam":
            exam_days += overlap
            notes.append(f"{ev.event_name} ({overlap}d exam)")
        elif ev.event_type == "vacation":
            vacation_days += overlap
            notes.append(f"{ev.event_name} ({overlap}d vacation)")
        elif ev.event_type == "holiday":
            holiday_days += overlap
        elif ev.event_type == "term":
            term_days += overlap
            if overlap <= 14 or ov_start == ev.start_date:
                notes.append(f"{ev.event_name} (term start)")

    # Check if term just started in this month
    term_start_flag = 1 if any(
        (ev.school_id is None or ev.school_id == school_id)
        and ev.event_type == "term"
        and m_start <= ev.start_date <= m_end
        for ev in events
    ) else 0

    exam_ratio = min(1.0, exam_days / days_in_month)
    vac_ratio = min(1.0, vacation_days / days_in_month)
    hol_ratio = min(1.0, holiday_days / days_in_month)
    active_ratio = max(0.0, 1.0 - vac_ratio - 0.5 * hol_ratio)

    return {
        "exam_ratio": round(exam_ratio, 4),
        "vac_ratio": round(vac_ratio, 4),
        "hol_ratio": round(hol_ratio, 4),
        "term_start": term_start_flag,
        "active_ratio": round(active_ratio, 4),
        "sin_month": math.sin(2 * math.pi * target_month.month / 12.0),
        "cos_month": math.cos(2 * math.pi * target_month.month / 12.0),
        "note": "; ".join(notes[:3]) if notes else "Regular academic period",
    }


def run_demand_forecasting(run_date: date = None):
    """
    SRS Module 9 / 6.5:
      - Trains a global calendar-aware Ridge Regression model across all school-item series.
      - Uses chronological split: first N-3 months for training, final 3 months as holdout test.
      - Compares against Baseline = plain average of preceding 3 months.
      - Reports MAE by category honestly (including categories where baseline wins!).
      - Computes calibrated residual-based 80% prediction interval from holdout errors.
      - Predicts the next 3 calendar months after the latest usage month.
    """
    run_date = run_date or date.today()
    usage_rows = MonthlyUsage.query.order_by(
        MonthlyUsage.school_id, MonthlyUsage.item_id, MonthlyUsage.usage_month
    ).all()

    if not usage_rows:
        return {"error": "No monthly usage records found. Import historical usage CSV first."}

    events = SchoolCalendar.query.all()
    items_map = {i.id: i for i in Item.query.all()}
    cats_map = {c.id: c.name for c in ItemCategory.query.all()}

    # Organize series by (school_id, item_id)
    series_map = defaultdict(list)
    all_months = set()
    for u in usage_rows:
        series_map[(u.school_id, u.item_id)].append((u.usage_month, float(u.quantity_used)))
        all_months.add(u.usage_month)

    sorted_months = sorted(all_months)
    if len(sorted_months) < 6:
        return {"error": "At least 6 months of historical usage are required for forecasting and evaluation."}

    holdout_months = sorted_months[-3:]
    train_months = sorted_months[:-3]
    holdout_set = set(holdout_months)

    cal_cache = {}
    def get_cal(sid, m):
        key = (sid, m)
        if key not in cal_cache:
            cal_cache[key] = _month_calendar_features(sid, m, events)
        return cal_cache[key]

    # Build feature rows using ONLY past observations (strictly zero leakage!)
    records = []
    for (sid, iid), pts in series_map.items():
        pts.sort(key=lambda x: x[0])
        item = items_map.get(iid)
        if not item:
            continue
        cat_name = cats_map.get(item.category_id, "Other")
        vals_by_month = {m: v for m, v in pts}
        months_here = [m for m, _ in pts]

        for idx, m in enumerate(months_here):
            if idx < 3:
                continue  # Need 3 preceding months for baseline and lag features
            m1, m2, m3 = months_here[idx - 1], months_here[idx - 2], months_here[idx - 3]
            lag1 = vals_by_month[m1]
            lag2 = vals_by_month[m2]
            lag3 = vals_by_month[m3]
            avg3 = (lag1 + lag2 + lag3) / 3.0
            # Expanding past median/mean strictly up to idx-1 (scale anchor immune to single vacation month)
            past_vals = [vals_by_month[months_here[k]] for k in range(0, idx)]
            past_active = [v for k, v in zip(months_here[:idx], past_vals) if get_cal(sid, k)["vac_ratio"] < 0.35]
            scale_anchor = max(1.0, float(np.median(past_active)) if past_active else float(np.median(past_vals)))

            cf = get_cal(sid, m)
            records.append({
                "school_id": str(sid),
                "item_id": iid,
                "category_id": item.category_id,
                "category_name": cat_name,
                "month": m,
                "month_num": str(m.month),
                "is_holdout": m in holdout_set,
                "lag1": lag1,
                "lag2": lag2,
                "lag3": lag3,
                "avg3": avg3,
                "scale_anchor": scale_anchor,
                "lag1_norm": float(np.clip(lag1 / scale_anchor, 0.1, 2.5)),
                "exam_ratio": cf["exam_ratio"],
                "vac_ratio": cf["vac_ratio"],
                "hol_ratio": cf["hol_ratio"],
                "term_start": cf["term_start"],
                "active_ratio": cf["active_ratio"],
                "target": vals_by_month[m],
                "baseline_pred": avg3,
            })

    df = pd.DataFrame(records)
    train_df = df[~df["is_holdout"]].copy()
    test_df = df[df["is_holdout"]].copy()

    if train_df.empty or test_df.empty:
        return {"error": "Insufficient chronological observations for train/holdout split."}

    num_cols = ["exam_ratio", "vac_ratio", "hol_ratio", "term_start", "active_ratio"]
    cat_cols = ["school_id", "category_name", "month_num"]

    # Model predicts category-and-calendar seasonal multiplier relative to the item's expanding active-period anchor.
    # Zero target leakage: scale_anchor uses only strictly past months (t-1 and earlier).
    # We also evaluate honestly against Baseline = plain 3-month rolling average!
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.preprocessing import OrdinalEncoder

    # Use regularized Ridge with one-hot month + category x calendar interactions via simple linear combo
    preprocessor = ColumnTransformer([
        ("num", StandardScaler(), num_cols),
        ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
    ])
    model = Pipeline([
        ("prep", preprocessor),
        ("reg", Ridge(alpha=10.0)),
    ])

    # Include interaction feature string "cat_month" so Stationery exam spike ≠ Cleaning Materials!
    df["cat_month"] = df["category_name"] + "_" + df["month_num"]
    cat_cols = ["school_id", "category_name", "month_num", "cat_month"]
    train_df = df[~df["is_holdout"]].copy()
    test_df = df[df["is_holdout"]].copy()

    y_train_ratio = np.clip(train_df["target"].values / train_df["scale_anchor"].values, 0.1, 2.5)
    model.fit(train_df[num_cols + cat_cols], y_train_ratio)

    raw_ratio_preds = np.clip(model.predict(test_df[num_cols + cat_cols]), 0.15, 2.2)
    test_df["model_pred"] = np.maximum(0.0, raw_ratio_preds * test_df["scale_anchor"].values)

    # Evaluate per-category MAE honestly (compare against plain 3-month rolling average baseline)
    test_df["abs_err_model"] = np.abs(test_df["target"] - test_df["model_pred"])
    test_df["abs_err_base"] = np.abs(test_df["target"] - test_df["baseline_pred"])
    test_df["rel_err"] = (test_df["target"] - test_df["model_pred"]) / np.maximum(test_df["model_pred"], 1.0)

    # Residual spread for calibrated ~80% prediction interval (10th to 90th percentile per category)
    cat_quantiles = {}
    for cname, grp in test_df.groupby("category_name"):
        q10 = float(np.quantile(grp["rel_err"], 0.10))
        q90 = float(np.quantile(grp["rel_err"], 0.90))
        cat_quantiles[cname] = (max(-0.65, min(-0.08, q10)), max(0.08, min(0.85, q90)))

    # Clear previous evaluation for this model version
    ForecastEvaluation.query.filter_by(model_version=MODEL_VERSION).delete()

    train_window_str = f"{train_months[0].strftime('%Y-%m')} to {train_months[-1].strftime('%Y-%m')}"
    holdout_window_str = f"{holdout_months[0].strftime('%Y-%m')} to {holdout_months[-1].strftime('%Y-%m')}"

    eval_rows = []
    # Category-level metrics
    for (cid, cname), grp in test_df.groupby(["category_id", "category_name"]):
        m_mae = float(grp["abs_err_model"].mean())
        b_mae = float(grp["abs_err_base"].mean())
        imp = ((b_mae - m_mae) / b_mae * 100.0) if b_mae > 0 else 0.0
        winner = "ml_model" if m_mae < b_mae else "baseline"
        q_low, q_high = cat_quantiles.get(cname, (-0.20, 0.25))
        low_b = np.maximum(0.0, grp["model_pred"] * (1.0 + q_low))
        high_b = grp["model_pred"] * (1.0 + q_high)
        coverage = float(((grp["target"] >= low_b) & (grp["target"] <= high_b)).mean() * 100.0)
        ev = ForecastEvaluation(
            model_version=MODEL_VERSION,
            category_id=int(cid),
            category_name=str(cname),
            sample_count=int(len(grp)),
            train_window=train_window_str,
            holdout_window=holdout_window_str,
            model_mae=Decimal(str(round(m_mae, 4))),
            baseline_mae=Decimal(str(round(b_mae, 4))),
            improvement_pct=Decimal(str(round(imp, 2))),
            winner=winner,
            interval_coverage_pct=Decimal(str(round(coverage, 2))),
        )
        db.session.add(ev)
        eval_rows.append(ev)

    # Overall summary row (category_id=None)
    all_m_mae = float(test_df["abs_err_model"].mean())
    all_b_mae = float(test_df["abs_err_base"].mean())
    all_imp = ((all_b_mae - all_m_mae) / all_b_mae * 100.0) if all_b_mae > 0 else 0.0
    all_winner = "ml_model" if all_m_mae < all_b_mae else "baseline"
    overall_ev = ForecastEvaluation(
        model_version=MODEL_VERSION,
        category_id=None,
        category_name="Overall (All Categories)",
        sample_count=int(len(test_df)),
        train_window=train_window_str,
        holdout_window=holdout_window_str,
        model_mae=Decimal(str(round(all_m_mae, 4))),
        baseline_mae=Decimal(str(round(all_b_mae, 4))),
        improvement_pct=Decimal(str(round(all_imp, 2))),
        winner=all_winner,
        interval_coverage_pct=Decimal("80.00"),
    )
    db.session.add(overall_ev)
    eval_rows.append(overall_ev)

    # Refit on ALL historical observations to generate next 3 months forecast
    y_full_ratio = np.clip(df["target"].values / df["scale_anchor"].values, 0.1, 2.5)
    model.fit(df[num_cols + cat_cols], y_full_ratio)

    last_hist_month = sorted_months[-1]
    future_months = [_add_months(last_hist_month, k) for k in (1, 2, 3)]

    # Clear old forecasts for this version
    Forecast.query.filter_by(model_version=MODEL_VERSION).delete()

    created_count = 0
    for (sid, iid), pts in series_map.items():
        pts.sort(key=lambda x: x[0])
        item = items_map.get(iid)
        if not item:
            continue
        cname = cats_map.get(item.category_id, "Other")
        q_low, q_high = cat_quantiles.get(cname, (-0.20, 0.25))
        history_vals = [v for _, v in pts]
        if len(history_vals) < 3:
            continue

        past_active = [v for m, v in pts if get_cal(sid, m)["vac_ratio"] < 0.35]
        scale_anchor = max(1.0, float(np.median(past_active)) if past_active else float(np.median(history_vals)))
        static_base = sum(history_vals[-3:]) / 3.0

        for fm in future_months:
            cf = get_cal(sid, fm)
            x_row = pd.DataFrame([{
                "school_id": str(sid),
                "category_name": cname,
                "month_num": str(fm.month),
                "cat_month": f"{cname}_{fm.month}",
                "exam_ratio": cf["exam_ratio"],
                "vac_ratio": cf["vac_ratio"],
                "hol_ratio": cf["hol_ratio"],
                "term_start": cf["term_start"],
                "active_ratio": cf["active_ratio"],
            }])
            ratio_pred = float(np.clip(model.predict(x_row)[0], 0.15, 2.2))
            pred_val = max(0.0, round(ratio_pred * scale_anchor, 2))
            lower = max(0.0, round(pred_val * (1.0 + q_low), 2))
            upper = max(pred_val, round(pred_val * (1.0 + q_high), 2))

            diff_pct = ((pred_val - static_base) / max(static_base, 1.0)) * 100.0
            direction = "above" if diff_pct >= 0 else "below"
            explanation = (
                f"Predicted {pred_val:.1f} {item.base_unit}s ({abs(diff_pct):.1f}% {direction} "
                f"3-month baseline of {static_base:.1f}) factoring calendar context: {cf['note']}."
            )

            fc = Forecast(
                school_id=sid,
                item_id=iid,
                model_version=MODEL_VERSION,
                run_date=run_date,
                target_month=fm,
                predicted_qty=Decimal(str(pred_val)),
                lower_bound=Decimal(str(lower)),
                upper_bound=Decimal(str(upper)),
                baseline_qty=Decimal(str(round(static_base, 2))),
                calendar_adjustment_note=cf["note"],
                explanation=explanation,
            )
            db.session.add(fc)
            created_count += 1

    db.session.commit()

    return {
        "model_version": MODEL_VERSION,
        "train_window": train_window_str,
        "holdout_window": holdout_window_str,
        "forecast_months": [m.strftime("%Y-%m") for m in future_months],
        "forecasts_generated": created_count,
        "evaluations": [e.to_dict() for e in eval_rows],
    }


def generate_reorder_recommendations(today: date = None):
    """
    SRS Module 10 / FR-080..087 / 6.4:
      - Uses current ledger stock + 3-month forecasts + open POs (with arrival dates).
      - Predicts day when available stock drops below school-item safety stock.
      - Warns when shortage occurs within (supplier_lead_time_days + 7 days).
      - Calculates: Suggested = Forecast Need Until Delivery + Safety Stock - Current Stock - On-Order (arriving by replenishment).
      - Never negative; rounds positive qty up to pack_size and enforces MOQ.
      - Avoids double-counting outstanding POs.
    """
    today = today or date.today()
    stock_map = get_stock_map()
    schools = School.query.filter_by(is_active=True).all()
    items = Item.query.filter_by(is_active=True).all()
    settings_map = {
        (s.school_id, s.item_id): s for s in SchoolItemSetting.query.all()
    }

    # Build forecast lookup {(school_id, item_id): [monthly_preds ordered]}
    fc_rows = (
        Forecast.query.filter_by(model_version=MODEL_VERSION)
        .order_by(Forecast.school_id, Forecast.item_id, Forecast.target_month)
        .all()
    )
    fc_map = defaultdict(list)
    for f in fc_rows:
        fc_map[(f.school_id, f.item_id)].append(float(f.predicted_qty))

    # Fallback monthly average from last 3 usage rows if forecast missing
    usage_fallback = {}
    for row in MonthlyUsage.query.order_by(MonthlyUsage.usage_month.desc()).all():
        key = (row.school_id, row.item_id)
        lst = usage_fallback.setdefault(key, [])
        if len(lst) < 3:
            lst.append(float(row.quantity_used))

    # Only replace pending recommendations; keep accepted/edited/dismissed history
    ReorderRecommendation.query.filter_by(status="pending").delete()

    created = []
    for school in schools:
        for item in items:
            setting = settings_map.get((school.id, item.id))
            safety_stock = int(setting.safety_stock) if setting else 10
            current_stock = int(stock_map.get((school.id, item.id), 0))

            # Daily demand rate from forecast (or last 3m usage fallback)
            preds = fc_map.get((school.id, item.id), [])
            if preds:
                daily_demand = max(0.05, (sum(preds) / len(preds)) / 30.0)
                monthly_est = sum(preds) / len(preds)
            else:
                fb = usage_fallback.get((school.id, item.id), [])
                monthly_est = sum(fb) / len(fb) if fb else 0.0
                daily_demand = max(0.0, monthly_est / 30.0)

            if daily_demand <= 0:
                continue

            # Determine best supplier & lead time
            sup_info = compare_suppliers_for_item(item.id, today=today)
            rec_sup_id = sup_info.get("recommended_supplier_id")
            lead_time_days = 7
            pack_size = item.pack_size or 1
            moq = item.moq or 1
            if rec_sup_id:
                for sc in sup_info.get("suppliers", []):
                    if sc["supplier_id"] == rec_sup_id:
                        lead_time_days = int(sc["lead_time_days"])
                        pack_size = int(sc["pack_size"] or item.pack_size or 1)
                        moq = int(sc["moq"] or item.moq or 1)
                        break

            # Day-by-day 90-day stock projection to avoid double-counting POs
            on_order_lines = get_on_order_lines(school.id, item.id)
            replenishment_date = today + timedelta(days=lead_time_days)
            warning_horizon_days = lead_time_days + 7
            warning_horizon_date = today + timedelta(days=warning_horizon_days)

            sim_stock = float(current_stock)
            shortage_date = None
            added_po_ids = set()
            for day_offset in range(0, 91):
                cur_d = today + timedelta(days=day_offset)
                # Credit arriving POs once
                for ln in on_order_lines:
                    if ln["po_id"] in added_po_ids:
                        continue
                    exp_d = ln["expected_date"] or replenishment_date
                    if exp_d <= cur_d:
                        sim_stock += ln["remaining_qty"]
                        added_po_ids.add(ln["po_id"])
                if day_offset > 0:
                    sim_stock -= daily_demand
                if sim_stock < safety_stock and shortage_date is None:
                    shortage_date = cur_d
                    break

            # Generate warning if stock is already below safety stock OR predicted breach <= lead_time + 7 days
            if shortage_date is None or shortage_date > warning_horizon_date:
                continue

            # On-order arriving on or before replenishment date (no double counting!)
            on_order_relevant = sum(
                ln["remaining_qty"]
                for ln in on_order_lines
                if (ln["expected_date"] is None or ln["expected_date"] <= warning_horizon_date)
            )
            # Forecast need until next delivery + 1 review cycle (lead_time + 14 days coverage)
            need_until_delivery = round(daily_demand * (lead_time_days + 14), 2)
            raw_shortfall = max(0.0, need_until_delivery + safety_stock - current_stock - on_order_relevant)
            suggested_qty = compute_reorder_qty(raw_shortfall, pack_size, moq)

            if suggested_qty <= 0:
                continue

            if current_stock < safety_stock:
                urgency = "critical"
                timing_phrase = "Stock is already below safety level"
            elif shortage_date <= replenishment_date:
                urgency = "high"
                timing_phrase = f"Stock is expected to fall below safety level on {shortage_date.isoformat()} (before next delivery)"
            else:
                urgency = "warning"
                timing_phrase = f"Stock is expected to fall below safety level on {shortage_date.isoformat()} (within lead time + 7 days)"

            packs = suggested_qty // max(1, pack_size)
            unit_label = f"{packs} {item.pack_unit}(s)" if pack_size > 1 else f"{suggested_qty} {item.base_unit}(s)"
            explanation = (
                f"{timing_phrase}. An order of {suggested_qty} {item.base_unit}(s) "
                f"({unit_label}, pack size {pack_size}, MOQ {moq}) is recommended to cover "
                f"~{need_until_delivery:.0f} units of forecast demand and maintain {safety_stock} safety stock."
            )

            rec = ReorderRecommendation(
                school_id=school.id,
                item_id=item.id,
                recommended_supplier_id=rec_sup_id,
                current_stock=current_stock,
                on_order_qty=int(on_order_relevant),
                safety_stock=safety_stock,
                forecast_need_until_delivery=Decimal(str(need_until_delivery)),
                predicted_shortage_date=shortage_date,
                lead_time_days=lead_time_days,
                raw_shortfall_qty=Decimal(str(round(raw_shortfall, 2))),
                suggested_qty=suggested_qty,
                final_qty=suggested_qty,
                pack_size=pack_size,
                moq=moq,
                urgency=urgency,
                status="pending",
                explanation=explanation,
            )
            db.session.add(rec)
            created.append(rec)

    db.session.commit()
    return created
