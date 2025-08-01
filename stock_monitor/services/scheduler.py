import logging
from datetime import datetime, time
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from stock_monitor.services.instrument_manager import InstrumentDataManager

logger = logging.getLogger(__name__)


class TaskScheduler:
    
    def __init__(self):
        self.scheduler = BackgroundScheduler()
        self.instrument_manager = InstrumentDataManager()
        self.is_running = False
    
    def start(self):
        if self.is_running:
            logger.warning("Scheduler is already running")
            return
        
        # Add daily instrument sync job (run at 6:00 AM IST daily)
        self.scheduler.add_job(
            func=self._daily_instrument_sync,
            trigger=CronTrigger(hour=6, minute=0, timezone='Asia/Kolkata'),
            id='daily_instrument_sync',
            name='Daily Instrument Data Sync',
            replace_existing=True
        )
        
        # Add pre-market preparation job (run at 8:30 AM IST)
        self.scheduler.add_job(
            func=self._pre_market_preparation,
            trigger=CronTrigger(hour=8, minute=30, timezone='Asia/Kolkata'),
            id='pre_market_prep',
            name='Pre-Market Data Preparation',
            replace_existing=True
        )
        
        # Add market session start job (run at 9:15 AM IST)
        self.scheduler.add_job(
            func=self._market_session_start,
            trigger=CronTrigger(hour=9, minute=15, timezone='Asia/Kolkata'),
            id='market_session_start',
            name='Market Session Start',
            replace_existing=True
        )
        
        # Add market session end job (run at 3:30 PM IST)
        self.scheduler.add_job(
            func=self._market_session_end,
            trigger=CronTrigger(hour=15, minute=30, timezone='Asia/Kolkata'),
            id='market_session_end',
            name='Market Session End',
            replace_existing=True
        )
        
        # Add cleanup job (run daily at 11:00 PM IST)
        self.scheduler.add_job(
            func=self._daily_cleanup,
            trigger=CronTrigger(hour=23, minute=0, timezone='Asia/Kolkata'),
            id='daily_cleanup',
            name='Daily Data Cleanup',
            replace_existing=True
        )
        
        self.scheduler.start()
        self.is_running = True
        logger.info("Task scheduler started successfully")
    
    def stop(self):
        if not self.is_running:
            logger.warning("Scheduler is not running")
            return
        
        self.scheduler.shutdown()
        self.is_running = False
        logger.info("Task scheduler stopped")
    
    def _daily_instrument_sync(self):
        try:
            logger.info("Starting daily instrument sync job...")
            result = self.instrument_manager.download_and_sync_instruments()
            logger.info(f"Daily instrument sync completed: {result}")
        except Exception as e:
            logger.error(f"Error in daily instrument sync: {e}")
    
    def _pre_market_preparation(self):
        try:
            logger.info("Starting pre-market preparation...")
            from .market_session_manager import MarketSessionManager
            
            session_manager = MarketSessionManager()
            session_manager.prepare_market_session()
            
            logger.info("Pre-market preparation completed")
        except Exception as e:
            logger.error(f"Error in pre-market preparation: {e}")
    
    def _market_session_start(self):
        try:
            logger.info("Starting market session...")
            from .market_session_manager import MarketSessionManager
            
            session_manager = MarketSessionManager()
            session_manager.start_market_session()
            
            logger.info("Market session started")
        except Exception as e:
            logger.error(f"Error starting market session: {e}")
    
    def _market_session_end(self):
        try:
            logger.info("Ending market session...")
            from .market_session_manager import MarketSessionManager
            
            session_manager = MarketSessionManager()
            session_manager.end_market_session()
            
            logger.info("Market session ended")
        except Exception as e:
            logger.error(f"Error ending market session: {e}")
    
    def _daily_cleanup(self):
        try:
            logger.info("Starting daily cleanup...")

            deleted_count = self.instrument_manager.cleanup_old_instruments(days_old=7)
            logger.info(f"Daily cleanup completed. Removed {deleted_count} old instruments")
        except Exception as e:
            logger.error(f"Error in daily cleanup: {e}")
    
    def add_market_hours_job(self, func, interval_minutes: int = 1, job_id: str = None):
        if not job_id:
            job_id = f"market_hours_job_{datetime.now().timestamp()}"

        self.scheduler.add_job(
            func=func,
            trigger=IntervalTrigger(minutes=interval_minutes),
            id=job_id,
            name=f'Market Hours Job - {job_id}',
            replace_existing=True
        )
        
        logger.info(f"Added market hours job: {job_id}")
    
    def remove_job(self, job_id: str):
        try:
            self.scheduler.remove_job(job_id)
            logger.info(f"Removed job: {job_id}")
        except Exception as e:
            logger.error(f"Error removing job {job_id}: {e}")
    
    def get_job_status(self):
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                'id': job.id,
                'name': job.name,
                'next_run': job.next_run_time,
                'trigger': str(job.trigger)
            })
        return jobs

task_scheduler = TaskScheduler()