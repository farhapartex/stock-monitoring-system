# Stock Monitoring & Moving Average Calculation System

A Django-based real-time stock monitoring system that tracks instruments, collects live market data, and calculates moving averages across multiple timeframes using the Kite Connect API.

## Solution Overview

This system provides a comprehensive solution for:

1. **Daily Instrument Management**: Automated download and synchronization of trading instruments from Kite Connect API
2. **Real-time Data Collection**: Multi-threaded collection of OHLCV candle data during market hours (9:15 AM - 3:30 PM IST)
3. **Moving Average Calculation**: Real-time calculation of configurable moving averages across multiple timeframes
4. **Market Session Management**: Automated session lifecycle with pre-market preparation and end-of-day processing
5. **Watchlist Management**: Interface to select and monitor specific instruments

## High-Level Architecture

### Core Components

#### 1. Data Models
- **Instrument**: Stores trading instrument details from Kite API
- **Watchlist**: User-selected instruments with configurable MA periods
- **CandleData**: OHLCV data storage for multiple timeframes (1m, 5m, 15m, 1h)
- **MovingAverage**: Calculated moving averages with timestamps
- **DailyStats**: Daily high/low and session statistics
- **MarketSession**: Session state and timing management

#### 2. Service Layer

**InstrumentDataManager**
- Daily download of instruments CSV from Kite API
- Database synchronization with conflict resolution
- Search and filtering capabilities
- Automated cleanup of stale data

**RealtimeDataCollector**
- Multi-threaded data collection for different timeframes
- Kite Connect API integration for historical and live data
- Market hours validation and enforcement
- Thread-safe database operations

**MarketSessionManager**
- Session lifecycle management (9:15 AM - 3:30 PM IST)
- Pre-market data preparation
- Real-time collection coordination
- End-of-day calculations

**TaskScheduler**
- Automated scheduling using APScheduler
- Daily instrument sync at 6:00 AM IST
- Market session start/stop automation
- Background job management

#### 3. API Integration
- **Kite Connect REST API**: Historical data fetching
- **Instruments API**: Daily instrument list updates
- **Historical Data API**: OHLCV candle data retrieval
- Rate limiting and error handling

## System Flow

### Daily Workflow

1. **6:00 AM IST**: Automated instrument sync from Kite API
2. **8:30 AM IST**: Pre-market preparation
   - Validate historical data availability
   - Ensure sufficient candles for MA calculations
3. **9:15 AM IST**: Market session start
   - Activate real-time data collection
   - Start multi-threaded collection for all timeframes
4. **9:15 AM - 3:30 PM IST**: Real-time operations
   - Continuous data collection every 1, 5, 15, 60 minutes
   - Moving average calculations
   - Daily high/low tracking
5. **3:30 PM IST**: Market session end
   - Stop real-time collection
   - Perform end-of-day calculations
6. **11:00 PM IST**: Daily cleanup
   - Remove old instrument data
   - System maintenance

### Real-time Data Collection

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Kite Connect  │────│  Data Collector  │────│    Database     │
│       API       │    │   (Multi-thread) │    │   (Django ORM)  │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                              │
                    ┌─────────┼─────────┐
                    │         │         │
            ┌───────▼───┐ ┌───▼───┐ ┌───▼────┐
            │ 1m Thread │ │5m Thr │ │15m Thr │
            └───────────┘ └───────┘ └────────┘
```

## API Endpoints Design

### Watchlist Management
```
GET    /api/watchlist/                 # List all watchlists
POST   /api/watchlist/                 # Create new watchlist
PUT    /api/watchlist/{id}/            # Update watchlist
DELETE /api/watchlist/{id}/            # Remove from watchlist

GET    /api/instruments/search/        # Search instruments
GET    /api/instruments/{token}/       # Get instrument details
```

### Real-time Data Access
```
GET    /api/instruments/{token}/candles/     # Get candle data
GET    /api/instruments/{token}/ma/          # Get moving averages
GET    /api/instruments/{token}/stats/       # Get daily high/low

WebSocket: /ws/live-data/                    # Real-time price updates
```

### System Management
```
GET    /api/session/status/            # Market session status
POST   /api/session/start/             # Manual session start
POST   /api/session/stop/              # Manual session stop

GET    /api/collection/status/         # Data collection status
POST   /api/collection/start/          # Start data collection
POST   /api/collection/stop/           # Stop data collection
```

## Moving Average Calculation

### Requirements Implementation
- **Configurable Periods**: Support for any MA period (default: 25)
- **Multiple Timeframes**: 1m, 5m, 15m, 1h calculations
- **Real-time Updates**: Updated at candle completion
- **Historical Preparation**: Ensures 25+ candles available before market open
- **Persistence**: All calculations stored in database with timestamps

### Calculation Process
1. **Pre-market**: Verify sufficient historical candles exist
2. **Market Hours**: Real-time calculation on new candle completion
3. **Storage**: Moving averages stored with instrument, timeframe, and timestamp
4. **API Access**: Latest MA values available via REST endpoints

## Technical Specifications

### Database Schema
- **PostgreSQL/SQLite** support
- Optimized indexes for time-series queries
- Unique constraints to prevent data duplication
- Efficient storage for high-frequency data

### Performance Features
- **Multi-threading**: Parallel data collection
- **Connection Pooling**: Efficient API usage
- **Rate Limiting**: Respect API limits
- **Caching**: Reduce database load
- **Background Processing**: Non-blocking operations

### Error Handling
- Comprehensive logging at all levels
- Graceful API failure recovery
- Database transaction safety
- Thread-safe operations

## Installation & Setup

### Prerequisites
```bash
Python 3.8+
Django 4.0+
PostgreSQL (recommended) or SQLite
Kite Connect API credentials
```

### Quick Start
```bash
# Install dependencies
pip install -r requirements.txt

# Database setup
python manage.py migrate

# Sync instruments
python manage.py sync_instruments

# Start scheduler
python manage.py runserver

# Start data collection (separate terminal)
python manage.py collect_data start --api-key YOUR_KEY --access-token YOUR_TOKEN
```

## Management Commands

```bash
# Sync instruments from Kite API
python manage.py sync_instruments

# Start/stop data collection
python manage.py collect_data start
python manage.py collect_data stop
python manage.py collect_data status

# Fetch historical data
python manage.py collect_data historical --days-back 30
```

## Monitoring & Maintenance

### System Health Checks
- Market session status monitoring
- Data collection thread health
- API connectivity validation
- Database performance metrics

### Automated Maintenance
- Daily instrument updates
- Historical data cleanup
- Log file rotation
- Performance optimization

## Scalability Considerations

### Horizontal Scaling
- Stateless service design
- Database connection pooling
- Load balancer compatible
- Container deployment ready

### Performance Optimization
- Efficient database queries
- Minimal API calls
- Optimized data structures
- Background task processing

## Security Features

- API key encryption
- Database access controls
- Input validation
- Error message sanitization
- Audit logging

## Future Enhancements

- WebSocket real-time streaming
- Advanced technical indicators
- Alert system integration
- Multi-exchange support
- Performance analytics dashboard

This system provides a robust foundation for real-time stock monitoring with moving average calculations, designed for high reliability and scalability in production environments.