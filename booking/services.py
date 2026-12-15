"""
Seat-count logic.

MongoDB has no row locks, and Djongo does not use multi-document transactions,
so two people booking the last seat at the same moment could both succeed if the
code did "read sold, add quantity, save". Instead we use optimistic concurrency
(compare-and-set): the UPDATE only succeeds if `sold` still has the value we
read. If another request changed it first, the update matches 0 documents and
we re-read and retry.
"""
from .models import TicketTier

MAX_ATTEMPTS = 5


def adjust_sold(tier_id, delta):
    """
    Atomically change TicketTier.sold by `delta` (positive = reserve seats,
    negative = release seats). Returns True on success, False if the change is
    impossible (not enough seats / below zero) or the tier kept changing.
    """
    for _ in range(MAX_ATTEMPTS):
        tier = TicketTier.objects.get(pk=tier_id)
        new_sold = tier.sold + delta
        if new_sold < 0 or new_sold > tier.capacity:
            return False
        # Compare-and-set: only update if nobody else changed `sold` meanwhile.
        if TicketTier.objects.filter(pk=tier_id, sold=tier.sold).update(sold=new_sold):
            return True
    return False
