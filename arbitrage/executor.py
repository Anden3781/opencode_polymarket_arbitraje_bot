from __future__ import annotations

import time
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
        self._client = None

    def init_client(self, private_key: str, funder: str, creds: dict, signature_type: int):
        from py_clob_client_v2 import ClobClient
        from py_clob_client_v2.clob_types import ApiCreds

        api_creds = ApiCreds(
            api_key=creds["api_key"],
            api_secret=creds["api_secret"],
            api_passphrase=creds["api_passphrase"],
        )
        self._client = ClobClient(
            host="https://clob.polymarket.com",
            chain_id=137,
            key=private_key,
            creds=api_creds,
            signature_type=signature_type,
            funder=funder,
        )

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
        logger.info(f"Executing arbitrage: {opp.market_question}")
        logger.info(f"  BUY YES: {opp.shares:.0f} x ${opp.yes_best_ask:.4f} = ${opp.shares * opp.yes_best_ask:.2f}")
        logger.info(f"  BUY NO:  {opp.shares:.0f} x ${opp.no_best_ask:.4f} = ${opp.shares * opp.no_best_ask:.2f}")
        logger.info(f"  NET PROFIT: ${opp.net_profit:.4f} ({opp.net_profit_pct:.2f}%)")

        if self._client is None:
            logger.error("CLOB client not initialized. Call init_client() first.")
            return False

        try:
            from py_clob_client_v2.clob_types import OrderArgsV2, PartialCreateOrderOptions

            tick_size = "0.01"
            neg_risk = False

            for label, token_id, price in [
                ("YES", opp.yes_token_id, opp.yes_best_ask),
                ("NO", opp.no_token_id, opp.no_best_ask),
            ]:
                order = self._client.create_and_post_order(
                    OrderArgsV2(
                        token_id=token_id,
                        price=price,
                        size=opp.shares,
                        side="BUY",
                    ),
                    options=PartialCreateOrderOptions(
                        tick_size=tick_size,
                        neg_risk=neg_risk,
                    ),
                )
                logger.info(f"  {label} order placed: {order}")

            logger.info(f"ARBITRAGE EXECUTED SUCCESSFULLY")
            return True

        except Exception as e:
            logger.error(f"Failed to execute arbitrage: {e}")
            return False
