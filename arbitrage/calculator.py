from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional

from api.clob import CLOBClient
from api.gamma import GammaClient
from models.market import ArbitrageOpportunity, GammaMarket, OrderBook
from utils.fees import calculate_total_fees, get_fee_rate
from utils.logger import setup_logger

logger = setup_logger(__name__)


class ArbitrageCalculator:
    def __init__(
        self,
        gamma_client: GammaClient,
        clob_client: CLOBClient,
        min_profit_cents: float = 0.01,
        max_position_size: float = 100.0,
        max_workers: int = 20,
    ):
        self.gamma = gamma_client
        self.clob = clob_client
        self.min_profit_cents = min_profit_cents
        self.max_position_size = max_position_size
        self.max_workers = max_workers

    def analyze_market(
        self, market: GammaMarket
    ) -> Optional[ArbitrageOpportunity]:
        if len(market.clob_token_ids) < 2:
            return None

        yes_token_id = market.clob_token_ids[0]
        no_token_id = market.clob_token_ids[1]
        yes_outcome = market.outcomes[0] if market.outcomes else "Yes"
        no_outcome = market.outcomes[1] if market.outcomes else "No"

        yes_book = self.clob.get_order_book(yes_token_id)
        no_book = self.clob.get_order_book(no_token_id)

        if not yes_book or not no_book:
            return None

        if not yes_book.asks or not no_book.asks:
            return None

        yes_best_ask = float(yes_book.asks[0].price)
        no_best_ask = float(no_book.asks[0].price)

        total_cost_per_pair = yes_best_ask + no_best_ask

        if total_cost_per_pair >= 1.0:
            return None

        fee_rate = get_fee_rate(market.tags[0] if market.tags else "other")

        shares = self.max_position_size
        total_investment = shares * total_cost_per_pair
        expected_payout = float(shares)

        total_fees = calculate_total_fees(
            shares, yes_best_ask, shares, no_best_ask, fee_rate
        )

        net_profit = expected_payout - total_investment - total_fees

        if net_profit < self.min_profit_cents:
            return None

        net_profit_pct = (net_profit / total_investment) * 100 if total_investment > 0 else 0

        return ArbitrageOpportunity(
            market_question=market.question,
            condition_id=market.condition_id,
            yes_token_id=yes_token_id,
            no_token_id=no_token_id,
            yes_best_ask=yes_best_ask,
            no_best_ask=no_best_ask,
            total_cost_per_pair=total_cost_per_pair,
            shares=shares,
            total_investment=round(total_investment, 5),
            expected_payout=expected_payout,
            total_fees=round(total_fees, 5),
            net_profit=round(net_profit, 5),
            net_profit_pct=round(net_profit_pct, 4),
            timestamp=str(int(time.time())),
        )

    def scan_markets(
        self, markets: list[GammaMarket]
    ) -> list[ArbitrageOpportunity]:
        opportunities = []
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            fut_to_market = {
                executor.submit(self.analyze_market, m): m for m in markets
            }
            for fut in as_completed(fut_to_market):
                market = fut_to_market[fut]
                try:
                    opp = fut.result()
                    if opp:
                        opportunities.append(opp)
                        logger.info(
                            f"Arbitrage found: {market.question[:60]}... "
                            f"Profit: ${opp.net_profit:.4f} "
                            f"({opp.net_profit_pct:.2f}%)"
                        )
                except Exception as e:
                    logger.debug(f"Error analyzing market {market.id}: {e}")
                    continue
        return opportunities

    def analyze_from_orderbooks(
        self,
        market: GammaMarket,
        yes_orderbook: OrderBook,
        no_orderbook: OrderBook,
    ) -> Optional[ArbitrageOpportunity]:
        if not yes_orderbook.asks or not no_orderbook.asks:
            return None

        yes_best_ask = float(yes_orderbook.asks[0].price)
        no_best_ask = float(no_orderbook.asks[0].price)

        total_cost_per_pair = yes_best_ask + no_best_ask

        if total_cost_per_pair >= 1.0:
            return None

        fee_rate = get_fee_rate(market.tags[0] if market.tags else "other")

        shares = self.max_position_size
        total_investment = shares * total_cost_per_pair
        expected_payout = float(shares)

        total_fees = calculate_total_fees(
            shares, yes_best_ask, shares, no_best_ask, fee_rate
        )

        net_profit = expected_payout - total_investment - total_fees

        if net_profit < self.min_profit_cents:
            return None

        net_profit_pct = (net_profit / total_investment) * 100 if total_investment > 0 else 0

        yes_token_id = yes_orderbook.asset_id
        return ArbitrageOpportunity(
            market_question=market.question,
            condition_id=market.condition_id,
            yes_token_id=yes_token_id,
            no_token_id=no_orderbook.asset_id,
            yes_best_ask=yes_best_ask,
            no_best_ask=no_best_ask,
            total_cost_per_pair=total_cost_per_pair,
            shares=shares,
            total_investment=round(total_investment, 5),
            expected_payout=expected_payout,
            total_fees=round(total_fees, 5),
            net_profit=round(net_profit, 5),
            net_profit_pct=round(net_profit_pct, 4),
            timestamp=str(int(time.time())),
        )
