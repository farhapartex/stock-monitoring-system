from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from stock_monitor.services.data_collector import RealtimeDataCollector


class Command(BaseCommand):
    help = 'Start or manage real-time data collection'

    def add_arguments(self, parser):
        parser.add_argument(
            'action',
            choices=['start', 'stop', 'status', 'historical'],
            help='Action to perform'
        )
        parser.add_argument(
            '--api-key',
            type=str,
            help='Kite Connect API key'
        )
        parser.add_argument(
            '--access-token',
            type=str,
            help='Kite Connect access token'
        )
        parser.add_argument(
            '--days-back',
            type=int,
            default=30,
            help='Number of days to fetch historical data (default: 30)'
        )

    def handle(self, *args, **options):
        action = options['action']
        api_key = options.get('api_key')
        access_token = options.get('access_token')
        
        collector = RealtimeDataCollector(api_key, access_token)
        
        if action == 'start':
            self.stdout.write('Starting real-time data collection...')
            success = collector.start_collection()
            if success:
                self.stdout.write(self.style.SUCCESS('Data collection started successfully'))
            else:
                raise CommandError('Failed to start data collection')
                
        elif action == 'stop':
            self.stdout.write('Stopping real-time data collection...')
            collector.stop_collection()
            self.stdout.write(self.style.SUCCESS('Data collection stopped'))
            
        elif action == 'status':
            status = collector.get_collection_status()
            self.stdout.write(f'Collection Status: {status}')
            
        elif action == 'historical':
            self.stdout.write(f'Fetching historical data ({options["days_back"]} days)...')
            results = collector.ensure_historical_data(options['days_back'])
            
            total_instruments = len(results)
            successful_instruments = sum(1 for r in results.values() if any(r.values()))
            
            self.stdout.write(
                self.style.SUCCESS(
                    f'Historical data collection completed!\n'
                    f'Instruments processed: {total_instruments}\n'
                    f'Successful: {successful_instruments}\n'
                    f'Details: {results}'
                )
            )