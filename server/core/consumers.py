import asyncio
import json
import time
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.conf import settings
from rest_framework_simplejwt.authentication import JWTAuthentication
from .models import Researcher
from .realtime import group_name


@database_sync_to_async
def authenticate(token):
    auth = JWTAuthentication()
    validated = auth.get_validated_token(token)
    user = auth.get_user(validated)
    profile = Researcher.objects.get(user=user)
    return profile.pk, min(300, max(0, int(validated['exp']) - int(time.time())))


class CommunicationsConsumer(AsyncJsonWebsocketConsumer):
    async def receive(self, text_data=None, bytes_data=None, **kwargs):
        if bytes_data is not None or not text_data or len(text_data) > 8192:
            await self.close(code=4000)
            return
        try:
            content = json.loads(text_data)
        except (ValueError, TypeError):
            await self.close(code=4000)
            return
        await self.receive_json(content)

    async def connect(self):
        self.profile_id = None
        self.deadline = None
        if not settings.REALTIME_ENABLED:
            await self.close(code=4503)
            return
        # Authenticate in the first encrypted frame, never in URLs or access logs.
        await self.accept()
        self.deadline = asyncio.create_task(self.expire(5))

    async def expire(self, delay):
        await asyncio.sleep(delay)
        await self.close(code=4001)

    async def receive_json(self, content, **kwargs):
        if not isinstance(content, dict):
            await self.close(code=4000)
            return
        if self.profile_id:
            if content.get('type') == 'ping':
                await self.send_json({'type': 'pong'})
            else:
                # All writes keep the existing authorized, idempotent HTTP API.
                await self.close(code=4000)
            return
        token = content.get('token')
        if content.get('type') != 'authenticate' or not isinstance(token, str) or len(token) > 4096:
            await self.close(code=4001)
            return
        try:
            profile_id, lifetime = await authenticate(token)
            if lifetime <= 0:
                raise ValueError
        except Exception:
            await self.close(code=4001)
            return
        try:
            await self.channel_layer.group_add(group_name(profile_id), self.channel_name)
        except Exception:
            await self.close(code=4503)
            return
        self.profile_id = profile_id
        self.deadline.cancel()
        self.deadline = asyncio.create_task(self.expire(lifetime))
        await self.send_json({'type': 'ready', 'researcher_id': profile_id})

    async def communications_event(self, event):
        if self.profile_id:
            await self.send_json(event['payload'])

    async def disconnect(self, close_code):
        if self.deadline:
            self.deadline.cancel()
        if self.profile_id:
            try:
                await self.channel_layer.group_discard(group_name(self.profile_id), self.channel_name)
            except Exception:
                pass
