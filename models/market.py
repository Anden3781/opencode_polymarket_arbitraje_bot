from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Token:
    token_id: str
    outcome: str
    price: str
    best_bid: str
    best_ask: str


@dataclass
class CLOBMarketInfo:
    condition_id: str
    tokens: list[Token]
    tick_size: str
    min_order_size: str
    neg_risk: bool
    fee_rate: str
    fees_enabled: bool


@dataclass
class GammaMarket:
    id: str
    question: str
    slug: str
    condition_id: str
    outcomes: list[str]
    clob_token_ids: list[str]
    tags: list[str]
    volume: float
    volume_24hr: float
    liquidity: float
    active: bool
    closed: bool


@dataclass
class OrderBookLevel:
    price: str
    size: str


@dataclass
class OrderBook:
    market: str
    asset_id: str
    timestamp: str
    hash: str
    bids: list[OrderBookLevel]
    asks: list[OrderBookLevel]
    tick_size: str
    last_trade_price: str


@dataclass
class ArbitrageOpportunity:
    market_question: str
    condition_id: str
    yes_token_id: str
    no_token_id: str
    yes_best_ask: float
    no_best_ask: float
    total_cost_per_pair: float
    shares: float
    total_investment: float
    expected_payout: float
    total_fees: float
    net_profit: float
    net_profit_pct: float
    timestamp: str
