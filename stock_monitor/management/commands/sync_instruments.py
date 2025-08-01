from django.core.management.base import BaseCommand, CommandError
from stock_monitor.services.instrument_manager import InstrumentDataManager


class Command(BaseCommand):
    help = 'Download and sync instruments data from Kite API'

    def add_arguments(self, parser):
        parser.add_argument(
            '--cleanup',
            action='store_true',
            help='Cleanup old instruments after sync',
        )
        parser.add_argument(
            '--cleanup-days',
            type=int,
            default=7,
            help='Number of days to keep old instruments (default: 7)',
        )

    def handle(self, *args, **options):
        self.stdout.write('Starting instruments sync...')
        
        try:
            manager = InstrumentDataManager()
            result = manager.download_and_sync_instruments()
            
            self.stdout.write(
                self.style.SUCCESS(
                    f'Sync completed successfully!\n'
                    f'Created: {result["created"]}\n'
                    f'Updated: {result["updated"]}\n'
                    f'Failed: {result["failed"]}\n'
                    f'Total: {result["total"]}'
                )
            )
            
            if options['cleanup']:
                self.stdout.write('Cleaning up old instruments...')
                deleted_count = manager.cleanup_old_instruments(options['cleanup_days'])
                self.stdout.write(
                    self.style.SUCCESS(f'Cleaned up {deleted_count} old instruments')
                )
                
        except Exception as e:
            raise CommandError(f'Sync failed: {str(e)}')