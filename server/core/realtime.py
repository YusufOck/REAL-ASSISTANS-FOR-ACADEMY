"""Commit-only, per-researcher events. Redis failures never undo a saved message."""
import logging
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.db import transaction
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

logger = logging.getLogger(__name__)


class RealtimeStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({'enabled': settings.REALTIME_ENABLED, 'path': '/ws/communications/'})


def group_name(researcher_id):
    return f'researcher.{researcher_id}'


def after_commit(researcher_ids, payload):
    if not settings.REALTIME_ENABLED:
        return
    ids = set(researcher_ids)

    def publish():
        try:
            layer = get_channel_layer()
            for pk in ids:
                async_to_sync(layer.group_send)(group_name(pk), {'type': 'communications.event', 'payload': payload})
        except Exception:
            # Never include credentials, tokens, Redis URL, or private payloads in logs.
            logger.warning('Realtime event unavailable; durable HTTP state remains available.')
    transaction.on_commit(publish)
