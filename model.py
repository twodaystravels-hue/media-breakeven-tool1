"""Media breakeven model. Pure functions, with no Streamlit code."""
from dataclasses import dataclass
from math import exp, inf, log

BASE_PRICE = 200  # daily price at which `reach` is quoted


@dataclass(frozen=True)
class Assumptions:
    nights: int = 14
    daily_cost: float = 90        # running cost per guest per day
    sensitivity: float = 1.2      # constant price elasticity, as a positive number
    first_guest_cost: float = 400  # media cost of the first guest
    reach: float = 1000           # most guests media could bring in at BASE_PRICE
    spaces: float = 1000          # spaces left on the ship


class Breakeven:
    """Media economics of one cruise at one daily price."""

    def __init__(self, price: float, a: Assumptions):
        self.guest_value = a.nights * (price - a.daily_cost)
        self.max_guests = a.reach * (price / BASE_PRICE) ** -a.sensitivity
        self.k = a.first_guest_cost * a.reach  # how slowly the curve flattens
        self.spaces = a.spaces

        # Spend at which the ship is full (never, if media can't fill it)
        self.full_at = (
            -self.k * log(1 - a.spaces / self.max_guests)
            if self.max_guests > a.spaces else inf
        )
        # Spend at which the next £1 earns exactly £1, ignoring ship size
        first_pound = self.guest_value * self.max_guests / self.k
        uncapped = self.k * log(first_pound) if first_pound > 1 else 0.0

        self.limit = min(uncapped, self.full_at)
        self.ship_is_full = 0 < self.limit == self.full_at
        self.profit_gone_at = self._profit_gone_at()

    def guests(self, spend: float) -> float:
        return min(self.spaces, self.max_guests * (1 - exp(-spend / self.k)))

    def earned(self, spend: float) -> float:
        """Contribution from media-driven guests, before paying for the media."""
        return self.guest_value * self.guests(spend)

    def left(self, spend: float) -> float:
        return self.earned(spend) - spend

    def next_pound(self, spend: float) -> float:
        """What one more £1 of media brings back."""
        if spend >= self.full_at:
            return 0.0
        return max(0.0, self.guest_value * self.max_guests / self.k * exp(-spend / self.k))

    def _profit_gone_at(self) -> float:
        """Spend at which media has used up everything it earned (bisection)."""
        if self.limit == 0:
            return 0.0
        low = self.limit
        high = self.guest_value * min(self.max_guests, self.spaces) + 1
        for _ in range(60):
            mid = (low + high) / 2
            if self.left(mid) > 0:
                low = mid
            else:
                high = mid
        return low
