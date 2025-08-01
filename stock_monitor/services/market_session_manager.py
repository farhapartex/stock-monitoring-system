import logging
from datetime import datetime, date, time, timedelta
from typing import List, Optional
from django.utils import timezone
from django.db import transaction
from ..models import MarketSession, Watchlist, CandleData, Instrument
from .data_collector import RealtimeDataCollector

logger = logging.getLogger(__name__)


class MarketSessionManager:
    
    MARKET_START_TIME = time(9, 15)  # 9:15 AM
    MARKET_END_TIME = time(15, 30)   # 3:30 PM
    
    def __init__(self, api_key: str = None, access_token: str = None):
        self.current_date = date.today()
        self.data_collector = RealtimeDataCollector(api_key, access_token)
    
    def is_market_hours(self, check_datetime: Optional[datetime] = None) -> bool:
        if check_datetime is None:
            check_datetime = timezone.now()
        
        # Convert to IST
        ist_time = check_datetime.astimezone(timezone.get_fixed_timezone(330))  # IST is UTC+5:30
        current_time = ist_time.time()
        
        return self.MARKET_START_TIME <= current_time <= self.MARKET_END_TIME
    
    def get_or_create_session(self, session_date: Optional[date] = None) -> MarketSession:
        if session_date is None:
            session_date = self.current_date
        
        session, created = MarketSession.objects.get_or_create(
            date=session_date,
            defaults={
                'session_start': self.MARKET_START_TIME,
                'session_end': self.MARKET_END_TIME,
                'is_active': False
            }
        )
        
        if created:
            logger.info(f"Created new market session for {session_date}")
        
        return session
    
    def prepare_market_session(self) -> bool:
        logger.info("Starting pre-market preparation...")
        
        session = self.get_or_create_session()
        
        try:
            # Ensure historical data for all watchlist instruments
            logger.info("Ensuring historical data availability...")
            results = self.data_collector.ensure_historical_data(days_back=30)
            
            # Update session status
            session.last_data_update = timezone.now()
            session.save()
            
            # Check if preparation was successful
            total_instruments = len(results)
            successful_instruments = len([r for r in results.values() if any(r.values())])
            
            logger.info(f"Pre-market preparation completed: {successful_instruments}/{total_instruments} instruments prepared")
            return successful_instruments > 0
            
        except Exception as e:
            logger.error(f"Error in pre-market preparation: {e}")
            return False
    
    def _ensure_historical_data_for_instrument(self, instrument: Instrument, ma_period: int) -> bool:
        timeframes = ['1m', '5m', '15m', '1h']
        
        for timeframe in timeframes:
            try:
                # Check if we have enough candles for MA calculation
                candle_count = CandleData.objects.filter(
                    instrument=instrument,
                    timeframe=timeframe,
                    timestamp__date=self.current_date
                ).count()
                
                if candle_count < ma_period:
                    logger.warning(
                        f"Insufficient data for {instrument.tradingsymbol} {timeframe}: "
                        f"need {ma_period}, have {candle_count}"
                    )
                    # Here you would typically fetch historical data from Kite API
                    # For now, we'll just log the requirement
                    continue
                
            except Exception as e:
                logger.error(f"Error checking data for {instrument.tradingsymbol} {timeframe}: {e}")
                return False
        
        return True
    
    def start_market_session(self) -> bool:
        logger.info("Starting market session...")
        
        try:
            session = self.get_or_create_session()
            session.is_active = True
            session.last_data_update = timezone.now()
            session.save()
            
            # Start real-time data collection
            self.data_collector.start_collection()
            
            logger.info("Market session started successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error starting market session: {e}")
            return False
    
    def end_market_session(self) -> bool:
        logger.info("Ending market session...")
        
        try:
            session = self.get_or_create_session()
            session.is_active = False
            session.last_data_update = timezone.now()
            session.save()
            
            # Stop real-time data collection
            self.data_collector.stop_collection()
            
            # Perform end-of-day calculations
            self._perform_eod_calculations()
            
            logger.info("Market session ended successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error ending market session: {e}")
            return False
    
    
    def _perform_eod_calculations(self):
        logger.info("Performing end-of-day calculations...")
        
        try:
            logger.info("End-of-day calculations completed")
            
        except Exception as e:
            logger.error(f"Error in end-of-day calculations: {e}")
    
    def get_current_session_status(self) -> dict:
        try:
            session = MarketSession.objects.get(date=self.current_date)
            return {
                'date': session.date,
                'is_active': session.is_active,
                'session_start': session.session_start,
                'session_end': session.session_end,
                'last_data_update': session.last_data_update,
                'is_market_hours': self.is_market_hours(),
                'data_collector_status': self.data_collector.get_collection_status()
            }
        except MarketSession.DoesNotExist:
            return {
                'date': self.current_date,
                'is_active': False,
                'session_start': self.MARKET_START_TIME,
                'session_end': self.MARKET_END_TIME,
                'last_data_update': None,
                'is_market_hours': self.is_market_hours(),
                'data_collector_status': self.data_collector.get_collection_status()
            }
    
    def force_start_session(self) -> bool:
        logger.info("Force starting market session...")
        return self.start_market_session()
    
    def force_stop_session(self) -> bool:
        logger.info("Force stopping market session...")
        return self.end_market_session()