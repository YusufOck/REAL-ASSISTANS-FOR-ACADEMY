# server/core/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from .models import Researcher, Tag, EntityTag, CollaborationRequest, Notification, ProjectResearcher
import re
from .models import ResearcherSkill
from .services import generate_embedding
from django.db.models.signals import post_delete
from .models import DirectMessage
from .realtime import after_commit
from django.conf import settings


@receiver(post_save, sender=DirectMessage)
def direct_message_created(sender, instance, created, **kwargs):
    if not created or not settings.REALTIME_ENABLED:
        return
    after_commit([instance.sender_id, instance.recipient_id], {
        'type': 'message.created',
        'message': {
            'id': instance.pk, 'sender_id': instance.sender_id, 'recipient_id': instance.recipient_id,
            'body': instance.body, 'client_id': str(instance.client_id),
            'created_at': instance.created_at.isoformat(), 'read_at': None,
            'sender_name': instance.sender.full_name, 'recipient_name': instance.recipient.full_name,
        },
    })


@receiver(post_save, sender=Notification)
@receiver(post_delete, sender=Notification)
def notification_changed(sender, instance, **kwargs):
    after_commit([instance.recipient_id], {'type': 'notifications.changed'})



# ---------------------------------------------------------
# 1. EXISTING: AUTOMATIC TAGGING (AUTO TAGGING)
# ---------------------------------------------------------
@receiver(post_save, sender=Researcher)
def auto_tag_researcher(sender, instance, created, **kwargs):
    if not instance.bio: return
    all_tags = Tag.objects.all()
    found_tags = []
    for tag in all_tags:
        pattern = r'\b' + re.escape(tag.name) + r'\b'
        if re.search(pattern, instance.bio, re.IGNORECASE):
            found_tags.append(tag)
    for tag in found_tags:
        EntityTag.objects.get_or_create(
            entity_type='researcher',
            entity_id=instance.researcher_id,
            tag=tag
        )
