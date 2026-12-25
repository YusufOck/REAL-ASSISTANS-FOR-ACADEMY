# server/core/serializers.py
from rest_framework import serializers
from django.contrib.auth.models import User
from drf_spectacular.utils import extend_schema_field
from django.db.models import Q
from .models import (
    Department, Researcher, Project, Publication,
    FundingAgency, FundingAgencyGrant, Tag,
    EntityTag, Skill, ProjectResearcher, CollaborationRequest, Notification, ResearcherSkill
)
from .services import get_collaboration_suggestions

# --- 1. TEMEL MODEL SERIALIZER'LAR ---

class PublicationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Publication
        fields = ['publication_id', 'title', 'venue', 'year', 'doi', 'project', 'created_at']

class FundingAgencySerializer(serializers.ModelSerializer):
    class Meta:
        model = FundingAgency
        fields = ['funding_agency_id', 'name', 'country', 'website']

class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = '__all__'

class FundingAgencyGrantSerializer(serializers.ModelSerializer):
    class Meta:
        model = FundingAgencyGrant
        fields = ['grant_id', 'project', 'funding_agency', 'program_name', 'amount', 'currency', 'start_date', 'end_date']

class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ['tag_id', 'name']

class EntityTagSerializer(serializers.ModelSerializer):
    class Meta:
        model = EntityTag
        fields = ['entity_tag_id', 'entity_type', 'entity_id', 'tag']

class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ['skill_id', 'name']

class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        # 🚀 KRİTİK: 'id' yerine modeldeki 'notification_id' mühürlendi
        fields = ['notification_id', 'title', 'message', 'is_read', 'created_at', 'request_id']
        read_only_fields = ['notification_id', 'title', 'message', 'created_at', 'request_id']

class SimpleNotificationSerializer(serializers.ModelSerializer):
    """🚀 HIZ VE BİLGİ MÜHRÜ: Dashboard için hafif paket."""
    class Meta:
        model = Notification
        fields = ['notification_id', 'title', 'message', 'is_read', 'created_at', 'request_id']
        read_only_fields = ['notification_id', 'title', 'message', 'created_at', 'request_id']

# --- 2. ANA ARAŞTIRMACI MOTORU (DASHBOARD VE LİSTE) ---

class ResearcherListSerializer(serializers.ModelSerializer):
    """⚡ HIZ MÜHRÜ: Arama listelerinde kullanılan hafif paket."""
    department_name = serializers.CharField(source='department.name', read_only=True)
    class Meta:
        model = Researcher
        fields = ['researcher_id', 'full_name', 'email', 'role', 'title', 'department_name']

class ResearcherMeSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.name', read_only=True)
    notif_count = serializers.SerializerMethodField()
    skills = serializers.JSONField(read_only=True)
    notifications = serializers.SerializerMethodField()
    suggestions = serializers.SerializerMethodField()
    analysis_status = serializers.SerializerMethodField()
    analysis_error = serializers.SerializerMethodField()

    def get_suggestions(self, obj):
        return get_collaboration_suggestions(obj.pk)

    def get_analysis_status(self, obj):
        job = self._analysis_job(obj)
        return job.status if job else 'not_started'

    def get_analysis_error(self, obj):
        job = self._analysis_job(obj)
        return job.error if job and job.status == 'failed' else ''

    def _analysis_job(self, obj):
        if hasattr(obj, 'latest_analysis_jobs'):
            return next(iter(obj.latest_analysis_jobs), None)
        if not hasattr(self, '_analysis_jobs'):
            self._analysis_jobs = {}
        key = (obj._meta.label, obj.pk)
        if key not in self._analysis_jobs:
            self._analysis_jobs[key] = obj.analysisjob_set.order_by('-pk').first()
        return self._analysis_jobs[key]

    class Meta:
        model = Researcher
        fields = [
            'researcher_id', 'full_name', 'role', 'title', 'bio', 'department',
            'department_name', 'skills', 'is_analyzing', 'notifications', 'notif_count', 'suggestions', 'analysis_status', 'analysis_error'
        ]

    def get_notif_count(self, obj):
        return obj.notifications.filter(is_read=False).count()

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_notifications(self, obj):
        """Dashboard bildirim kutusu ve Review Modal içeriği."""
        notes = list(obj.notifications.all().order_by('-created_at')[:15])
        requests_by_id = {
            item.request_id: item for item in CollaborationRequest.objects.filter(
                request_id__in={note.request_id for note in notes if note.request_id}
            ).select_related('sender', 'receiver', 'project')
        }
        result = []
        for n in notes:
            req = requests_by_id.get(n.request_id)
            person = (req.sender if req.receiver_id == obj.pk else req.receiver) if req else None

            result.append({
                'notification_id': n.notification_id,
                'id': n.notification_id,
                'title': n.title,
                'message': n.message,
                'request_id': n.request_id,
                'is_read': n.is_read,
                'is_actionable': bool(req),
                'can_respond': bool(req and req.receiver_id == obj.pk and req.status == 'pending'),
                'project_id': req.project_id if req else None,
                'rejection_note': req.response_message if req else '',
                'response_message': req.response_message if req else '',
                'created_at': n.created_at.isoformat(),
                'sender_name': person.full_name if person else "System",
                'sender_title': person.title if person else '',
                'project_name': req.project.title if req else "General",
                'status': req.status if req else 'completed',
                # 🚀 MÜHÜR: Bionun modalda görünmesi için buraya ekledik
                'sender_bio': person.bio if person and person.bio else "Biography not provided.",
                'request_message': req.message if req else ""
            })
        return result

class ResearcherSerializer(serializers.ModelSerializer):
    """Tam profil detay sayfası için kullanılan ağır serializer."""
    department_name = serializers.CharField(source='department.name', read_only=True)
    suggestions = serializers.SerializerMethodField()
    received_requests = serializers.SerializerMethodField()
    projects = serializers.SerializerMethodField()
    notifications = serializers.SerializerMethodField()
    skills_list = serializers.SerializerMethodField()

    class Meta:
        model = Researcher
        fields = '__all__'
        read_only_fields = ['user', 'embedding', 'embedding_model', 'suggestions_json', 'is_analyzing', 'created_at']

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get('request')
        if isinstance(self.instance, Researcher) and (not request or (self.instance.user_id != request.user.pk and not request.user.is_staff)):
            for name in ('notifications', 'received_requests', 'suggestions', 'suggestions_json', 'embedding', 'embedding_model', 'user'):
                fields.pop(name, None)
        return fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        if not request or (instance.user_id != request.user.pk and not request.user.is_staff):
            for key in ('notifications', 'received_requests', 'suggestions', 'suggestions_json', 'embedding', 'embedding_model', 'user'):
                data.pop(key, None)
        return data

    def validate_role(self, value):
        request = self.context.get('request')
        if self.instance and not request.user.is_staff and value != self.instance.role:
            raise serializers.ValidationError('Only an administrator can change your role.')
        return value

    def validate_skills(self, value):
        if not isinstance(value, dict) or len(value) > 50:
            raise serializers.ValidationError('Skills must be an object with at most 50 entries.')
        for name, score in value.items():
            if not isinstance(name, str) or not name.strip() or len(name) > 100 or isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= 100:
                raise serializers.ValidationError('Each skill needs a name and integer score from 0 to 100.')
        return value

    def update(self, instance, validated_data):
        from django.db import transaction
        from .analysis import sync_skills
        with transaction.atomic():
            instance = Researcher.objects.select_for_update().get(pk=instance.pk)
            instance = super().update(instance, validated_data)
            if 'skills' in validated_data:
                sync_skills(instance, validated_data['skills'])
        return instance

    def get_skills_list(self, obj):
        return [rs.skill.name for rs in obj.researcher_skills.all()]

    def get_notifications(self, obj):
        # Detay sayfasında da MeSerializer mantığını kullanıyoruz
        return ResearcherMeSerializer().get_notifications(obj)

    def get_projects(self, obj):
        from .models import Project
        projs = Project.objects.filter(Q(pi=obj) | Q(memberships__researcher=obj)).distinct()
        return [{
            'project_id': p.project_id,
            'title': p.title,
            'status': p.phase,
            'my_role': 'PI' if p.pi_id == obj.pk else 'Member'
        } for p in projs]

    def get_received_requests(self, obj):
        requests = CollaborationRequest.objects.filter(receiver=obj, status='pending').select_related('sender', 'project')
        return [{
            'request_id': r.request_id,
            'sender_name': r.sender.full_name,
            'project_name': r.project.title,
            'status': r.status
        } for r in requests]

    def get_suggestions(self, obj):
        return get_collaboration_suggestions(obj.pk)

# --- 3. AKSİYON VE KAYIT SERIALIZER'LARI ---

class ResearcherOnboardSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, required=True)
    department_id = serializers.IntegerField()
    role = serializers.ChoiceField(choices=['student', 'academician'], default='student')
    title = serializers.CharField(required=False, allow_blank=True)
    bio = serializers.CharField(required=False, allow_blank=True)
    create_project = serializers.DictField(required=False)

    def validate_password(self, value):
        from django.contrib.auth.password_validation import validate_password
        validate_password(value)
        return value

    def validate_department_id(self, value):
        if not Department.objects.filter(pk=value).exists():
            raise serializers.ValidationError('Department does not exist.')
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(username__iexact=value).exists() or Researcher.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('An account already exists for this email.')
        return value

class SendCollaborationRequestSerializer(serializers.Serializer):
    receiver_id = serializers.IntegerField()
    project_id = serializers.IntegerField()
    request_type = serializers.ChoiceField(choices=['invite', 'join_request'])
    message = serializers.CharField(required=False, allow_blank=True)

class RespondCollaborationRequestSerializer(serializers.Serializer):
    request_id = serializers.IntegerField()
    status = serializers.ChoiceField(choices=['accepted', 'rejected'])
    response_message = serializers.CharField(required=False, allow_blank=True)

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    class Meta:
        model = User
        fields = ('username', 'password', 'email', 'first_name', 'last_name')
    def validate_password(self, value):
        from django.contrib.auth.password_validation import validate_password
        validate_password(value)
        return value

    def create(self, validated_data):
        from django.db import transaction
        with transaction.atomic():
            user = User.objects.create_user(**validated_data)
            Researcher.objects.create(user=user, email=user.email or user.username, full_name=user.get_full_name() or user.username)
        return user

# --- 4. ANALİTİK VE PROJE ---

class DashboardStatsSerializer(serializers.Serializer):
    total_researchers = serializers.IntegerField()
    total_projects = serializers.IntegerField()
    total_publications = serializers.IntegerField()

class NetworkNodeSerializer(serializers.Serializer):
    id = serializers.IntegerField(); label = serializers.CharField(); group = serializers.CharField(required=False); title = serializers.CharField(required=False, allow_null=True)

class NetworkEdgeSerializer(serializers.Serializer):
    from_id = serializers.IntegerField(source='from'); to = serializers.IntegerField(); value = serializers.IntegerField(); type = serializers.CharField()

class FundingSerializer(serializers.ModelSerializer):
    agency_name = serializers.CharField(source='funding_agency.name', read_only=True)
    class Meta:
        model = FundingAgencyGrant
        fields = ['grant_id', 'agency_name', 'amount', 'currency', 'start_date', 'end_date']

class NetworkGraphSerializer(serializers.Serializer):
    nodes = NetworkNodeSerializer(many=True); edges = NetworkEdgeSerializer(many=True)

class ProjectMemberSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source='researcher.full_name', read_only=True)
    researcher_id = serializers.IntegerField(source='researcher.researcher_id', read_only=True)
    class Meta:
        model = ProjectResearcher
        fields = ['researcher_id', 'full_name', 'role']


class ProjectParticipantSerializer(serializers.Serializer):
    researcher_id = serializers.PrimaryKeyRelatedField(source='researcher', queryset=Researcher.objects.all())
    role = serializers.CharField(max_length=100, required=False, default='Researcher')

class ProjectSerializer(serializers.ModelSerializer):
    # 🛰️ MÜHÜR: Proje yöneticisinin ismini doğrudan pakete ekliyoruz
    pi_name = serializers.CharField(source='pi.full_name', read_only=True)
    members = ProjectMemberSerializer(many=True, read_only=True, source='memberships')
    funding = FundingSerializer(many=True, read_only=True, source='funding_grants')
    analysis_status = serializers.SerializerMethodField()
    analysis_error = serializers.SerializerMethodField()

    def validate(self, attrs):
        start = attrs.get('start_date', getattr(self.instance, 'start_date', None))
        end = attrs.get('end_date', getattr(self.instance, 'end_date', None))
        if start is not None and end is not None and end < start:
            raise serializers.ValidationError({'end_date': 'End date must be on or after the start date.'})
        return attrs

    def validate_estimated_budget(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError('Estimated budget cannot be negative.')
        return value

    def get_analysis_status(self, obj):
        return ResearcherMeSerializer().get_analysis_status(obj)

    def get_analysis_error(self, obj):
        return ResearcherMeSerializer().get_analysis_error(obj)

    class Meta:
        model = Project
        fields = '__all__' # pi_name artık bu paketin içinde
        read_only_fields = ['pi', 'embedding', 'embedding_model', 'created_at']
