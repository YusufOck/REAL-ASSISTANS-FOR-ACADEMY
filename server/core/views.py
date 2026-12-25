# core/views.py
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from django.db.models import Count, Q, F, Prefetch
from django.contrib.auth.models import User
import itertools # For network relationships
from django.db.models import F
from rest_framework import viewsets, status, filters, permissions, generics
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
import threading
from rest_framework.response import Response
from rest_framework.decorators import action
from .models import Researcher
from .serializers import ResearcherMeSerializer, ResearcherSerializer # 🛡️ Lightweight and Full Serializer
# Models and Serializers (ALL PRESERVED)
from .models import *
from .serializers import *
from .services import get_collaboration_suggestions, generate_embedding, analyze_skills_with_gemini
from .permissions import IsAcademicianOrReadOnly, IsResearcherOwnerOrReadOnly, IsProjectLeadOrReadOnly, IsAdminOrReadOnly
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError, MethodNotAllowed
from .serializers import (
    ProjectSerializer,
    DepartmentSerializer,  # 🛡️ THIS IS THE MISSING LINE
    NotificationSerializer,
    TagSerializer,
    EntityTagSerializer,
    SkillSerializer,
    FundingAgencySerializer,
    FundingAgencyGrantSerializer,
    ResearcherSerializer,
    ResearcherOnboardSerializer,
    PublicationSerializer,
    NetworkGraphSerializer,
    DashboardStatsSerializer,
    SendCollaborationRequestSerializer,
    RespondCollaborationRequestSerializer,
    RegisterSerializer,
    NetworkNodeSerializer,
    NetworkEdgeSerializer
)
# -------------------------
#  Simple CRUD ViewSets (Full list for URLs.py dependencies)
# -------------------------
from rest_framework.pagination import PageNumberPagination

class StandardResultsSetPagination(PageNumberPagination):
    page_size = 10  # How many users should be shown per page?
    page_size_query_param = 'page_size'
    max_page_size = 100


class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.order_by('department_id')
    serializer_class = DepartmentSerializer
    permission_classes = [IsAdminOrReadOnly]

class TagViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsAdminOrReadOnly]
    queryset = Tag.objects.all().order_by('tag_id')
    serializer_class = TagSerializer

class EntityTagViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsAdminOrReadOnly]
    queryset = EntityTag.objects.all().order_by('entity_tag_id')
    serializer_class = EntityTagSerializer

class SkillViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsAdminOrReadOnly]
    queryset = Skill.objects.all().order_by('skill_id')
    serializer_class = SkillSerializer

class FundingAgencyViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsAdminOrReadOnly]
    queryset = FundingAgency.objects.all().order_by('funding_agency_id')
    serializer_class = FundingAgencySerializer

    @action(detail=True, methods=['get'])
    def projects(self, request, pk=None):
        # ORM Conversion: Autonomously fetch related projects
        projects = Project.objects.filter(funding_grants__funding_agency_id=pk).distinct().values('project_id', 'title', 'phase')
        return Response(list(projects))

class FundingAgencyGrantViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsAdminOrReadOnly]
    queryset = FundingAgencyGrant.objects.all().order_by('grant_id')
    serializer_class = FundingAgencyGrantSerializer

# -------------------------
#  MAIN ENGINE: RESEARCHER VIEWSET
# -------------------------

class ResearcherViewSet(viewsets.ModelViewSet):
    queryset = Researcher.objects.all().order_by('researcher_id')
    serializer_class = ResearcherSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action == 'onboard':
            return [AllowAny()]
        if self.action in ('send_request', 'respond_request', 'me', 'skills', 'projects', 'list', 'retrieve'):
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsResearcherOwnerOrReadOnly()]

    def create(self, request, *args, **kwargs):
        raise MethodNotAllowed('POST', detail='Use /researchers/onboard/ to register.')

    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = {
    'department': ['exact'],
    'role': ['exact'],       # 🚀 Yeni eklenen Role Tier filtresi
    'title': ['icontains'],
    'full_name': ['icontains']
    }
    search_fields = ['full_name', 'email', 'bio']

    def _trigger_ai_analysis(self, instance, old_bio, validated_data):
        from .analysis import enqueue
        if any(key in validated_data for key in ('bio', 'title', 'department')):
            if instance.bio and len(instance.bio.strip()) >= 10:
                enqueue(instance)
        elif 'skills' in validated_data:
            enqueue(instance, kind='embedding')

    def get_queryset(self):
        # 🛡️ DATA SEAL: 'prefetch_related' fills the gaps on the profile page.
        # 'select_related' fetches department data in a single JOIN.
        queryset = Researcher.objects.select_related('department').prefetch_related(
            'researcher_skills__skill'
        ).all()

        # 🛰️ Department filter
        dept = self.request.query_params.get('department')
        if dept:
            queryset = queryset.filter(department_id=dept)

        # 🔥 FLEXIBLE SKILL FILTER (C++ vs C++ Programming Solution)
        skills_raw = self.request.query_params.get('skills')
        if skills_raw:
            try:
                skill_ids = [int(s) for s in skills_raw.split(',')]
                # 1. Get the actual text equivalents (names) of the selected IDs
                selected_skill_names = Skill.objects.filter(skill_id__in=skill_ids).values_list('name', flat=True)

                # 2. Apply partial matching (icontains) for each name
                for name in selected_skill_names:
                    # 'researcher_skills' has been sealed (edited-image.png error fixed)
                    queryset = queryset.filter(researcher_skills__skill__name__icontains=name)
            except (ValueError, TypeError):
                pass

        # 🚀 Performance & Accuracy: distinct() prevents duplicate records.
        return queryset.order_by('-researcher_id').distinct()
    def get_serializer_class(self):
        # 🛰️ If listing (GET /researchers/), use the lightweight one
        if self.action == 'list':
            return ResearcherListSerializer
        return ResearcherSerializer


    @action(detail=False, methods=['get', 'patch'], url_path='me')
    @transaction.atomic
    def me(self, request):
        """
        🚀 PERFORMANCE SEAL:
        - GET: Lightweight data package and optimized DB query (Fast).
        - PATCH: Background AI analysis and updated profile (Safe).
        """
        try:
            # 1. DB Query Optimization: Fetch all relationships at once (N+1 Fix)
            queryset = Researcher.objects.select_related('department').prefetch_related(
                'researcher_skills__skill',
                'notifications'
            )
            researcher = queryset.get(user=request.user)

            # 🏁 PATCH CASE: Update data and trigger AI
            if request.method == 'PATCH':
                old_bio = researcher.bio
                serializer = ResearcherSerializer(researcher, data=request.data, partial=True, context={'request': request})
                serializer.is_valid(raise_exception=True)
                instance = serializer.save()

                self._trigger_ai_analysis(instance, old_bio, serializer.validated_data)

                instance.refresh_from_db()
                return Response(ResearcherSerializer(instance, context={'request': request}).data)

            # 🏁 GET CASE: Return only the lightweight package for dashboard speed
            # The 5s wait in edited-image.png drops to milliseconds here.
            return Response(ResearcherMeSerializer(researcher).data)

        except Researcher.DoesNotExist:
            return Response({"detail": "Profile not found."}, status=404)

    @transaction.atomic
    def perform_update(self, serializer):
        # Protective shield for standard ModelViewSet updates
        old_bio = self.get_object().bio
        instance = serializer.save()
        self._trigger_ai_analysis(instance, old_bio, serializer.validated_data)

    @action(detail=False, methods=['post'], url_path='onboard', permission_classes=[AllowAny])
    def onboard(self, request):
        serializer = ResearcherOnboardSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        try:
            # 🛰️ ATOMIC SEAL: If even one operation fails, all records are rolled back
            with transaction.atomic():
                # 1. Create Django User
                user = User.objects.create_user(
                    username=d['email'],
                    email=d['email'],
                    password=d['password']
                )

                # 2. Create the Researcher profile and seal it to the User
                res = Researcher.objects.create(
                    user=user,
                    full_name=d['full_name'],
                    email=d['email'],
                    department_id=d['department_id'],
                    bio=d.get('bio', ''),
                    role='student',
                    title=d.get('title', '')
                )

                if res.bio and len(res.bio.strip()) >= 10:
                    from .analysis import enqueue
                    enqueue(res)

                # 4. Optional project creation logic (Same as your existing code)
                if d.get('create_project'):
                    p = d['create_project']
                    proj = Project.objects.create(
                        title=p['title'],
                        summary=p.get('summary', ''),
                        pi=res,
                        department_id=d['department_id']
                    )
                    ProjectResearcher.objects.create(
                        project=proj,
                        researcher=res,
                        role="Principal Investigator",
                        joined_at=timezone.now()
                    )

                return Response({"id": res.researcher_id, "detail": "Autonomous registration successful."}, status=201)

        except Exception as e:
            # In case of error, behave as if 'user' was never written to the DB
            return Response({"detail": f"Registration Error: {str(e)}"}, status=500)

    # server/core/views.py

    @action(detail=True, methods=['POST'], url_path='send-request')
    @transaction.atomic
    def send_request(self, request, pk=None):
        """
        🛡️ TECHNICAL SEAL: Request engine with a 3-layer security barrier.
        🚀 UPDATE: Duplicate notification bug prevented, unique message sealed.
        """
        receiver = self.get_object()
        sender = Researcher.objects.get(user=request.user)
        serializer = SendCollaborationRequestSerializer(data=request.data)

        if serializer.is_valid():
            project_id = serializer.validated_data['project_id']
            message = serializer.validated_data.get('message', '')
            request_type = serializer.validated_data['request_type']

            from .models import Project, ProjectResearcher, CollaborationRequest, Notification
            from django.utils import timezone
            from datetime import timedelta

            project = get_object_or_404(Project.objects.select_for_update(), pk=project_id)
            if sender == receiver:
                raise ValidationError({"detail": "You cannot send a request to yourself."})
            if request_type == "join_request" and project.pi_id != receiver.pk:
                raise ValidationError({"detail": "Join requests must be addressed to the project lead."})
            member = receiver if request_type == "invite" else sender
            if project.pi_id == member.pk or ProjectResearcher.objects.filter(project=project, researcher=member).exists():
                raise ValidationError({"detail": "Researcher already belongs to this project."})

            # 🛡️ BARRIER 1 & 2: Authority and membership checks
            if request_type == 'invite' and project.pi != sender:
                return Response({"detail": "Only the project lead can send an invite."}, status=403)

            # 🛰️ STEP 2: Scan for existing requests and cooldown
            existing_req = CollaborationRequest.objects.filter(sender=sender, receiver=receiver, project=project).first()

            if existing_req:
                if existing_req.status == 'pending':
                    return Response({"detail": "You already have a pending request for this project."}, status=400)

                if existing_req.status == 'rejected':
                    cooldown_limit = existing_req.updated_at + timedelta(days=10)
                    if timezone.now() < cooldown_limit:
                        remaining_days = (cooldown_limit - timezone.now()).days
                        return Response({"detail": f"You cannot send another request before 10 days pass. (Remaining: {remaining_days + 1} days)"}, status=403)

                existing_req.status = 'pending'
                existing_req.message = message
                existing_req.save()
                req_obj = existing_req
            else:
                req_obj = CollaborationRequest.objects.create(
                    sender=sender, receiver=receiver, project=project,
                    request_type=request_type, message=message
                )

            # 🔔 UNIQUE NOTIFICATION SEAL FOR RECEIVER (Bilingual Style):
            # 🛡️ Using 'update_or_create' prevents duplicate notifications for the same request.
            Notification.objects.update_or_create(
                recipient=receiver,
                request_id=req_obj.request_id,
                event_kind='pending',
                defaults={
                    "title": " New Collaboration Request",
                    "message": f"{sender.full_name}, '{project.title}' sent a collaboration request.",
                    "is_read": False,
                    "created_at": timezone.now()
                }
            )

            return Response({"detail": "Collaboration request successfully launched."}, status=201)

        return Response(serializer.errors, status=400)

    @action(detail=False, methods=['post'], url_path='respond-request')
    def respond_request(self, request):
        """
        🏁 RESPONSE AND FEEDBACK SEAL:
        🚀 UPDATE: Instead of duplicate notifications, a single unified message is sealed.
        """
        serializer = RespondCollaborationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        from .models import CollaborationRequest, ProjectResearcher, Notification
        from django.db import transaction
        from django.utils import timezone

        try:
            with transaction.atomic():
                # 1. Update the request
                r = CollaborationRequest.objects.select_for_update().select_related('sender', 'receiver', 'project').get(request_id=d['request_id'])
                if r.receiver.user_id != request.user.pk:
                    return Response({'detail': 'Only the recipient can respond.'}, status=403)
                if r.request_type == 'join_request' and r.receiver_id != r.project.pi_id:
                    return Response({'detail': 'Only the project lead can approve a join request.'}, status=403)
                if r.status != 'pending':
                    if r.status == d['status']:
                        return Response({'status': r.status})
                    return Response({'detail': 'This request has already been resolved.'}, status=409)
                r.status = d['status']
                r.response_message = d.get('response_message', '')
                r.save()

                # 2. Membership operation
                if d['status'] == 'accepted':
                    role = "Collaborator" if r.request_type == 'invite' else "Researcher"
                    new_member = r.receiver if r.request_type == 'invite' else r.sender
                    ProjectResearcher.objects.get_or_create(
                        project=r.project, researcher=new_member,
                        defaults={'role': role, 'joined_at': timezone.now().date()}
                    )

                # 3. RESULT NOTIFICATION TO SENDER (Unified Bilingual Response):
                status_tr = "accepted" if d['status'] == 'accepted' else "rejected"
                status_en = "accepted" if d['status'] == 'accepted' else "rejected"

                # Update existing response or create a new one (Duplication prevention)
                Notification.objects.update_or_create(
                    recipient=r.sender,
                    request_id=r.request_id,
                    event_kind='response',
                    defaults={
                        "title": "Collaboration Request Responded / Request Answered",
                        "message": f"{r.receiver.full_name} has {status_tr} your request for '{r.project.title}' / {status_en} your request.",
                        "is_read": False,
                        "created_at": timezone.now()
                    }
                )

                # 4. Cleanup: Mark receiver's notification as "Read"
                Notification.objects.filter(recipient=request.user.researcher, request_id=r.request_id).update(is_read=True)
                from .realtime import after_commit
                after_commit([r.receiver_id], {'type': 'notifications.changed'})

            return Response({"status": d['status']})
        except CollaborationRequest.DoesNotExist:
            return Response({"detail": "Request not found."}, status=404)
        except Exception as e:
            return Response({"detail": str(e)}, status=500)
    # server/core/views.py -> projects action inside ResearcherViewSet

    @action(detail=True, methods=['get'])
    def projects(self, request, pk=None):
        """
        🛰️ DATA STATION: Seals projects managed by or participated in by the target researcher.
        The 500 error was prevented by using the model's 'phase' field instead of 'status'.
        """
        from django.db.models import Q

        # Find the target researcher (pk = ID in the URL)
        researcher = self.get_object()

        # Filtering: Projects where the researcher is PI OR projects where they're a member
        # We traverse via the 'memberships__researcher' relationship
        projs = Project.objects.filter(
            Q(pi=researcher) | Q(memberships__researcher=researcher)
        ).distinct().values(
            'project_id',
            'title',
            'pi_id',
            'phase',        # ✅ CORRECT: Using 'status' would raise FieldError (500)
            'start_date',
            'end_date'
        )

        return Response([{**row, 'pi': row['pi_id']} for row in projs])

    @action(detail=True, methods=['get'], url_path='collaboration-suggestions')
    def collaboration_suggestions(self, request, pk=None):
        researcher = self.get_object()
        if researcher.user_id != request.user.pk and not request.user.is_staff:
            raise PermissionDenied('Only your own recommendations are accessible.')
        return Response(get_collaboration_suggestions(researcher.pk))

    @action(detail=True, methods=['get'])
    def skills(self, request, pk=None):
        """
        Error-free ORM Query: We fetch directly from the model.
        """
        skills = ResearcherSkill.objects.filter(researcher_id=pk).values(
            'level', id_value=F('skill__skill_id'), name=F('skill__name')
        )
        return Response([{'id': row['id_value'], 'name': row['name'], 'level': row['level']} for row in skills])

# -------------------------
#  PROJECT AND PUBLICATION VIEWSETS
# -------------------------

# Seal ProjectViewSet in core/views.py like this:

import threading
from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend

from .models import Project, Researcher, ProjectResearcher, FundingAgencyGrant
from .serializers import ProjectSerializer, FundingAgencyGrantSerializer

class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated, IsProjectLeadOrReadOnly]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = {'department': ['exact'], 'phase': ['exact']}
    search_fields = ['title', 'summary', 'requirements']

    def get_queryset(self):
        """
        🛡️ SECURITY LOCK: Only projects the user is involved in or leads.
        """
        queryset = Project.objects.select_related('pi', 'department')
        if self.action in ('list', 'retrieve'):
            queryset = queryset.prefetch_related(
                'memberships__researcher', 'funding_grants__funding_agency',
                Prefetch('analysisjob_set', queryset=AnalysisJob.objects.order_by('-pk')[:1], to_attr='latest_analysis_jobs'),
            )
        if self.request.user.is_staff:
            return queryset.order_by('-created_at')
        try:
            # 1. Fetch the currently logged-in researcher
            researcher = Researcher.objects.get(user=self.request.user)
            # 🚀 CRITICAL FIX: There is no 'researcher_skills' field in the Project model.
            # Based on the clue in the logs, we filter through 'memberships'.
            return queryset.filter(
                Q(pi=researcher) | Q(memberships__researcher=researcher)
            ).distinct().order_by('-created_at')

        except Researcher.DoesNotExist:
            # If the profile can't be found, return an empty list to prevent a 500 error
            return Project.objects.none()

    @transaction.atomic
    def perform_create(self, serializer):
        from .analysis import enqueue
        researcher = get_object_or_404(Researcher, user=self.request.user)
        instance = serializer.save(pi=researcher)
        enqueue(instance)

    @transaction.atomic
    def perform_update(self, serializer):
        from .analysis import enqueue
        # A worker may have finished after the view loaded serializer.instance.
        # Reload under the same row lock the worker uses before saving any edit.
        previous = Project.objects.select_for_update().get(pk=serializer.instance.pk)
        serializer.instance = previous
        serializer.validate(serializer.validated_data)
        changed = any(key in serializer.validated_data and getattr(previous, key) != serializer.validated_data[key] for key in ('title', 'summary', 'requirements'))
        instance = serializer.save()
        if changed:
            enqueue(instance)

    @action(detail=True, methods=['get'])
    def suggestions(self, request, pk=None):
        """
        🧠 AI MATCHING ENGINE:
        Performs hybrid scoring while excluding the current user (the requester).
        🚀 SEAL: Full parameter alignment with services.py ensured.
        """
        from .services import get_project_specific_suggestions
        self.get_object()

        try:
            # 🛰️ 1. Identify the currently logged-in researcher
            current_res = Researcher.objects.get(user=request.user)

            # 🚀 2. Send both the project ID and the excluded user ID to the suggestion engine
            # With the 'exclude_id' parameter, we remove our own profile from the list.
            suggestions = get_project_specific_suggestions(
                project_id=pk,
                exclude_id=current_res.researcher_id,
                limit=5
            )

            return Response(suggestions)

        except Researcher.DoesNotExist:
            return Response({"detail": "Researcher profile not found."}, status=404)
        except Exception as e:
            # 🛡️ FIX: Return a detailed message in case of a 500 error to help debugging
            return Response({"detail": f"Suggestion engine error: {str(e)}"}, status=500)

    @action(detail=True, methods=['get'])
    def researchers(self, request, pk=None):
        """Lists the project crew."""
        self.get_object()
        ms = ProjectResearcher.objects.filter(project_id=pk).select_related('researcher')
        return Response([
            {
                "researcher_id": m.researcher.researcher_id,
                "full_name": m.researcher.full_name,
                "role": m.role
            } for m in ms
        ])

    # server/core/views.py -> inside ProjectViewSet

    @researchers.mapping.post
    @transaction.atomic
    def add_researcher(self, request, pk=None):
        """The object permission allows only the project lead or staff to edit crew."""
        project = self.get_object()
        project = Project.objects.select_for_update().get(pk=project.pk)
        serializer = ProjectParticipantSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        person = serializer.validated_data['researcher']
        if person.pk == project.pi_id:
            raise ValidationError({'researcher_id': 'The project lead is already assigned as PI.'})
        _, created = ProjectResearcher.objects.get_or_create(
            project=project, researcher=person,
            defaults={'role': serializer.validated_data['role'], 'joined_at': timezone.now().date()}
        )
        return Response({"detail": "Crew member added"}, status=201 if created else 200)

    @researchers.mapping.delete
    @transaction.atomic
    def remove_researcher(self, request, pk=None):
        project = self.get_object()
        project = Project.objects.select_for_update().get(pk=project.pk)
        serializer = ProjectParticipantSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        person = serializer.validated_data['researcher']
        if person.pk == project.pi_id:
            raise ValidationError({'researcher_id': 'The project lead cannot be removed.'})
        ProjectResearcher.objects.filter(project=project, researcher=person).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['get'])
    def funding(self, request, pk=None):
        """Returns funding support information."""
        self.get_object()
        grants = FundingAgencyGrant.objects.filter(project_id=pk).select_related('funding_agency')
        return Response(FundingAgencyGrantSerializer(grants, many=True).data)



class PublicationViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsAdminOrReadOnly]
    queryset = Publication.objects.all().order_by('publication_id')
    serializer_class = PublicationSerializer

    @action(detail=True, methods=['get'])
    def authors(self, request, pk=None):
        # ORM CONVERSION
        auths = AuthorPublication.objects.filter(publication_id=pk).select_related('researcher').order_by('author_order')
        return Response([{"researcher_id": a.researcher.researcher_id, "full_name": a.researcher.full_name, "order": a.author_order} for a in auths])

# -------------------------
#  NETWORK AND DASHBOARD
# -------------------------

class NetworkViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]
    @extend_schema(responses={200: NetworkGraphSerializer})
    def list(self, request):
        nodes = [{"id": r.researcher_id, "label": r.full_name, "group": r.department.name if r.department else "N/A"} for r in Researcher.objects.select_related('department').all()]
        edges = []
        projects = Project.objects.all() if request.user.is_staff else Project.objects.filter(Q(pi__user=request.user) | Q(memberships__researcher__user=request.user)).distinct()
        for project in projects.prefetch_related('memberships'):
            ids = sorted(set([project.pi_id] + list(project.memberships.values_list('researcher_id', flat=True))))
            edges.extend({'from': a, 'to': b, 'type': 'project', 'value': 1} for a, b in itertools.combinations(ids, 2))
        return Response({"nodes": nodes, "edges": edges})

class DashboardViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=["get"], url_path="top-skills")
    def top_skills(self, request):
        rows = Skill.objects.annotate(researcher_count=Count("researcherskill")).values("name", "researcher_count").order_by("-researcher_count")[:10]
        return Response(list(rows))

    @extend_schema(responses={200: DashboardStatsSerializer})
    @action(detail=False, methods=["get"], url_path="general-stats")
    def general_stats(self, request):
        return Response({"total_researchers": Researcher.objects.count(), "total_projects": Project.objects.count(), "total_publications": Publication.objects.count()})

    @action(detail=False, methods=["get"], url_path="department-distribution")
    def department_distribution(self, request):
        qs = Department.objects.annotate(researcher_count=Count("researchers")).values("name", "researcher_count").order_by("-researcher_count")
        return Response([{"department": r["name"], "researcher_count": r["researcher_count"]} for r in qs])

class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


# core/views.py (Add at the bottom)

class NotificationViewSet(viewsets.ModelViewSet):

    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']

    @action(detail=False, methods=['get'])
    def feed(self, request):
        researcher = get_object_or_404(Researcher, user=request.user)
        serializer = ResearcherMeSerializer()
        return Response({
            'researcher_id': researcher.pk,
            'notifications': serializer.get_notifications(researcher),
            'unread_count': researcher.notifications.filter(is_read=False).count(),
            'message_unread_count': DirectMessage.objects.filter(recipient=researcher, read_at__isnull=True).count(),
        })

    def get_queryset(self):
        # 🛡️ SECURITY SEAL: Show/delete only notifications of the logged-in researcher
        try:
            res = Researcher.objects.get(user=self.request.user)
            return Notification.objects.filter(recipient=res)
        except Researcher.DoesNotExist:
            return Notification.objects.none()
