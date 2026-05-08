from __future__ import annotations

from typing import Optional

import requests

from models.market import OrderBook, OrderBookLevel
from utils.logger import setup_logger

logger = setup_logger(__name__)

CLOB_API_BASE = "https://clob.polymarket.com"


class CLOBClient:
    def __init__(self, base_url: str = CLOB_API_BASE):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "PolymarketArbBot/1.0"})

    def get_order_book(self, token_id: str) -> Optional[OrderBook]:
        try:
            resp = self.session.get(
                f"{self.base_url}/book",
                params={"token_id": token_id},
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            logger.warning(f"Failed to fetch orderbook for {token_id}: {e}")
            return None

        try:
            bids = [
                OrderBookLevel(price=item["price"], size=item["size"])
                for item in data.get("bids", [])
            ]
            asks = [
                OrderBookLevel(price=item["price"], size=item["size"])
                for item in data.get("asks", [])
            ]
            return OrderBook(
                market=data.get("market", ""),
                asset_id=data.get("asset_id", ""),
                timestamp=data.get("timestamp", ""),
                hash=data.get("hash", ""),
                bids=bids,
                asks=asks,
                tick_size=data.get("tick_size", "0.01"),
                last_trade_price=data.get("last_trade_price", ""),
            )
        except Exception as e:
            logger.warning(f"Failed to parse orderbook for {token_id}: {e}")
            return None

    def get_fee_rate(self, token_id: str) -> Optional[str]:
        try:
            resp = self.session.get(
                f"{self.base_url}/fee-rate",
                params={"token_id": token_id},
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
            return data.get("fee_rate")
        except Exception as e:
            logger.warning(f"Failed to fetch fee rate for {token_id}: {e}")
            return None

    def get_midpoint_price(self, token_id: str) -> Optional[str]:
        try:
            resp = self.session.get(
                f"{self.base_url}/midpoint",
                params={"token_id": token_id},
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
            return data.get("midpoint")
        except Exception as e:
            logger.warning(f"Failed to fetch midpoint for {token_id}: {e}")
            return None

    def get_clob_market_info(self, condition_id: str) -> Optional[dict]:
        try:
            resp = self.session.get(
                f"{self.base_url}/market",
                params={"condition_id": condition_id},
                timeout=10,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.warning(f"Failed to fetch CLOB market info for {condition_id}: {e}")
            return None
