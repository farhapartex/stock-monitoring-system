import requests
import csv
import io
import logging
from datetime import datetime, date
from typing import List, Dict, Optional
from django.db import transaction, IntegrityError
from django.utils import timezone
from ..models import Instrument

logger = logging.getLogger(__name__)


class InstrumentDataManager:
    INSTRUMENTS_URL = "https://api.kite.trade/instruments"
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
    
    def download_instruments_csv(self) -> Optional[str]:
        try:
            logger.info("Downloading instruments data from Kite API...")
            response = self.session.get(self.INSTRUMENTS_URL, timeout=30)
            response.raise_for_status()
            
            logger.info(f"Successfully downloaded instruments data. Size: {len(response.content)} bytes")
            return response.text
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to download instruments data: {e}")
            return None
    
    def parse_instruments_csv(self, csv_content: str) -> List[Dict]:
        instruments = []
        
        try:
            csv_reader = csv.DictReader(io.StringIO(csv_content))
            
            for row in csv_reader:
                instrument_data = {
                    'instrument_token': int(row['instrument_token']),
                    'exchange_token': int(row['exchange_token']),
                    'tradingsymbol': row['tradingsymbol'].strip(),
                    'name': row.get('name', '').strip() or None,
                    'last_price': float(row['last_price']) if row.get('last_price') else None,
                    'expiry': self._parse_date(row.get('expiry')),
                    'strike': float(row['strike']) if row.get('strike') else None,
                    'tick_size': float(row.get('tick_size', 0.05)),
                    'lot_size': int(row.get('lot_size', 1)),
                    'instrument_type': row['instrument_type'].strip(),
                    'segment': row['segment'].strip(),
                    'exchange': row['exchange'].strip(),
                }
                instruments.append(instrument_data)

            return instruments
            
        except Exception as e:
            logger.error(f"Error parsing instruments CSV: {e}")
            return []
    
    def _parse_date(self, date_str: str) -> Optional[date]:
        if not date_str or date_str.strip() == '':
            return None
        
        try:
            return datetime.strptime(date_str.strip(), '%Y-%m-%d').date()
        except ValueError:
            return None
    
    def sync_instruments_to_database(self, instruments: List[Dict]) -> Dict[str, int]:
        created_count = 0
        updated_count = 0
        failed_count = 0
        
        logger.info(f"Starting database sync for {len(instruments)} instruments...")
        
        with transaction.atomic():
            for instrument_data in instruments:
                try:
                    instrument, created = Instrument.objects.update_or_create(
                        instrument_token=instrument_data['instrument_token'],
                        defaults=instrument_data
                    )
                    
                    if created:
                        created_count += 1
                    else:
                        updated_count += 1
                        
                except IntegrityError as e:
                    logger.warning(f"Integrity error for instrument {instrument_data.get('tradingsymbol')}: {e}")
                    failed_count += 1
                except Exception as e:
                    logger.error(f"Error syncing instrument {instrument_data.get('tradingsymbol')}: {e}")
                    failed_count += 1
        
        result = {
            'created': created_count,
            'updated': updated_count,
            'failed': failed_count,
            'total': len(instruments)
        }
        
        logger.info(f"Database sync completed: {result}")
        return result
    
    def download_and_sync_instruments(self) -> Dict[str, int]:
        logger.info("Starting daily instruments sync...")
        
        # Download CSV data
        csv_content = self.download_instruments_csv()
        if not csv_content:
            logger.error("Failed to download instruments data")
            return {'created': 0, 'updated': 0, 'failed': 0, 'total': 0}
        
        # Parse CSV data
        instruments = self.parse_instruments_csv(csv_content)
        if not instruments:
            logger.error("Failed to parse instruments data")
            return {'created': 0, 'updated': 0, 'failed': 0, 'total': 0}
        
        # Sync to database
        result = self.sync_instruments_to_database(instruments)
        
        logger.info(f"Daily instruments sync completed: {result}")
        return result
    
    def get_instruments_by_exchange(self, exchange: str) -> List[Instrument]:
        return list(Instrument.objects.filter(exchange=exchange.upper()))
    
    def get_equity_instruments(self) -> List[Instrument]:
        return list(Instrument.objects.filter(
            segment='EQ',
            instrument_type='EQ'
        ))
    
    def search_instruments(self, query: str, limit: int = 20) -> List[Instrument]:
        return list(Instrument.objects.filter(
            tradingsymbol__icontains=query
        )[:limit])
    
    def get_instrument_by_token(self, instrument_token: int) -> Optional[Instrument]:
        try:
            return Instrument.objects.get(instrument_token=instrument_token)
        except Instrument.DoesNotExist:
            return None
    
    def cleanup_old_instruments(self, days_old: int = 7) -> int:
        cutoff_date = timezone.now() - timezone.timedelta(days=days_old)
        deleted_count, _ = Instrument.objects.filter(
            updated_at__lt=cutoff_date
        ).delete()
        
        logger.info(f"Cleaned up {deleted_count} old instruments")
        return deleted_count