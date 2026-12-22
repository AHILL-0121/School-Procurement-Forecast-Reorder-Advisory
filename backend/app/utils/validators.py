import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

# Indian GSTIN format: 2 digits + 5 uppercase letters + 4 digits + 1 uppercase letter + 1 alnum + Z + 1 alnum
GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_gstin(gstin: str) -> bool:
    if not gstin:
        return True
    return bool(GSTIN_PATTERN.match(gstin.strip().upper()))


def validate_email(email: str) -> bool:
    if not email:
        return True
    return bool(EMAIL_PATTERN.match(email.strip()))


def parse_decimal(value, field_name="value", min_value=None, allow_none=False):
    if value is None or value == "":
        if allow_none:
            return None
        raise ValueError(f"{field_name} is required")
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(f"{field_name} must be a valid decimal number")
    if dec.is_nan() or dec.is_infinite():
        raise ValueError(f"{field_name} must be a finite number")
    if min_value is not None and dec < Decimal(str(min_value)):
        raise ValueError(f"{field_name} must be >= {min_value}")
    return dec


def parse_int(value, field_name="value", min_value=None, max_value=None, allow_none=False):
    if value is None or value == "":
        if allow_none:
            return None
        raise ValueError(f"{field_name} is required")
    try:
        num = int(value)
    except (ValueError, TypeError):
        raise ValueError(f"{field_name} must be a valid integer")
    if min_value is not None and num < min_value:
        raise ValueError(f"{field_name} must be >= {min_value}")
    if max_value is not None and num > max_value:
        raise ValueError(f"{field_name} must be <= {max_value}")
    return num


def parse_date(value, field_name="date", allow_none=False):
    if value is None or value == "":
        if allow_none:
            return None
        raise ValueError(f"{field_name} is required")
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    s = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"{field_name} must be in YYYY-MM-DD format")


def parse_month(value):
    if value is None or str(value).strip() == "":
        raise ValueError("Month is required")
    s = str(value).strip()
    for fmt in ("%Y-%m", "%Y-%m-%d", "%b-%Y", "%B %Y", "%m/%Y"):
        try:
            dt = datetime.strptime(s, fmt)
            return date(dt.year, dt.month, 1)
        except ValueError:
            continue
    raise ValueError(f"Invalid month format '{s}'. Expected YYYY-MM.")


def safe_filename_ext(filename: str) -> str:
    if not filename or "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].lower().strip()


def compute_reorder_qty(raw_shortfall: float, pack_size: int, moq: int) -> int:
    """
    SRS 6.4 / A.5:
    If raw requirement <= 0, return 0 (never round up to MOQ).
    Otherwise ceil to pack_size multiple, then enforce MOQ.
    """
    import math

    if raw_shortfall <= 0:
        return 0
    ps = max(1, int(pack_size or 1))
    m = max(1, int(moq or 1))
    rounded = math.ceil(raw_shortfall / ps) * ps
    if rounded < m:
        # Ensure MOQ also respects pack multiple if needed
        rounded = math.ceil(m / ps) * ps
    return int(rounded)
