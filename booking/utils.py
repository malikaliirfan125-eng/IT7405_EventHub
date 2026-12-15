"""Small helpers shared by models, forms and template filters."""
from decimal import ROUND_HALF_UP, Decimal


def format_bhd(fils):
    """Format an integer amount in fils as Bahraini dinars: 12500 -> 'BHD 12.500'."""
    try:
        fils = int(fils or 0)
    except (TypeError, ValueError):
        return ""
    return f"BHD {fils // 1000}.{fils % 1000:03d}"


def bhd_to_fils(value):
    """Convert a Decimal amount in BHD to an integer number of fils (1 BHD = 1000 fils)."""
    return int((Decimal(value) * 1000).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
