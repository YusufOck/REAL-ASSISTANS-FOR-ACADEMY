from django.db import connection, DatabaseError
from django.http import JsonResponse
from django.views.decorators.http import require_safe


@require_safe
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
    except DatabaseError:
        response = JsonResponse({'status': 'unavailable'}, status=503)
    else:
        response = JsonResponse({'status': 'ok'})
    revision = os.getenv('RENDER_GIT_COMMIT', '')
    if re.fullmatch(r'[0-9a-f]{40}', revision):
        response['X-ResearchOS-Revision'] = revision
    return response
import os
import re
