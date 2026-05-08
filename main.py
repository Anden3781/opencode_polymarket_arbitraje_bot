from __future__ import annotations

import asyncio
import json
import time

from api.clob import CLOBClient
from api.gamma import GammaClient
from api.websocket_client import MarketWebSocket
from arbitrage.executor import ArbitrageExecutor
from config import Settings
from models.market import ArbitrageOpportunity
from utils.fees import calculate_total_fees
from utils.logger import setup_logger

logger = setup_logger(__name__)

ASSET_CONFIGS = [
    {"name": "BTC",  "slug_prefix": "btc"},
    {"name": "ETH",  "slug_prefix": "eth"},
    {"name": "SOL",  "slug_prefix": "sol"},
]
DURATIONS = ["5m", "15m"]


def find_window_timestamps() -> list[int]:
    now = int(time.time())
    found = set()
    for dur_min in [5, 15]:
        rem = now % (dur_min * 60)
        current_end = now - rem
        next_end = current_end + (dur_min * 60)
        found.add(current_end)
        found.add(next_end)
    return sorted(found)


class LiveMarket:
    def __init__(self, name: str, slug: str, condition_id: str,
                 up_token: str, down_token: str):
        self.name = name
        self.slug = slug
        self.condition_id = condition_id
        self.up_token = up_token
        self.down_token = down_token
        self.up_ask = 0.0
        self.down_ask = 0.0
        self.up_bid = 0.0
        self.down_bid = 0.0
        self.up_ask_size = 0.0
        self.down_ask_size = 0.0
        self.fee_rate = 0.04
        self.accepting_orders = True

    def update_price(self, token_id: str, bid: float, ask: float):
        if token_id == self.up_token:
            self.up_bid = bid
            if ask > 0:
                self.up_ask = ask
            return True
        if token_id == self.down_token:
            self.down_bid = bid
            if ask > 0:
                self.down_ask = ask
            return True
        return False

    def update_size(self, token_id: str, price: float, size: float, side: str):
        if token_id == self.up_token:
            if side == "BUY" and abs(price - self.up_ask) < 0.001:
                self.up_ask_size = size
            return True
        if token_id == self.down_token:
            if side == "BUY" and abs(price - self.down_ask) < 0.001:
                self.down_ask_size = size
            return True
        return False

    def cost(self) -> float:
        return self.up_ask + self.down_ask

    def is_reasonable(self) -> bool:
        return 0.02 <= self.up_ask <= 0.98 and 0.02 <= self.down_ask <= 0.98

    def max_affordable_shares(self, capital: float) -> int:
        c = self.cost()
        if c <= 0:
            return 0
        return int(capital / c)

    def check_arb(self, capital: float, min_profit: float, max_shares: float = 100) -> ArbitrageOpportunity | None:
        if not self.accepting_orders:
            return None
        if self.up_ask <= 0 or self.down_ask <= 0:
            return None
        if not self.is_reasonable():
            return None

        shares = min(self.max_affordable_shares(capital), max_shares)
        if shares < 1:
            return None
        if self.up_ask_size < shares or self.down_ask_size < shares:
            return None
        c = self.cost()
        if c >= 1.0:
            return None
        inv = shares * c
        payout = float(shares)
        fees = calculate_total_fees(shares, self.up_ask, shares, self.down_ask, self.fee_rate)
        profit = payout - inv - fees
        if profit < min_profit:
            return None
        pct = (profit / inv) * 100 if inv > 0 else 0
        return ArbitrageOpportunity(
            market_question=self.name,
            condition_id=self.condition_id,
            yes_token_id=self.up_token,
            no_token_id=self.down_token,
            yes_best_ask=self.up_ask,
            no_best_ask=self.down_ask,
            total_cost_per_pair=c,
            shares=shares,
            total_investment=round(inv, 5),
            expected_payout=payout,
            total_fees=round(fees, 5),
            net_profit=round(profit, 5),
            net_profit_pct=round(pct, 4),
            timestamp=str(int(time.time())),
        )


class ArbitrageBot:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.gamma = GammaClient()
        self.clob = CLOBClient()
        self.executor = ArbitrageExecutor(mode=settings.mode)
        self.ws: MarketWebSocket | None = None
        self.markets: list[LiveMarket] = []
        self._running = False

        if settings.mode == "trade":
            if not all([settings.poly_api_key, settings.poly_secret, settings.poly_passphrase]):
                logger.error("Missing L2 API credentials. Cannot start in trade mode.")
                raise SystemExit(1)
            self.executor.init_client(
                private_key=settings.poly_private_key,
                funder=settings.funder_address,
                creds={
                    "api_key": settings.poly_api_key,
                    "api_secret": settings.poly_secret,
                    "api_passphrase": settings.poly_passphrase,
                },
                signature_type=settings.signature_type,
            )
            logger.info("CLOB client initialized for trade mode")

    async def start(self):
        self._running = True
        logger.info(f"Mode: {self.settings.mode.upper()} | "
                     f"Capital: ${self.settings.max_capital:.2f} | "
                     f"Max shares/trade: {self.settings.max_position_size:.0f} | "
                     f"Min profit: ${self.settings.min_profit_cents:.2f}")

        self.ws = MarketWebSocket(
            on_best_bid_ask=self._on_bba,
            on_price_change=self._on_pc,
            reconnect_delay=self.settings.ws_reconnect_delay,
        )

        ws_task = asyncio.create_task(self.ws.connect())
        await asyncio.sleep(1)
        await self._discover_markets()

        all_tokens = []
        for m in self.markets:
            all_tokens.extend([m.up_token, m.down_token])
        if all_tokens:
            await self.ws.subscribe(all_tokens)
            logger.info(f"Subscribed to {len(all_tokens)} tokens")

        if not self.markets:
            logger.warning("No markets found yet, retrying in 30s...")

        asyncio.create_task(self._rediscover_loop())
        await ws_task

    async def stop(self):
        self._running = False
        if self.ws:
            await self.ws.disconnect()

    async def _discover_markets(self):
        timestamps = find_window_timestamps()
        self.markets.clear()
        seen = set()

        for asset in ASSET_CONFIGS:
            for dur in DURATIONS:
                for ts in timestamps:
                    slug = f"{asset['slug_prefix']}-updown-{dur}-{ts}"
                    if slug in seen:
                        continue
                    seen.add(slug)

                    try:
                        resp = await asyncio.get_event_loop().run_in_executor(
                            None,
                            lambda s=slug: self.gamma.session.get(
                                f"{self.gamma.base_url}/events",
                                params={"slug": s},
                                timeout=10,
                            ),
                        )
                        if resp.status_code != 200 or not resp.json():
                            continue
                        ev = resp.json()[0]
                        ev_markets = ev.get("markets", [])
                        if not ev_markets:
                            continue
                        em = ev_markets[0]
                        if not em.get("acceptingOrders", True):
                            continue

                        r = em.get("clobTokenIds", "[]")
                        tokens = json.loads(r) if isinstance(r, str) else r
                        if len(tokens) < 2:
                            continue

                        lm = LiveMarket(
                            name=f"{asset['name']} {dur}",
                            slug=slug,
                            condition_id=em["conditionId"],
                            up_token=tokens[0],
                            down_token=tokens[1],
                        )

                        ob1 = await asyncio.get_event_loop().run_in_executor(
                            None, self.clob.get_order_book, tokens[0]
                        )
                        ob2 = await asyncio.get_event_loop().run_in_executor(
                            None, self.clob.get_order_book, tokens[1]
                        )

                        if ob1 and ob1.asks:
                            lm.up_ask = float(ob1.asks[0].price)
                            lm.up_ask_size = float(ob1.asks[0].size)
                        if ob2 and ob2.asks:
                            lm.down_ask = float(ob2.asks[0].price)
                            lm.down_ask_size = float(ob2.asks[0].size)

                        fee_resp = await asyncio.get_event_loop().run_in_executor(
                            None, self.clob.get_fee_rate, tokens[0]
                        )
                        if fee_resp:
                            try:
                                lm.fee_rate = float(fee_resp)
                            except (ValueError, TypeError):
                                pass

                        if lm.up_ask > 0 and lm.down_ask > 0:
                            existing = any(m.condition_id == lm.condition_id for m in self.markets)
                            if not existing:
                                self.markets.append(lm)
                                logger.info(
                                    f"Tracking {lm.name} | "
                                    f"Up={lm.up_ask:.4f}({lm.up_ask_size:.1f}) "
                                    f"Down={lm.down_ask:.4f}({lm.down_ask_size:.1f}) "
                                    f"Cost={lm.cost():.4f}"
                                )
                    except Exception:
                        continue

    async def _rediscover_loop(self):
        while self._running:
            await asyncio.sleep(60)
            try:
                old_count = len(self.markets)
                await self._discover_markets()
                new_tokens = []
                for m in self.markets:
                    new_tokens.extend([m.up_token, m.down_token])
                if len(self.markets) != old_count:
                    await self.ws.subscribe(new_tokens)
                    if self.markets:
                        logger.info(f"Rediscovered {len(self.markets)} markets")
            except Exception as e:
                logger.debug(f"Rediscovery error: {e}")

    async def _on_bba(self, data: dict):
        token_id = data.get("asset_id", "")
        bid = float(data.get("best_bid", "0"))
        ask = float(data.get("best_ask", "0"))
        if bid == 0 and ask == 0:
            return
        for lm in self.markets:
            if lm.update_price(token_id, bid, ask):
                opp = lm.check_arb(
                    capital=self.settings.max_capital,
                    min_profit=self.settings.min_profit_cents,
                    max_shares=self.settings.max_position_size,
                )
                if opp:
                    logger.info(
                        f"[ARB] {lm.name} | "
                        f"Up={lm.up_ask:.4f} Down={lm.down_ask:.4f} | "
                        f"Sizes={lm.up_ask_size:.0f}/{lm.down_ask_size:.0f} | "
                        f"Cost={lm.cost():.4f} | "
                        f"Shares={opp.shares:.0f} | "
                        f"Profit=${opp.net_profit:.4f} ({opp.net_profit_pct:.2f}%)"
                    )
                    self.executor.execute(opp)
                break

    async def _on_pc(self, data: dict):
        for ch in data.get("price_changes", []):
            tid = ch.get("asset_id", "")
            side = ch.get("side", "")
            price = float(ch.get("price", "0"))
            size = float(ch.get("size", "0"))
            bb = ch.get("best_bid")
            ba = ch.get("best_ask")

            for lm in self.markets:
                if lm.up_token != tid and lm.down_token != tid:
                    continue
                if bb is not None and ba is not None:
                    lm.update_price(tid, float(bb), float(ba))
                if side == "BUY":
                    lm.update_size(tid, price, size, side)
                break


def main():
    s = Settings()
    setup_logger(__name__, s.log_level)
    bot = ArbitrageBot(s)
    try:
        asyncio.run(bot.start())
    except KeyboardInterrupt:
        logger.info("Shutting down...")


if __name__ == "__main__":
    main()
