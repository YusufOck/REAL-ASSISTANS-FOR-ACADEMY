import uuid
from django.contrib.auth.models import User
from django.core.cache import cache
from rest_framework.test import APITestCase
from core.models import Researcher, DirectMessage, Notification


class MessagingTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.people = []
        for name in ['sender', 'recipient', 'outsider', 'staff']:
            user = User.objects.create_user(username=name, is_staff=name == 'staff')
            self.people.append(Researcher.objects.create(user=user, full_name=name, email=f'{name}@example.test'))
        self.a, self.b, self.c, self.staff = self.people
        self.client.force_authenticate(self.a.user)

    def send(self, **overrides):
        data = {'recipient_id': self.b.pk, 'body': ' Hello researcher ', 'client_id': str(uuid.uuid4()), **overrides}
        return self.client.post('/api/messages/', data, format='json')

    def test_authentication_and_peer_are_required(self):
        self.assertEqual(self.client.get('/api/messages/').status_code, 400)
        self.client.force_authenticate(None)
        self.assertEqual(self.send().status_code, 401)
        self.assertEqual(self.client.get('/api/notifications/feed/').status_code, 401)

    def test_send_is_private_and_sender_cannot_be_forged(self):
        r = self.send(sender_id=self.c.pk)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['sender_id'], self.a.pk)
        self.assertEqual(r.data['body'], 'Hello researcher')
        for person in [self.c, self.staff]:
            self.client.force_authenticate(person.user)
            self.assertEqual(self.client.get(f'/api/messages/?peer={self.b.pk}').data['count'], 0)
            self.assertEqual(self.client.get('/api/messages/threads/').data['count'], 0)
        self.client.force_authenticate(self.b.user)
        self.assertEqual(self.client.get(f'/api/messages/?peer={self.a.pk}').data['count'], 1)

    def test_idempotent_retry_and_conflicting_reuse(self):
        key = str(uuid.uuid4())
        a = self.send(client_id=key)
        b = self.send(client_id=key)
        self.assertEqual((a.status_code, b.status_code), (201, 200))
        self.assertEqual(a.data['id'], b.data['id'])
        self.assertEqual(self.send(client_id=key, body='different').status_code, 409)
        self.assertEqual(DirectMessage.objects.count(), 1)

    def test_invalid_messages_and_inactive_accounts(self):
        for data in [{'body': ''}, {'body': '  '}, {'body': 'x' * 4001}, {'client_id': 'invalid'}, {'recipient_id': self.a.pk}]:
            self.assertEqual(self.send(**data).status_code, 400)
        self.assertEqual(self.send(recipient_id=999999).status_code, 404)
        self.b.user.is_active = False
        self.b.user.save()
        self.assertEqual(self.send().status_code, 400)

    def test_threads_unread_counts_and_acknowledgement_boundary(self):
        one = self.send().data['id']
        two = self.send(body='newer').data['id']
        self.client.force_authenticate(self.b.user)
        feed = self.client.get('/api/notifications/feed/').data
        self.assertEqual(feed['message_unread_count'], 2)
        thread = self.client.get('/api/messages/threads/').data['results'][0]
        self.assertEqual((thread['peer_id'], thread['unread_count'], thread['last_message']), (self.a.pk, 2, 'newer'))
        response = self.client.post('/api/messages/read/', {'peer_id': self.a.pk, 'through_id': one})
        self.assertEqual(response.data['updated'], 1)
        self.assertEqual(self.client.get('/api/notifications/feed/').data['message_unread_count'], 1)
        self.assertIsNone(DirectMessage.objects.get(pk=two).read_at)
        self.assertEqual(self.client.post('/api/messages/read/', {'peer_id': self.a.pk, 'through_id': one}).data['updated'], 0)
        self.client.force_authenticate(self.a.user)
        delta = self.client.get(f'/api/messages/?peer={self.b.pk}&after={two}').data
        self.assertEqual(delta['results'], [])
        self.assertEqual(delta['read_through'], one)

    def test_outsider_cannot_mark_messages_read_or_modify_history(self):
        pk = self.send().data['id']
        self.client.force_authenticate(self.c.user)
        self.assertEqual(self.client.post('/api/messages/read/', {'peer_id': self.a.pk, 'through_id': pk}).status_code, 404)
        self.assertEqual(self.client.patch(f'/api/messages/{pk}/', {'body': 'changed'}).status_code, 404)
        self.assertEqual(self.client.delete(f'/api/messages/{pk}/').status_code, 404)
        self.assertIsNone(DirectMessage.objects.get(pk=pk).read_at)

    def test_pagination_incremental_order_and_before_history(self):
        DirectMessage.objects.bulk_create([DirectMessage(sender=self.a, recipient=self.b, body=str(i), client_id=uuid.uuid4()) for i in range(63)])
        response = self.client.get(f'/api/messages/?peer={self.b.pk}')
        self.assertEqual(len(response.data['results']), 50)
        self.assertIsNotNone(response.data['next'])
        oldest = response.data['results'][-1]['id']
        older = self.client.get(f'/api/messages/?peer={self.b.pk}&before={oldest}').data
        self.assertEqual(older['count'], 13)
        latest = response.data['results'][0]['id']
        new = self.send(body='arrival').data['id']
        after = self.client.get(f'/api/messages/?peer={self.b.pk}&after={latest}').data
        self.assertEqual([x['id'] for x in after['results']], [new])
        self.assertEqual(self.client.get(f'/api/messages/?peer={self.b.pk}&after=oops').status_code, 400)

    def test_send_rate_is_bounded(self):
        for _ in range(30):
            self.assertEqual(self.send().status_code, 201)
        self.assertEqual(self.send().status_code, 429)

    def test_notification_feed_does_not_leak_or_compute_recommendations(self):
        Notification.objects.create(recipient=self.a, title='Mine', message='private')
        Notification.objects.create(recipient=self.c, title='Foreign', message='secret')
        from unittest.mock import patch
        with patch('core.serializers.get_collaboration_suggestions', side_effect=AssertionError('Expensive suggestions must not run')):
            data = self.client.get('/api/notifications/feed/').data
        self.assertEqual(data['unread_count'], 1)
        self.assertEqual(data['researcher_id'], self.a.pk)
        self.assertEqual([x['title'] for x in data['notifications']], ['Mine'])
