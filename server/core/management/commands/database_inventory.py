"""Private, read-only inventory. No credential values are printed or exported."""
import json
import os
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone


class Command(BaseCommand):
    requires_system_checks = []
    help = 'Export read-only schema/counts/researcher identifiers for reviewing legacy dummy records.'

    def add_arguments(self, parser):
        parser.add_argument('--output', required=True)

    def handle(self, *args, **opts):
        output=Path(opts['output'])
        repo=Path(__file__).resolve().parents[4]
        if output.resolve().is_relative_to(repo):raise CommandError('Save inventory outside the repository.')
        tables=('auth_user','researcher','project','project_researcher','researcher_skill','notification','collaboration_request','django_migrations')
        data={'created_at':timezone.now().isoformat(),'vendor':connection.vendor,'counts':{},'columns':{}}
        try:
            with transaction.atomic():
                with connection.cursor() as cur:
                    if connection.vendor=='postgresql':cur.execute('SET TRANSACTION READ ONLY')
                    available=set(connection.introspection.table_names(cur))
                    for table in tables:
                        if table not in available:continue
                        data['columns'][table]=[col.name for col in connection.introspection.get_table_description(cur,table)]
                        cur.execute('SELECT count(*) FROM '+connection.ops.quote_name(table));data['counts'][table]=cur.fetchone()[0]
                    if 'researcher' in available:
                        cur.execute('SELECT researcher_id, full_name, email, user_id FROM researcher ORDER BY researcher_id')
                        data['researchers']=[dict(zip(('researcher_id','full_name','email','user_id'),row)) for row in cur.fetchall()]
                    if 'django_migrations' in available:
                        cur.execute("SELECT name FROM django_migrations WHERE app=%s ORDER BY name",['core'])
                        data['core_migrations']=[row[0] for row in cur.fetchall()]
        except Exception:
            raise CommandError('Read-only inventory failed. Check connectivity, credentials and schema; no data was changed.') from None
        output.parent.mkdir(parents=True,exist_ok=True)
        fd=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w') as stream:json.dump(data,stream,indent=2,default=str)
        self.stdout.write('Private inventory saved to '+str(output))
