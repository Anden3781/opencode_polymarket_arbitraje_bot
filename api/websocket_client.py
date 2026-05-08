from __future__ import annotations

import asyncio
import json
from typing import Callable, Optional

import websockets

from utils.logger import setup_logger

logger = setup_logger(__name__)

WS_URL = "wss://ws-subscriptions-clob.polymarket.com/ws/market"


class MarketWebSocket:
    def __init__(
        self,
        on_book: Optional[Callable] = None,
        on_price_change: Optional[Callable] = None,
        on_last_trade: Optional[Callable] = None,
        on_best_bid_ask: Optional[Callable] = None,
        reconnect_delay: int = 5,
    ):
        self.ws_url = WS_URL
        self.on_book = on_book
        self.on_price_change = on_price_change
        self.on_last_trade = on_last_trade
        self.on_best_bid_ask = on_best_bid_ask
        self.reconnect_delay = reconnect_delay
        self.ws: Optional[websockets.WebSocketClientProtocol] = None
        self.subscribed_assets: set[str] = set()
        self._pending_subscriptions: set[str] = set()
        self._running = False

    async def connect(self):
        self._running = True
        while self._running:
            try:
                async with websockets.connect(
                    self.ws_url, ping_interval=10, ping_timeout=5
                ) as ws:
                    self.ws = ws
                    logger.info("WebSocket connected")

                    all_assets = self.subscribed_assets | self._pending_subscriptions
                    if all_assets:
                        self.subscribed_assets = all_assets
                        self._pending_subscriptions.clear()
                        await self._subscribe(list(all_assets))

                    await self._message_loop()
            except websockets.ConnectionClosed:
                logger.debug("WS disconnected, reconnecting...")
                await asyncio.sleep(self.reconnect_delay)
            except asyncio.TimeoutError:
                logger.debug("WS timeout, reconnecting...")
                await asyncio.sleep(self.reconnect_delay)
            except Exception as e:
                if self._running:
                    logger.debug(f"WS error: {e}, reconnecting...")
                    await asyncio.sleep(self.reconnect_delay)

    async def disconnect(self):
        self._running = False
        if self.ws:
            await self.ws.close()

    async def subscribe(self, asset_ids: list[str], initial_dump: bool = False):
        new_ids = [aid for aid in asset_ids if aid not in self.subscribed_assets
                   and aid not in self._pending_subscriptions]
        if not new_ids:
            return

        if self.ws and self.ws.state.name == 'OPEN':
            self.subscribed_assets.update(new_ids)
            await self._subscribe(new_ids, initial_dump)
        else:
            self._pending_subscriptions.update(new_ids)
            logger.debug(f"Queued {len(new_ids)} tokens for later subscription")

    async def unsubscribe(self, asset_ids: list[str]):
        for aid in asset_ids:
            self.subscribed_assets.discard(aid)
            self._pending_subscriptions.discard(aid)
        if self.ws and self.ws.open:
            msg = {"operation": "unsubscribe", "assets_ids": asset_ids}
            await self.ws.send(json.dumps(msg))

    async def _subscribe(self, asset_ids: list[str], initial_dump: bool = False):
        msg = {
            "assets_ids": asset_ids,
            "type": "market",
            "initial_dump": initial_dump,
            "custom_feature_enabled": True,
        }
        await self.ws.send(json.dumps(msg))
        logger.info(f"Subscribed to {len(asset_ids)} assets via WS")

    async def _message_loop(self):
        async for message in self.ws:
            if not self._running:
                break
            try:
                if message == "PONG":
                    continue
                data = json.loads(message)
                await self._handle_message(data)
            except json.JSONDecodeError:
                if message == "PING":
                    await self.ws.send("PONG")
                continue
            except Exception as e:
                logger.error(f"WS msg error: {e}")

    async def _handle_message(self, data: dict):
        event_type = data.get("event_type", "")
        if event_type == "book" and self.on_book:
            await self._safe_call(self.on_book, data)
        elif event_type == "price_change" and self.on_price_change:
            await self._safe_call(self.on_price_change, data)
        elif event_type == "last_trade_price" and self.on_last_trade:
            await self._safe_call(self.on_last_trade, data)
        elif event_type == "best_bid_ask" and self.on_best_bid_ask:
            await self._safe_call(self.on_best_bid_ask, data)

    async def _safe_call(self, func: Callable, data: dict):
        try:
            if asyncio.iscoroutinefunction(func):
                await func(data)
            else:
                func(data)
        except Exception as e:
            logger.error(f"Callback error: {e}")
