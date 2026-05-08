from __future__ import annotations

from typing import Optional

from models.market import ArbitrageOpportunity
from utils.logger import setup_logger
from rich.console import Console
from rich.table import Table

logger = setup_logger(__name__)
console = Console()


class ArbitrageExecutor:
    def __init__(self, mode: str = "test"):
        if mode not in ("test", "trade"):
            raise ValueError(f"Invalid mode: {mode}. Must be 'test' or 'trade'")
        self.mode = mode

    def execute(self, opportunity: ArbitrageOpportunity) -> bool:
        if self.mode == "test":
            return self._simulate(opportunity)
        else:
            return self._trade(opportunity)

    def _simulate(self, opp: ArbitrageOpportunity) -> bool:
        print("\n" + "=" * 80)
        print("  ARBITRAGE OPPORTUNITY DETECTED [TEST MODE]")
        print("=" * 80)

        table = Table(show_header=True, header_style="bold cyan")
        table.add_column("Field", style="bold yellow")
        table.add_column("Value", style="white")

        table.add_row("Market", opp.market_question)
        table.add_row("Condition ID", opp.condition_id)
        table.add_row("")
        table.add_row("[bold green]TRANSACTION 1: BUY YES", f"Token: {opp.yes_token_id[:16]}...")
        table.add_row("  Best Ask (Yes)", f"${opp.yes_best_ask:.4f}")
        table.add_row("  Shares to Buy", f"{opp.shares:.2f}")
        table.add_row("  Cost (Yes)", f"${opp.shares * opp.yes_best_ask:.4f}")
        table.add_row("")
        table.add_row("[bold green]TRANSACTION 2: BUY NO", f"Token: {opp.no_token_id[:16]}...")
        table.add_row("  Best Ask (No)", f"${opp.no_best_ask:.4f}")
        table.add_row("  Shares to Buy", f"{opp.shares:.2f}")
        table.add_row("  Cost (No)", f"${opp.shares * opp.no_best_ask:.4f}")
        table.add_row("")
        table.add_row("[bold]Total Investment", f"${opp.total_investment:.4f}")
        table.add_row("[bold]Expected Payout (if either wins)", f"${opp.expected_payout:.4f}")
        table.add_row("[bold]Total Fees", f"${opp.total_fees:.5f}")
        table.add_row("")
        table.add_row("[bold green]NET PROFIT", f"${opp.net_profit:.4f}")
        table.add_row("[bold green]ROI", f"{opp.net_profit_pct:.2f}%")

        console.print(table)
        print("=" * 80 + "\n")
        return True

    def _trade(self, opp: ArbitrageOpportunity) -> bool:
        logger.info(
            f"Executing arbitrage trade on: {opp.market_question[:60]}..."
        )
        logger.info(
            f"  Buy YES at ${opp.yes_best_ask:.4f} | "
            f"Buy NO at ${opp.no_best_ask:.4f} | "
            f"Profit: ${opp.net_profit:.4f}"
        )

        # NOTE: Actual order placement requires:
        #   1. L2 authentication headers (POLY_API_KEY, POLY_SECRET, POLY_PASSPHRASE)
        #   2. EIP-712 signed order payload for each leg
        #   3. Sufficient USDC balance
        #
        # The py-clob-client-v2 SDK handles this:
        #   from py_clob_client_v2 import ClobClient, OrderArgs, PartialCreateOrderOptions
        #   from py_clob_client_v2.order_builder.constants import BUY
        #
        #   client.create_and_post_order(
        #       OrderArgs(token_id=opp.yes_token_id, price=opp.yes_best_ask,
        #                 size=opp.shares, side=BUY),
        #       options=PartialCreateOrderOptions(tick_size="0.01", neg_risk=False),
        #   )
        #
        # This is a placeholder for the real implementation.
        logger.warning("Real trading mode requires SDK integration and authentication")
        return False
