import json
from datetime import timedelta
from asgiref.testing import ApplicationCommunicator
from channels.db import database_sync_to_async
from channels.layers import get_channel_layer
from django.contrib.auth.models import User
from django.db import transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework_simplejwt.tokens import AccessToken
from .models import Researcher, DirectMessage, Notification
from .realtime import group_name


@override_settings(REALTIME_ENABLED=True, CHANNEL_LAYERS={'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}})
class RealtimeSecurityTests(TransactionTestCase):
    def setUp(self):
        self.people = []
        for name in ['a', 'b', 'outsider']:
            u = User.objects.create_user(username=name)
            self.people.append(Researcher.objects.create(user=u, full_name=name, email=f'{name}@example.test'))
        self.a, self.b, self.c = self.people

    async def socket(self, person=None, token=None, origin='http://localhost:5173'):
        from research_backend.asgi import application
        c = ApplicationCommunicator(application, {'type': 'websocket', 'path': '/ws/communications/', 'query_string': b'', 'headers': [(b'origin', origin.encode())], 'subprotocols': []})
        await c.send_input({'type': 'websocket.connect'})
        opened = await c.receive_output(timeout=2)
        if opened['type'] == 'websocket.accept' and (person or token):
            token = token or str(AccessToken.for_user(person.user))
            await c.send_input({'type': 'websocket.receive', 'text': json.dumps({'type': 'authenticate', 'token': token})})
        return c, opened

    async def close(self, c):
        await c.send_input({'type': 'websocket.disconnect', 'code': 1000})
        await c.wait(timeout=2)

    async def test_untrusted_origin_cannot_connect(self):
        c, opened = await self.socket(origin='https://untrusted.example')
        self.assertEqual(opened['type'], 'websocket.close')
        await c.wait(timeout=2)

    async def test_valid_jwt_receives_only_own_group(self):
        c, _ = await self.socket(self.a)
        event = json.loads((await c.receive_output(timeout=2))['text'])
        self.assertEqual(event['researcher_id'], self.a.pk)
        layer = get_channel_layer()
        await layer.group_send(group_name(self.b.pk), {'type': 'communications.event', 'payload': {'type': 'foreign'}})
        self.assertTrue(await c.receive_nothing(timeout=.05))
        await layer.group_send(group_name(self.a.pk), {'type': 'communications.event', 'payload': {'type': 'own'}})
        self.assertEqual(json.loads((await c.receive_output(timeout=2))['text'])['type'], 'own')
        await self.close(c)

    async def test_invalid_or_expired_jwt_rejected(self):
        expired = AccessToken.for_user(self.a.user)
        expired.set_exp(from_time=timezone.now()-timedelta(minutes=3), lifetime=timedelta(seconds=1))
        for token in ['invalid', str(expired)]:
            c, _ = await self.socket(token=token)
            self.assertEqual((await c.receive_output(timeout=2))['code'], 4001)
            await self.close(c)

    async def test_inactive_account_rejected(self):
        token = str(AccessToken.for_user(self.a.user))
        await database_sync_to_async(User.objects.filter(pk=self.a.user_id).update)(is_active=False)
        c, _ = await self.socket(token=token)
        self.assertEqual((await c.receive_output(timeout=2))['code'], 4001)
        await self.close(c)

    async def test_malformed_frame_and_socket_writes_are_rejected(self):
        c, _ = await self.socket()
        await c.send_input({'type': 'websocket.receive', 'text': 'not json'})
        self.assertEqual((await c.receive_output(timeout=2))['code'], 4000)
        await self.close(c)
        c, _ = await self.socket(self.a)
        await c.receive_output(timeout=2)
        await c.send_input({'type': 'websocket.receive', 'text': json.dumps({'type': 'message.send', 'body': 'bypass HTTP'})})
        self.assertEqual((await c.receive_output(timeout=2))['code'], 4000)
        self.assertEqual(await database_sync_to_async(DirectMessage.objects.count)(), 0)
        await self.close(c)

    async def test_unauthenticated_socket_times_out(self):
        c, _ = await self.socket()
        self.assertEqual((await c.receive_output(timeout=6))['code'], 4001)
        await self.close(c)

    async def test_messages_publish_after_commit_and_not_after_rollback(self):
        import uuid
        a, _ = await self.socket(self.a)
        b, _ = await self.socket(self.b)
        c, _ = await self.socket(self.c)
        for socket in [a, b, c]:
            await socket.receive_output(timeout=2)

        @database_sync_to_async
        def write(rollback=False):
            try:
                with transaction.atomic():
                    DirectMessage.objects.create(sender=self.a, recipient=self.b, body='private committed message', client_id=uuid.uuid4())
                    if rollback:
                        raise ValueError('controlled rollback')
            except ValueError:
                pass
        await write(rollback=True)
        for socket in [a, b, c]:
            self.assertTrue(await socket.receive_nothing(timeout=.05))
        await write()
        for socket in [a, b]:
            event = json.loads((await socket.receive_output(timeout=2))['text'])
            self.assertEqual(event['message']['body'], 'private committed message')
        self.assertTrue(await c.receive_nothing(timeout=.05))
        for socket in [a, b, c]:
            await self.close(socket)

    async def test_notification_goes_only_to_its_recipient(self):
        a, _ = await self.socket(self.a)
        b, _ = await self.socket(self.b)
        for socket in [a, b]:
            await socket.receive_output(timeout=2)
        await database_sync_to_async(Notification.objects.create)(recipient=self.b, title='private', message='private')
        self.assertEqual(json.loads((await b.receive_output(timeout=2))['text'])['type'], 'notifications.changed')
        self.assertTrue(await a.receive_nothing(timeout=.05))
        await self.close(a); await self.close(b)

    async def test_broker_failure_is_not_reported_as_invalid_authentication(self):
        from unittest.mock import AsyncMock, patch
        with patch.object(get_channel_layer(), 'group_add', new=AsyncMock(side_effect=ConnectionError('controlled broker outage'))):
            c, _ = await self.socket(self.a)
            self.assertEqual((await c.receive_output(timeout=2))['code'], 4503)
            await self.close(c)

    def test_broker_failure_preserves_durable_message(self):
        import uuid
        from unittest.mock import patch
        with patch('core.realtime.get_channel_layer', side_effect=ConnectionError('controlled broker outage')):
            message = DirectMessage.objects.create(sender=self.a, recipient=self.b, body='durable', client_id=uuid.uuid4())
        self.assertTrue(DirectMessage.objects.filter(pk=message.pk, body='durable').exists())
