from django.db import models
from django.utils import timezone


class Instrument(models.Model):
    """Model to store instrument data from Kite Connect API"""
    instrument_token = models.BigIntegerField(unique=True)
    exchange_token = models.IntegerField()
    tradingsymbol = models.CharField(max_length=50)
    name = models.CharField(max_length=200, blank=True, null=True)
    last_price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    expiry = models.DateField(blank=True, null=True)
    strike = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    tick_size = models.DecimalField(max_digits=10, decimal_places=2, default=0.05)
    lot_size = models.IntegerField(default=1)
    instrument_type = models.CharField(max_length=10)
    segment = models.CharField(max_length=10)
    exchange = models.CharField(max_length=10)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'instruments'
        indexes = [
            models.Index(fields=['exchange', 'tradingsymbol']),
            models.Index(fields=['instrument_type']),
        ]

    def __str__(self):
        return f"{self.exchange}:{self.tradingsymbol}"


class Watchlist(models.Model):
    """Model to store user-selected instruments for monitoring"""
    instrument = models.ForeignKey(Instrument, on_delete=models.CASCADE)
    name = models.CharField(max_length=100, default="Default Watchlist")
    ma_period = models.IntegerField(default=25, help_text="Moving average period")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'watchlist'
        unique_together = ['instrument', 'name']

    def __str__(self):
        return f"{self.name} - {self.instrument.tradingsymbol}"


class CandleData(models.Model):
    """Model to store OHLCV candle data for different timeframes"""
    TIMEFRAME_CHOICES = [
        ('1m', '1 Minute'),
        ('5m', '5 Minutes'),
        ('15m', '15 Minutes'),
        ('1h', '1 Hour'),
        ('1d', '1 Day'),
    ]

    instrument = models.ForeignKey(Instrument, on_delete=models.CASCADE)
    timeframe = models.CharField(max_length=3, choices=TIMEFRAME_CHOICES)
    timestamp = models.DateTimeField()
    open_price = models.DecimalField(max_digits=10, decimal_places=2)
    high_price = models.DecimalField(max_digits=10, decimal_places=2)
    low_price = models.DecimalField(max_digits=10, decimal_places=2)
    close_price = models.DecimalField(max_digits=10, decimal_places=2)
    volume = models.BigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'candle_data'
        unique_together = ['instrument', 'timeframe', 'timestamp']
        indexes = [
            models.Index(fields=['instrument', 'timeframe', 'timestamp']),
            models.Index(fields=['timestamp']),
        ]
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.instrument.tradingsymbol} {self.timeframe} {self.timestamp}"


class MovingAverage(models.Model):
    """Model to store calculated moving averages"""
    instrument = models.ForeignKey(Instrument, on_delete=models.CASCADE)
    timeframe = models.CharField(max_length=3, choices=CandleData.TIMEFRAME_CHOICES)
    period = models.IntegerField(help_text="MA period (e.g., 25)")
    timestamp = models.DateTimeField()
    ma_value = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'moving_averages'
        unique_together = ['instrument', 'timeframe', 'period', 'timestamp']
        indexes = [
            models.Index(fields=['instrument', 'timeframe', 'period', 'timestamp']),
            models.Index(fields=['timestamp']),
        ]
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.instrument.tradingsymbol} MA{self.period} {self.timeframe} {self.ma_value}"


class DailyStats(models.Model):
    """Model to store daily high/low and other stats"""
    instrument = models.ForeignKey(Instrument, on_delete=models.CASCADE)
    date = models.DateField()
    day_high = models.DecimalField(max_digits=10, decimal_places=2)
    day_low = models.DecimalField(max_digits=10, decimal_places=2)
    day_open = models.DecimalField(max_digits=10, decimal_places=2)
    day_close = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    volume = models.BigIntegerField(default=0)
    last_updated = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'daily_stats'
        unique_together = ['instrument', 'date']
        indexes = [
            models.Index(fields=['instrument', 'date']),
            models.Index(fields=['date']),
        ]

    def __str__(self):
        return f"{self.instrument.tradingsymbol} {self.date} H:{self.day_high} L:{self.day_low}"


class MarketSession(models.Model):
    """Model to track market session status"""
    date = models.DateField(unique=True)
    session_start = models.TimeField(default='09:15:00')
    session_end = models.TimeField(default='15:30:00')
    is_active = models.BooleanField(default=False)
    last_data_update = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'market_sessions'

    def __str__(self):
        return f"Market Session {self.date} - {'Active' if self.is_active else 'Inactive'}"
