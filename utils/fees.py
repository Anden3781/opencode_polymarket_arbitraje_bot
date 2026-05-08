CATEGORY_FEE_RATES = {
    "crypto": 0.07,
    "sports": 0.03,
    "finance": 0.04,
    "politics": 0.04,
    "economics": 0.05,
    "culture": 0.05,
    "weather": 0.05,
    "other": 0.05,
    "general": 0.05,
    "mentions": 0.04,
    "tech": 0.04,
    "geopolitics": 0.0,
}

FALLBACK_FEE_RATE = 0.04


def get_fee_rate(category: str) -> float:
    return CATEGORY_FEE_RATES.get(category.lower(), FALLBACK_FEE_RATE)


def calculate_taker_fee(
    shares: float, price: float, fee_rate: float
) -> float:
    fee = shares * fee_rate * price * (1.0 - price)
    return round(fee, 5)


def calculate_total_fees(
    yes_shares: float,
    yes_price: float,
    no_shares: float,
    no_price: float,
    fee_rate: float,
) -> float:
    fee_yes = calculate_taker_fee(yes_shares, yes_price, fee_rate)
    fee_no = calculate_taker_fee(no_shares, no_price, fee_rate)
    return round(fee_yes + fee_no, 5)
