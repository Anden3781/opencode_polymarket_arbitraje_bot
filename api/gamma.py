from __future__ import annotations

import json
import time
from typing import Optional

import requests

from models.market import GammaMarket
from utils.logger import setup_logger

logger = setup_logger(__name__)

GAMMA_API_BASE = "https://gamma-api.polymarket.com"


class GammaClient:
    def __init__(self, base_url: str = GAMMA_API_BASE):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "PolymarketArbBot/1.0"})

    def get_active_markets(
        self,
        limit: int = 100,
        offset: int = 0,
        tag_id: Optional[int] = None,
        order: str = "volume_24hr",
    ) -> list[GammaMarket]:
        params = {
            "active": "true",
            "closed": "false",
            "limit": limit,
            "offset": offset,
            "order": order,
            "ascending": "false",
        }
        if tag_id is not None:
            params["tag_id"] = tag_id

        try:
            resp = self.session.get(
                f"{self.base_url}/markets", params=params, timeout=15
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            logger.error(f"Failed to fetch markets: {e}")
            return []

        markets = []
        for item in data:
            try:
                outcomes_raw = item.get("outcomes", "[]")
                if isinstance(outcomes_raw, str):
                    outcomes = json.loads(outcomes_raw)
                else:
                    outcomes = outcomes_raw

                clob_raw = item.get("clobTokenIds", "[]")
                if isinstance(clob_raw, str):
                    clob_token_ids = json.loads(clob_raw)
                else:
                    clob_token_ids = clob_raw

                market = GammaMarket(
                    id=str(item.get("id", "")),
                    question=item.get("question", ""),
                    slug=item.get("slug", ""),
                    condition_id=item.get("conditionId", ""),
                    outcomes=outcomes,
                    clob_token_ids=clob_token_ids,
                    tags=item.get("tags", []),
                    volume=float(item.get("volume", 0) or 0),
                    volume_24hr=float(item.get("volume24hr", 0) or 0),
                    liquidity=float(item.get("liquidity", 0) or 0),
                    active=item.get("active", False),
                    closed=item.get("closed", False),
                )
                markets.append(market)
            except Exception as e:
                logger.warning(f"Failed to parse market {item.get('id')}: {e}")
                continue

        return markets

    def get_all_active_markets(self, tag_id: Optional[int] = None) -> list[GammaMarket]:
        all_markets = []
        offset = 0
        limit = 100

        while True:
            batch = self.get_active_markets(
                limit=limit, offset=offset, tag_id=tag_id
            )
            if not batch:
                break
            all_markets.extend(batch)
            if len(batch) < limit:
                break
            offset += limit
            time.sleep(0.1)

        logger.info(f"Fetched {len(all_markets)} active markets")
        return all_markets

    def get_market_by_condition(self, condition_id: str) -> Optional[GammaMarket]:
        try:
            resp = self.session.get(
                f"{self.base_url}/markets",
                params={"condition_id": condition_id},
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
            if data:
                item = data[0]
                outcomes_raw = item.get("outcomes", "[]")
                if isinstance(outcomes_raw, str):
                    outcomes = json.loads(outcomes_raw)
                else:
                    outcomes = outcomes_raw

                clob_raw = item.get("clobTokenIds", "[]")
                if isinstance(clob_raw, str):
                    clob_token_ids = json.loads(clob_raw)
                else:
                    clob_token_ids = clob_raw

                return GammaMarket(
                    id=str(item.get("id", "")),
                    question=item.get("question", ""),
                    slug=item.get("slug", ""),
                    condition_id=item.get("conditionId", ""),
                    outcomes=outcomes,
                    clob_token_ids=clob_token_ids,
                    tags=item.get("tags", []),
                    volume=float(item.get("volume", 0) or 0),
                    volume_24hr=float(item.get("volume24hr", 0) or 0),
                    liquidity=float(item.get("liquidity", 0) or 0),
                    active=item.get("active", False),
                    closed=item.get("closed", False),
                )
        except Exception as e:
            logger.error(f"Failed to fetch market {condition_id}: {e}")
        return None
