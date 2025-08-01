import requests
import json
import logging
import threading
import time
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from decimal import Decimal
from django.utils import timezone
from django.db import transaction, IntegrityError
from ..models import Instrument, CandleData, DailyStats, Watchlist

logger = logging.getLogger(__name__)


class KiteDataCollector:

    HISTORICAL_API_URL = "https://api.kite.trade/instruments/historical"
    
    def __init__(self, api_key: str = None, access_token: str = None):
        self.api_key = api_key
        self.access_token = access_token
        self.session = requests.Session()
        
        if self.access_token:
            self.session.headers.update({
                'Authorization': f'token {self.api_key}:{self.access_token}',
                'X-Kite-Version': '3'
            })
    
    def fetch_historical_data(
        self, 
        instrument_token: int, 
        interval: str, 
        from_date: datetime, 
        to_date: datetime
    ) -> Optional[List[Dict]]:
        """
        Fetch historical candle data from Kite API
        
        Args:
            instrument_token: Instrument token
            interval: Timeframe (minute, 3minute, 5minute, 15minute, 30minute, 60minute, day)
            from_date: Start date
            to_date: End date
        """
        try:
            params = {
                'from': from_date.strftime('%Y-%m-%d'),
                'to': to_date.strftime('%Y-%m-%d'),
                'interval': interval
            }
            
            url = f"{self.HISTORICAL_API_URL}/{instrument_token}/{interval}"
            
            logger.debug(f"Fetching historical data for {instrument_token} {interval}")
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('status') == 'success':
                candles = data.get('data', {}).get('candles', [])
                logger.info(f"Fetched {len(candles)} candles for {instrument_token} {interval}")
                return candles
            else:
                logger.error(f"API error: {data.get('message', 'Unknown error')}")
                return None
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch historical data: {e}")
            return None
        except Exception as e:
            logger.error(f"Error processing historical data: {e}")
            return None
    
    def convert_kite_interval(self, timeframe: str) -> str:
        mapping = {
            '1m': 'minute',
            '5m': '5minute',
            '15m': '15minute',
            '1h': '60minute',
            '1d': 'day'
        }
        return mapping.get(timeframe, 'minute')
    
    def parse_candle_data(self, candle_raw: List, instrument: Instrument, timeframe: str) -> Dict:
        try:
            timestamp = datetime.fromisoformat(candle_raw[0].replace('Z', '+00:00'))
            
            return {
                'instrument': instrument,
                'timeframe': timeframe,
                'timestamp': timestamp,
                'open_price': Decimal(str(candle_raw[1])),
                'high_price': Decimal(str(candle_raw[2])),
                'low_price': Decimal(str(candle_raw[3])),
                'close_price': Decimal(str(candle_raw[4])),
                'volume': int(candle_raw[5]) if candle_raw[5] else 0
            }
        except (IndexError, ValueError, TypeError) as e:
            logger.error(f"Error parsing candle data {candle_raw}: {e}")
            return None
    
    def store_candle_data(self, candle_data_list: List[Dict]) -> Tuple[int, int]:
        created_count = 0
        updated_count = 0
        
        try:
            with transaction.atomic():
                for candle_data in candle_data_list:
                    if candle_data is None:
                        continue
                    
                    candle, created = CandleData.objects.update_or_create(
                        instrument=candle_data['instrument'],
                        timeframe=candle_data['timeframe'],
                        timestamp=candle_data['timestamp'],
                        defaults={
                            'open_price': candle_data['open_price'],
                            'high_price': candle_data['high_price'],
                            'low_price': candle_data['low_price'],
                            'close_price': candle_data['close_price'],
                            'volume': candle_data['volume']
                        }
                    )
                    
                    if created:
                        created_count += 1
                    else:
                        updated_count += 1
                        
        except Exception as e:
            logger.error(f"Error storing candle data: {e}")
        
        return created_count, updated_count
    
    def collect_historical_data_for_instrument(
        self, 
        instrument: Instrument, 
        timeframes: List[str] = None,
        days_back: int = 30
    ) -> Dict[str, Tuple[int, int]]:
        if timeframes is None:
            timeframes = ['1m', '5m', '15m', '1h']
        
        to_date = datetime.now()
        from_date = to_date - timedelta(days=days_back)
        
        results = {}
        
        for timeframe in timeframes:
            try:
                kite_interval = self.convert_kite_interval(timeframe)

                candles_raw = self.fetch_historical_data(
                    instrument.instrument_token,
                    kite_interval,
                    from_date,
                    to_date
                )
                
                if not candles_raw:
                    results[timeframe] = (0, 0)
                    continue

                candle_data_list = []
                for candle_raw in candles_raw:
                    candle_data = self.parse_candle_data(candle_raw, instrument, timeframe)
                    if candle_data:
                        candle_data_list.append(candle_data)
                
                # Store to database
                created, updated = self.store_candle_data(candle_data_list)
                results[timeframe] = (created, updated)
                
                logger.info(
                    f"Collected {len(candle_data_list)} {timeframe} candles for {instrument.tradingsymbol} "
                    f"(created: {created}, updated: {updated})"
                )

                time.sleep(0.1)
                
            except Exception as e:
                logger.error(f"Error collecting {timeframe} data for {instrument.tradingsymbol}: {e}")
                results[timeframe] = (0, 0)
        
        return results
    
    def update_daily_stats(self, instrument: Instrument, date: datetime.date = None) -> bool:
        if date is None:
            date = datetime.now().date()
        
        try:
            # Get 1-minute candles for the day
            candles = CandleData.objects.filter(
                instrument=instrument,
                timeframe='1m',
                timestamp__date=date
            ).order_by('timestamp')
            
            if not candles.exists():
                logger.warning(f"No candle data found for {instrument.tradingsymbol} on {date}")
                return False
            
            # Calculate daily stats
            first_candle = candles.first()
            last_candle = candles.last()
            
            day_high = max(candle.high_price for candle in candles)
            day_low = min(candle.low_price for candle in candles)
            total_volume = sum(candle.volume for candle in candles)

            daily_stats, created = DailyStats.objects.update_or_create(
                instrument=instrument,
                date=date,
                defaults={
                    'day_high': day_high,
                    'day_low': day_low,
                    'day_open': first_candle.open_price,
                    'day_close': last_candle.close_price,
                    'volume': total_volume
                }
            )
            
            logger.debug(f"Updated daily stats for {instrument.tradingsymbol} on {date}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating daily stats for {instrument.tradingsymbol}: {e}")
            return False


class RealtimeDataCollector:
    def __init__(self, api_key: str = None, access_token: str = None):
        self.kite_collector = KiteDataCollector(api_key, access_token)
        self.collection_threads = {}
        self.is_collecting = False
    
    def start_collection(self) -> bool:
        try:
            if self.is_collecting:
                logger.warning("Data collection is already running")
                return False
            
            # Get active watchlist instruments
            watchlist_instruments = Watchlist.objects.filter(
                is_active=True
            ).select_related('instrument')
            
            if not watchlist_instruments.exists():
                logger.warning("No active watchlist instruments found")
                return False
            
            self.is_collecting = True
            
            # Start collection threads for different timeframes
            timeframes = ['1m', '5m', '15m', '1h']
            
            for timeframe in timeframes:
                thread = threading.Thread(
                    target=self._collect_timeframe_data,
                    args=(timeframe, list(watchlist_instruments)),
                    daemon=True
                )
                thread.start()
                self.collection_threads[timeframe] = thread
                
            logger.info(f"Started real-time data collection for {len(watchlist_instruments)} instruments")
            return True
            
        except Exception as e:
            logger.error(f"Error starting data collection: {e}")
            return False
    
    def stop_collection(self):
        """
        Stop real-time data collection
        """
        self.is_collecting = False

        for timeframe, thread in self.collection_threads.items():
            if thread.is_alive():
                thread.join(timeout=5)
                
        self.collection_threads.clear()
        logger.info("Stopped real-time data collection")
    
    def _collect_timeframe_data(self, timeframe: str, instruments: List[Watchlist]):
        """
        Collect data for a specific timeframe (runs in separate thread)
        """
        interval_minutes = {
            '1m': 1,
            '5m': 5,
            '15m': 15,
            '1h': 60
        }.get(timeframe, 1)
        
        while self.is_collecting:
            try:
                current_time = datetime.now()

                from .market_session_manager import MarketSessionManager
                session_manager = MarketSessionManager()
                
                if not session_manager.is_market_hours():
                    time.sleep(60)  # Check again in 1 minute
                    continue
                
                # Collect data for each instrument
                for watchlist_item in instruments:
                    try:
                        self._collect_single_instrument_data(
                            watchlist_item.instrument,
                            timeframe,
                            current_time
                        )
                    except Exception as e:
                        logger.error(
                            f"Error collecting {timeframe} data for "
                            f"{watchlist_item.instrument.tradingsymbol}: {e}"
                        )

                time.sleep(interval_minutes * 60)
                
            except Exception as e:
                logger.error(f"Error in {timeframe} collection thread: {e}")
                time.sleep(60)
    
    def _collect_single_instrument_data(
        self, 
        instrument: Instrument, 
        timeframe: str, 
        current_time: datetime
    ):
        try:
            # Calculate time range for recent data
            interval_minutes = {
                '1m': 1,
                '5m': 5,
                '15m': 15,
                '1h': 60
            }.get(timeframe, 1)
            
            # Fetch last few candles to get the most recent data
            from_time = current_time - timedelta(minutes=interval_minutes * 2)
            
            candles_raw = self.kite_collector.fetch_historical_data(
                instrument.instrument_token,
                self.kite_collector.convert_kite_interval(timeframe),
                from_time,
                current_time
            )
            
            if not candles_raw:
                return
            
            # Parse and store latest candle
            latest_candle_raw = candles_raw[-1] if candles_raw else None
            if latest_candle_raw:
                candle_data = self.kite_collector.parse_candle_data(
                    latest_candle_raw, 
                    instrument, 
                    timeframe
                )
                
                if candle_data:
                    self.kite_collector.store_candle_data([candle_data])
                    
                    # Update daily stats if it's 1-minute data
                    if timeframe == '1m':
                        self.kite_collector.update_daily_stats(instrument)
                        
        except Exception as e:
            logger.error(f"Error collecting data for {instrument.tradingsymbol} {timeframe}: {e}")
    
    def ensure_historical_data(self, days_back: int = 30) -> Dict[str, Dict]:
        watchlist_instruments = Watchlist.objects.filter(
            is_active=True
        ).select_related('instrument')
        
        results = {}
        
        for watchlist_item in watchlist_instruments:
            instrument = watchlist_item.instrument
            
            try:
                result = self.kite_collector.collect_historical_data_for_instrument(
                    instrument,
                    timeframes=['1m', '5m', '15m', '1h'],
                    days_back=days_back
                )
                results[instrument.tradingsymbol] = result
                
            except Exception as e:
                logger.error(f"Error ensuring historical data for {instrument.tradingsymbol}: {e}")
                results[instrument.tradingsymbol] = {}
        
        return results
    
    def get_collection_status(self) -> Dict:
        """
        Get current data collection status
        """
        return {
            'is_collecting': self.is_collecting,
            'active_threads': len([t for t in self.collection_threads.values() if t.is_alive()]),
            'thread_info': {
                tf: t.is_alive() for tf, t in self.collection_threads.items()
            }
        }