"""Durable, explicit AI jobs. No network calls from model signals or API saves."""
import hashlib
import json
import os
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from .models import AnalysisJob, Project, Researcher, ResearcherSkill, Skill
from . import services


def fingerprint(obj):
    if isinstance(obj, Researcher):
        data = [obj.bio, obj.title, obj.department_id, obj.skills]
    else:
        data = [obj.title, obj.summary, obj.requirements]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def enqueue(obj, kind='profile'):
    fields = {'researcher': obj} if isinstance(obj, Researcher) else {'project': obj}
    with transaction.atomic():
        AnalysisJob.objects.filter(**fields, status='pending').update(status='superseded')
        job = AnalysisJob.objects.create(**fields, fingerprint=fingerprint(obj), kind=kind)
        if isinstance(obj, Researcher):
            Researcher.objects.filter(pk=obj.pk).update(is_analyzing=True)
            obj.is_analyzing = True
    return job


def sync_skills(researcher, scores):
    """Called in the same transaction as the JSON update."""
    ResearcherSkill.objects.filter(researcher=researcher).delete()
    rows = []
    for name, level in scores.items():
        skill, _ = Skill.objects.get_or_create(name=name)
        rows.append(ResearcherSkill(researcher=researcher, skill=skill, level=level))
    ResearcherSkill.objects.bulk_create(rows)


def refresh_skills_from_rows(researcher_id):
    """Keep administrative row edits consistent without external I/O."""
    with transaction.atomic():
        researcher = Researcher.objects.select_for_update().filter(pk=researcher_id).first()
        if researcher is None:
            return
        scores = {row.skill.name: row.level for row in researcher.researcher_skills.select_related('skill')}
        Researcher.objects.filter(pk=researcher_id).update(skills=scores)
        researcher.skills = scores
        if scores or (researcher.bio or '').strip():
            enqueue(researcher, kind='embedding')
        else:
            AnalysisJob.objects.filter(researcher=researcher,status='pending').update(status='superseded')
            Researcher.objects.filter(pk=researcher_id).update(embedding=None,embedding_model='',is_analyzing=False)


def process_one():
    # A worker killed during an API request can be recovered after its lease expires.
    AnalysisJob.objects.filter(status='processing', updated_at__lt=timezone.now()-timedelta(minutes=10)).update(status='pending')
    job = AnalysisJob.objects.filter(status='pending').order_by('created_at', 'pk').first()
    if not job:
        return False
    if not AnalysisJob.objects.filter(pk=job.pk, status='pending').update(status='processing', updated_at=timezone.now()):
        return True
    target = job.researcher or job.project
    try:
        if fingerprint(target) != job.fingerprint:
            AnalysisJob.objects.filter(pk=job.pk).update(status='superseded', updated_at=timezone.now())
            return True
        if job.researcher_id:
            scores = target.skills or {}
            if job.kind == 'profile':
                scores, _ = services.analyze_skills_with_gemini(target.bio, target.department.name if target.department else 'General Academic')
            vector = services.generate_embedding(f'{target.title or ""}. {target.bio or ""}. Skills: {json.dumps(scores, sort_keys=True)}')
        else:
            vector = services.generate_embedding(f'{target.title}. {target.summary or ""}. Needs: {target.requirements or ""}')
        with transaction.atomic():
            current = type(target).objects.select_for_update().get(pk=target.pk)
            if fingerprint(current) != job.fingerprint:
                AnalysisJob.objects.filter(pk=job.pk).update(status='superseded', updated_at=timezone.now())
                return True
            if job.researcher_id:
                sync_skills(current, scores)
                current.skills = scores
                current.embedding = vector
                current.embedding_model = os.getenv('GEMINI_EMBEDDING_MODEL', 'gemini-embedding-001')
                current.is_analyzing = False
                current.save(update_fields=['skills', 'embedding', 'embedding_model', 'is_analyzing'])
                # Other profiles' changes can invalidate caches: compute suggestions on read.
            else:
                current.embedding = vector
                current.embedding_model = os.getenv('GEMINI_EMBEDDING_MODEL', 'gemini-embedding-001')
                current.save(update_fields=['embedding', 'embedding_model'])
            AnalysisJob.objects.filter(pk=job.pk).update(status='completed', error='', updated_at=timezone.now())
    except services.AIServiceError as exc:
        AnalysisJob.objects.filter(pk=job.pk).update(status='failed', error=str(exc), updated_at=timezone.now())
    except Exception:
        # Do not log biography, provider payloads, database credentials, or API keys.
        AnalysisJob.objects.filter(pk=job.pk).update(status='failed', error='Analysis failed; inspect server configuration.', updated_at=timezone.now())
    finally:
        if job.researcher_id and not AnalysisJob.objects.filter(researcher_id=job.researcher_id, status__in=['pending','processing']).exists():
            Researcher.objects.filter(pk=job.researcher_id).update(is_analyzing=False)
    return True
