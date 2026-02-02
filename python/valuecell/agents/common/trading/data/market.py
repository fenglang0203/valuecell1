import asyncio
import itertools
from collections import defaultdict
from typing import List, Optional

from loguru import logger

from valuecell.agents.common.trading.models import (
    Candle,
    InstrumentRef,
    MarketSnapShotType,
)
from valuecell.agents.common.trading.utils import get_exchange_cls, normalize_symbol

from .interfaces import BaseMarketDataSource


def _is_exchange_connection_error(exc: BaseException) -> bool:
    """True if the exception indicates the exchange is unreachable (DNS/network)."""
    name = type(exc).__name__
    msg = str(exc)
    if name == "ExchangeNotAvailable" or "ExchangeNotAvailable" in (getattr(exc, "__module__", "") or ""):
        return True
    if name == "ClientConnectorError" or "ClientConnectorError" in (getattr(exc, "__module__", "") or ""):
        return True
    if "Cannot connect to host" in msg or "169.254." in msg or "Connect call failed" in msg:
        return True
    cause = getattr(exc, "__cause__", None)
    if cause is not None:
        return _is_exchange_connection_error(cause)
    return False


def _connection_error_hint(exc: BaseException) -> str:
    """Suggest checking DNS/VPN/hosts when link-local (169.254) appears."""
    msg = str(exc)
    if "169.254" in msg:
        return " (Tip: 169.254 is link-local; check DNS, /etc/hosts, VPN, or region restrictions for this exchange.)"
    return ""


class SimpleMarketDataSource(BaseMarketDataSource):
    """Generates synthetic candle data for each symbol or fetches via ccxt.pro.

    If `exchange_id` was provided at construction time and `ccxt.pro` is
    available, this class will attempt to fetch OHLCV data from the
    specified exchange. If any error occurs (missing library, unknown
    exchange, network error), it falls back to the built-in synthetic
    generator so the runtime remains functional in tests and offline.
    """

    def __init__(self, exchange_id: Optional[str] = None) -> None:
        if not exchange_id:
            self._exchange_id = "okx"
        else:
            self._exchange_id = exchange_id

    def _normalize_symbol(self, symbol: str) -> str:
        """Normalize symbol format for specific exchanges.

        For Hyperliquid: converts BTC-USDC to BTC/USDC:USDC (swap format)
        For other exchanges: converts BTC-USDC to BTC/USDC:USDC

        Args:
            symbol: Symbol in format 'BTC-USDC', 'ETH-USDT', etc.

        Returns:
            Normalized CCXT symbol for the specific exchange
        """
        # Replace dash with slash
        base_symbol = symbol.replace("-", "/")

        # For most exchanges (especially those requiring settlement currency)
        if ":" not in base_symbol:
            parts = base_symbol.split("/")
            if len(parts) == 2:
                # Add settlement currency (e.g., BTC/USDC -> BTC/USDC:USDC)
                base_symbol = f"{parts[0]}/{parts[1]}:{parts[1]}"

        return base_symbol

    async def get_recent_candles(
        self, symbols: List[str], interval: str, lookback: int
    ) -> List[Candle]:
        async def _fetch_and_process(symbol: str) -> List[Candle]:
            # instantiate exchange class by name (e.g., ccxtpro.kraken)
            exchange_cls = get_exchange_cls(self._exchange_id)
            exchange = exchange_cls(
                {"newUpdates": False, "aiohttp_trust_env": True}
            )

            symbol_candles: List[Candle] = []
            normalized_symbol = self._normalize_symbol(symbol)
            try:
                try:
                    # ccxt.pro uses async fetch_ohlcv with normalized symbol
                    raw = await exchange.fetch_ohlcv(
                        normalized_symbol,
                        timeframe=interval,
                        since=None,
                        limit=lookback,
                    )
                finally:
                    try:
                        await exchange.close()
                    except Exception:
                        pass

                # raw is list of [ts, open, high, low, close, volume]
                for row in raw:
                    ts, open_v, high_v, low_v, close_v, vol = row
                    symbol_candles.append(
                        Candle(
                            ts=int(ts),
                            instrument=InstrumentRef(
                                symbol=symbol,
                                exchange_id=self._exchange_id,
                                # quote_ccy="USD",
                            ),
                            open=float(open_v),
                            high=float(high_v),
                            low=float(low_v),
                            close=float(close_v),
                            volume=float(vol),
                            interval=interval,
                        )
                    )
                return symbol_candles
            except Exception as exc:
                hint = _connection_error_hint(exc) if _is_exchange_connection_error(exc) else ""
                logger.warning(
                    "Failed to fetch candles for {} (normalized: {}) from {}, data interval is {}, return empty candles. Error: {}{}",
                    symbol,
                    normalized_symbol,
                    self._exchange_id,
                    interval,
                    exc,
                    hint,
                )
                return []

        # Run fetch for each symbol concurrently
        tasks = [_fetch_and_process(symbol) for symbol in symbols]
        results = await asyncio.gather(*tasks)

        # Flatten the list of lists results into a single list of candles
        candles: List[Candle] = list(itertools.chain.from_iterable(results))

        logger.debug(
            f"Fetch {len(candles)} candles symbols: {symbols}, interval: {interval}, lookback: {lookback}"
        )
        return candles

    async def get_market_snapshot(self, symbols: List[str]) -> MarketSnapShotType:
        """Fetch latest prices for the given symbols using exchange endpoints.

        The method tries to use the exchange's `fetch_ticker` (and optionally
        `fetch_open_interest` / `fetch_funding_rate` when available) to build
        a mapping symbol -> last price. On any failure for a symbol, the
        symbol will be omitted from the snapshot.
        Example:
        ```
        "BTC/USDT": {
            "price": {
                "symbol": "BTC/USDT:USDT",
                "timestamp": 1762930517943,
                "datetime": "2025-11-12T06:55:17.943Z",
                "high": 105464.2,
                "low": 102400.0,
                "vwap": 103748.56,
                "open": 105107.1,
                "close": 103325.0,
                "last": 103325.0,
                "change": -1782.1,
                "percentage": -1.696,
                "average": 104216.0,
                "baseVolume": 105445.427,
                "quoteVolume": 10939811519.57,
                "info": {
                    "symbol": "BTCUSDT",
                    "priceChange": "-1782.10",
                    "priceChangePercent": "-1.696",
                    "weightedAvgPrice": "103748.56",
                    "lastPrice": "103325.00",
                    "lastQty": "0.002",
                    "openPrice": "105107.10",
                    "highPrice": "105464.20",
                    "lowPrice": "102400.00",
                    "volume": "105445.427",
                    "quoteVolume": "10939811519.57",
                    "openTime": 1762844100000,
                    "closeTime": 1762930517943,
                    "firstId": 6852533393,
                    "lastId": 6856484055,
                    "count": 3942419
                }
            },
            "open_interest": {
                "symbol": "BTC/USDT:USDT",
                "baseVolume": 85179.147,
                "openInterestAmount": 85179.147,
                "timestamp": 1762930517944,
                "datetime": "2025-11-12T06:55:17.944Z",
                "info": {
                    "symbol": "BTCUSDT",
                    "openInterest": "85179.147",
                    "time": 1762930517944
                }
            },
            "funding_rate": {
                "info": {
                    "symbol": "BTCUSDT",
                    "markPrice": "103325.10000000",
                    "indexPrice": "103382.54282609",
                    "estimatedSettlePrice": "103477.58650543",
                    "lastFundingRate": "0.00000967",
                    "interestRate": "0.00010000",
                    "nextFundingTime": 1762934400000,
                    "time": 1762930523000
                },
                "symbol": "BTC/USDT:USDT",
                "markPrice": 103325.1,
                "indexPrice": 103382.54282609,
                "interestRate": 0.0001,
                "estimatedSettlePrice": 103477.58650543,
                "timestamp": 1762930523000,
                "datetime": "2025-11-12T06:55:23.000Z",
                "fundingRate": 9.67e-06,
                "fundingTimestamp": 1762934400000,
                "fundingDatetime": "2025-11-12T08:00:00.000Z"
            }
        }
        ```
        """
        snapshot = defaultdict(dict)

        exchange_cls = get_exchange_cls(self._exchange_id)
        exchange = exchange_cls(
            {"newUpdates": False, "aiohttp_trust_env": True}
        )
        connection_error_logged = False
        try:
            for symbol in symbols:
                sym = normalize_symbol(symbol)
                try:
                    ticker = await exchange.fetch_ticker(sym)
                    snapshot[symbol]["price"] = ticker

                    # best-effort: warm other endpoints (open interest / funding)
                    try:
                        oi = await exchange.fetch_open_interest(sym)
                        snapshot[symbol]["open_interest"] = oi
                    except Exception:
                        logger.warning(
                            "Failed to fetch open interest for {} at {}",
                            symbol,
                            self._exchange_id,
                        )

                    try:
                        fr = await exchange.fetch_funding_rate(sym)
                        snapshot[symbol]["funding_rate"] = fr
                    except Exception:
                        logger.warning(
                            "Failed to fetch funding rate for {} at {}",
                            symbol,
                            self._exchange_id,
                        )
                    logger.debug("Fetch market snapshot for {} data: {}", sym, snapshot)
                except Exception as exc:
                    if _is_exchange_connection_error(exc) and not connection_error_logged:
                        connection_error_logged = True
                        hint = _connection_error_hint(exc)
                        logger.warning(
                            "Exchange {} unreachable (connection/DNS). Returning empty market snapshot. Error: {}{}",
                            self._exchange_id,
                            exc,
                            hint,
                        )
                        break
                    logger.warning(
                        "Failed to fetch market snapshot for {} at {}: {}",
                        symbol,
                        self._exchange_id,
                        exc,
                    )
        finally:
            try:
                await exchange.close()
            except Exception:
                logger.warning(
                    "Failed to close exchange connection for {}",
                    self._exchange_id,
                )

        return dict(snapshot)
