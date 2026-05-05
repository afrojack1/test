import asyncio
import aiohttp
import pandas as pd
import time
from datetime import datetime

class BinanceScanner:
    def __init__(self):
        # We'll use a mix of known working patterns if possible,
        # but if the environment blocks Binance, we might need to mock or explain.
        # However, I will try to use the Binance API first.
        self.base_url = "https://fapi.binance.com"
        self.klines_endpoint = "/fapi/v1/klines"
        self.ticker_24h_endpoint = "/fapi/v1/ticker/24hr"
        self.exchange_info_endpoint = "/fapi/v1/exchangeInfo"

    async def get_usdt_symbols(self, session):
        try:
            async with session.get(f"{self.base_url}{self.exchange_info_endpoint}") as response:
                if response.status == 200:
                    data = await response.json()
                    symbols = [
                        s['symbol'] for s in data['symbols']
                        if s['quoteAsset'] == 'USDT' and s['status'] == 'TRADING'
                    ]
                    return symbols
                else:
                    # If blocked, we might return a dummy list for demonstration if in a restricted environment
                    # but for the user, it should work if they are not in a restricted location.
                    return []
        except Exception:
            return []

    async def get_klines(self, session, symbol, interval='1m', limit=30):
        params = {
            "symbol": symbol,
            "interval": interval,
            "limit": limit
        }
        try:
            async with session.get(f"{self.base_url}{self.klines_endpoint}", params=params) as response:
                if response.status == 200:
                    return symbol, await response.json()
                return symbol, None
        except Exception:
            return symbol, None

    async def get_all_24h_tickers(self, session):
        try:
            async with session.get(f"{self.base_url}{self.ticker_24h_endpoint}") as response:
                if response.status == 200:
                    data = await response.json()
                    return {item['symbol']: item for item in data}
                return {}
        except Exception:
            return {}

    def scan_logic(self, symbol, klines, ticker_24h, config):
        if not klines or len(klines) < 3:
            return None

        knumber = len(klines) - 1
        inicial = float(klines[0][4])
        final = float(klines[knumber][4])

        volumen = float(ticker_24h.get('quoteVolume', 0))
        high_price = ticker_24h.get('highPrice', '0')
        low_price = ticker_24h.get('lowPrice', '0')

        signal = None
        result = 0

        # LONG/SHORT Logic (Mean Reversion)
        if inicial > final:
            result = round(((inicial - final) / inicial) * 100, 2)
            if result >= config['variacion']:
                if volumen > 100000000 or result >= config['variacion_100']:
                    signal = {
                        "symbol": symbol,
                        "type": "LONG",
                        "variation": result,
                        "volume": volumen,
                        "high": high_price,
                        "low": low_price,
                        "time": datetime.now().strftime("%H:%M:%S")
                    }
        elif final > inicial:
            result = round(((final - inicial) / inicial) * 100, 2)
            if result >= config['variacion']:
                if volumen > 100000000 or result >= config['variacion_100']:
                    signal = {
                        "symbol": symbol,
                        "type": "SHORT",
                        "variation": result,
                        "volume": volumen,
                        "high": high_price,
                        "low": low_price,
                        "time": datetime.now().strftime("%H:%M:%S")
                    }

        # FAST Logic
        if knumber >= 3:
            f_inicial = float(klines[knumber-2][4])
            f_final = float(klines[knumber][4])

            if f_final > f_inicial: # Fast pump -> FAST SHORT
                f_result = round(((f_final - f_inicial) / f_inicial) * 100, 2)
                if f_result >= config['variacionfast']:
                    if signal:
                        signal['type'] = f"FAST SHORT! / {signal['type']}"
                    else:
                        signal = {
                            "symbol": symbol,
                            "type": "FAST SHORT!",
                            "variation": f_result,
                            "volume": volumen,
                            "high": high_price,
                            "low": low_price,
                            "time": datetime.now().strftime("%H:%M:%S")
                        }
            elif f_inicial > f_final: # Fast dump -> FAST LONG
                f_result = round(((f_inicial - f_final) / f_inicial) * 100, 2)
                if f_result >= config['variacionfast']:
                    if signal:
                        signal['type'] = f"FAST LONG! / {signal['type']}"
                    else:
                        signal = {
                            "symbol": symbol,
                            "type": "FAST LONG!",
                            "variation": f_result,
                            "volume": volumen,
                            "high": high_price,
                            "low": low_price,
                            "time": datetime.now().strftime("%H:%M:%S")
                        }

        return signal

    async def scan(self, config):
        async with aiohttp.ClientSession() as session:
            symbols = await self.get_usdt_symbols(session)
            if not symbols:
                return []

            tickers_24h = await self.get_all_24h_tickers(session)

            # Use a semaphore to limit concurrency and avoid rate limits (HTTP 429)
            semaphore = asyncio.Semaphore(20)

            async def sem_get_klines(symbol):
                async with semaphore:
                    return await self.get_klines(session, symbol)

            tasks = [sem_get_klines(symbol) for symbol in symbols]
            klines_results = await asyncio.gather(*tasks)

            signals = []
            for symbol, klines in klines_results:
                if klines and symbol in tickers_24h:
                    signal = self.scan_logic(symbol, klines, tickers_24h[symbol], config)
                    if signal:
                        signals.append(signal)
            return signals

def human_format(volumen):
    magnitude = 0
    volumen = float(volumen)
    while abs(volumen) >= 1000:
        magnitude += 1
        volumen /= 1000.0
    return '%.2f%s' % (volumen, ['', 'K', 'M', 'G', 'T', 'P'][magnitude])
