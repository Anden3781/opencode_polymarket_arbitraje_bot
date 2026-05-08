from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    mode: str = field(
        default_factory=lambda: os.getenv("MODE", "test").lower()
    )
    min_profit_cents: float = field(
        default_factory=lambda: float(os.getenv("MIN_PROFIT_CENTS", "0.01"))
    )
    max_position_size: float = field(
        default_factory=lambda: float(os.getenv("MAX_POSITION_SIZE", "10"))
    )
    max_capital: float = field(
        default_factory=lambda: float(os.getenv("MAX_CAPITAL", "10"))
    )
    ws_reconnect_delay: int = field(
        default_factory=lambda: int(os.getenv("WEBSOCKET_RECONNECT_DELAY", "5"))
    )
    log_level: str = field(
        default_factory=lambda: os.getenv("LOG_LEVEL", "INFO")
    )
    scan_interval_seconds: int = 30

    poly_private_key: str = field(
        default_factory=lambda: os.getenv("POLY_PRIVATE_KEY", "")
    )
    poly_address: str = field(
        default_factory=lambda: os.getenv("POLY_ADDRESS", "")
    )
    poly_api_key: str = field(
        default_factory=lambda: os.getenv("POLY_API_KEY", "")
    )
    poly_secret: str = field(
        default_factory=lambda: os.getenv("POLY_SECRET", "")
    )
    poly_passphrase: str = field(
        default_factory=lambda: os.getenv("POLY_PASSPHRASE", "")
    )
    funder_address: str = field(
        default_factory=lambda: os.getenv("FUNDER_ADDRESS", "")
    )
    signature_type: int = field(
        default_factory=lambda: int(os.getenv("SIGNATURE_TYPE", "0"))
    )
    relayer_api_key: str = field(
        default_factory=lambda: os.getenv("RELAYER_API_KEY", "")
    )
    relayer_api_key_address: str = field(
        default_factory=lambda: os.getenv("RELAYER_API_KEY_ADDRESS", "")
    )

    @property
    def is_trade_mode(self) -> bool:
        return self.mode == "trade"

    @property
    def is_test_mode(self) -> bool:
        return self.mode == "test"

    def validate_trade_mode(self):
        if not self.is_trade_mode:
            return
        missing = []
        if not self.poly_private_key:
            missing.append("POLY_PRIVATE_KEY")
        if not self.poly_address:
            missing.append("POLY_ADDRESS")
        if not self.poly_api_key:
            missing.append("POLY_API_KEY")
        if not self.poly_secret:
            missing.append("POLY_SECRET")
        if not self.poly_passphrase:
            missing.append("POLY_PASSPHRASE")
        if not self.funder_address:
            missing.append("FUNDER_ADDRESS")
        if missing:
            raise ValueError(
                f"Missing required env vars for trade mode: {', '.join(missing)}"
            )
