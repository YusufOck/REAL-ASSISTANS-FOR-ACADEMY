"""Private researcher messages; even staff can read only their own conversations."""
from django.db.models import Q, OuterRef, Subquery, Count, Max
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, viewsets, mixins
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from rest_framework.throttling import UserRateThrottle
from .models import DirectMessage, Researcher
from .realtime import after_commit


class MessageSerializer(serializers.ModelSerializer):
    recipient_id = serializers.IntegerField(min_value=1)
    sender_id = serializers.IntegerField(read_only=True)
    body = serializers.CharField(max_length=4000, trim_whitespace=True)
    client_id = serializers.UUIDField()

    class Meta:
        model = DirectMessage
        fields = ['id', 'sender_id', 'recipient_id', 'body', 'client_id', 'created_at', 'read_at']
        read_only_fields = ['id', 'created_at', 'read_at']
        # Idempotence is handled by create, not a serializer uniqueness rejection.
        validators = []


class ReadSerializer(serializers.Serializer):
    peer_id = serializers.IntegerField(min_value=1)
    through_id = serializers.IntegerField(min_value=1)


class MessagePagination(PageNumberPagination):
    page_size = 50


class SendThrottle(UserRateThrottle):
    scope = 'direct_message_send'
    rate = '30/min'


class DirectMessageViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = MessageSerializer
    pagination_class = MessagePagination

    def me(self):
        if not hasattr(self, '_me'):
            self._me = get_object_or_404(Researcher, user=self.request.user)
        return self._me

    def get_throttles(self):
        return [SendThrottle()] if self.action == 'create' else []

    def get_queryset(self):
        me = self.me()
        try:
            peer = int(self.request.query_params.get('peer', ''))
            if peer < 1 or peer == me.pk:
                raise ValueError
        except (ValueError, TypeError):
            raise ValidationError({'peer': 'Choose another researcher.'})
        get_object_or_404(Researcher, pk=peer)
        rows = DirectMessage.objects.filter(Q(sender=me, recipient_id=peer) | Q(sender_id=peer, recipient=me))
        for key in ('after', 'before'):
            if key in self.request.query_params:
                try:
                    value = int(self.request.query_params[key])
                    if value < 1:
                        raise ValueError
                except (ValueError, TypeError):
                    raise ValidationError({key: 'A positive message ID is required.'})
                rows = rows.filter(**{'id__gt' if key == 'after' else 'id__lt': value})
        return rows.order_by('id' if 'after' in self.request.query_params else '-id')

    def create(self, request, *args, **kwargs):
        me = self.me()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        recipient = get_object_or_404(Researcher, pk=data['recipient_id'])
        if recipient.pk == me.pk or not recipient.user_id or not recipient.user.is_active:
            raise ValidationError({'recipient_id': 'Choose another active researcher account.'})
        message, created = DirectMessage.objects.get_or_create(
            sender=me, client_id=data['client_id'],
            defaults={'recipient': recipient, 'body': data['body']},
        )
        if message.recipient_id != recipient.pk or message.body != data['body']:
            return Response({'detail': 'This send identifier was already used for a different message.'}, status=409)
        return Response(self.get_serializer(message).data, status=201 if created else 200)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response.data['read_through'] = DirectMessage.objects.filter(
            sender=self.me(), recipient_id=int(request.query_params['peer']), read_at__isnull=False,
        ).aggregate(last=Max('id'))['last'] or 0
        return response

    @action(detail=False, methods=['get'])
    def threads(self, request):
        me = self.me()
        pair = DirectMessage.objects.filter(
            Q(sender=me, recipient_id=OuterRef('pk')) | Q(sender_id=OuterRef('pk'), recipient=me)
        ).order_by('-id')
        unread = DirectMessage.objects.filter(sender_id=OuterRef('pk'), recipient=me, read_at__isnull=True).order_by().values('sender_id').annotate(n=Count('pk')).values('n')
        peers = Researcher.objects.exclude(pk=me.pk).annotate(
            last_id=Subquery(pair.values('id')[:1]),
            last_body=Subquery(pair.values('body')[:1]),
            last_created_at=Subquery(pair.values('created_at')[:1]),
            unread=Subquery(unread),
        ).filter(last_id__isnull=False).order_by('-last_id')
        page = self.paginate_queryset(peers)
        return self.get_paginated_response([{
            'peer_id': p.pk, 'full_name': p.full_name, 'last_message': p.last_body,
            'last_message_id': p.last_id, 'last_created_at': p.last_created_at,
            'unread_count': p.unread or 0,
        } for p in page])

    @action(detail=False, methods=['post'])
    def read(self, request):
        me = self.me()
        serializer = ReadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        # A caller cannot acknowledge messages they have not received in this pair.
        get_object_or_404(DirectMessage, pk=data['through_id'], sender_id=data['peer_id'], recipient=me)
        updated = DirectMessage.objects.filter(
            sender_id=data['peer_id'], recipient=me, id__lte=data['through_id'], read_at__isnull=True,
        ).update(read_at=timezone.now())
        if updated:
            after_commit([data['peer_id'], me.pk], {
                'type': 'messages.read', 'reader_id': me.pk, 'through_id': data['through_id'],
            })
        return Response({'updated': updated})
