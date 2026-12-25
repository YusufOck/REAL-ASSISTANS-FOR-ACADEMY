from django.contrib.auth.models import User
from unittest.mock import patch
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from core.models import AnalysisJob, CollaborationRequest, Notification, Project, ProjectResearcher, Researcher
from core.serializers import ResearcherMeSerializer


class ReleaseHealthTests(TestCase):
    def test_health_reports_the_deployed_public_commit(self):
        with patch.dict('os.environ', {'RENDER_GIT_COMMIT': 'a' * 40}):
            response = self.client.get('/health/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})
        self.assertEqual(response['X-ResearchOS-Revision'], 'a' * 40)

    def test_health_omits_non_commit_configuration_values(self):
        with patch.dict('os.environ', {'RENDER_GIT_COMMIT': 'invalid revision'}):
            response = self.client.get('/health/')
        self.assertNotIn('X-ResearchOS-Revision', response)


class DashboardReadBudgetTests(TestCase):
    def test_dashboard_read_has_a_bounded_query_budget_and_preserves_private_data(self):
        me = Researcher.objects.create(user=User.objects.create_user(username='read-budget'), full_name='Demo Lead', email='lead-budget@example.invalid', skills={'Python': 70})
        other = Researcher.objects.create(user=User.objects.create_user(username='other-budget'), full_name='Other Researcher', email='other-budget@example.invalid', skills={'Python': 90})
        Notification.objects.create(recipient=me, title='My notification', message='For me')
        Notification.objects.create(recipient=other, title='Private foreign notification', message='For someone else')
        AnalysisJob.objects.create(researcher=me, fingerprint='budget-test', status='completed')
        client = APIClient()
        client.force_authenticate(me.user)
        with CaptureQueriesContext(connection) as queries:
            response = client.get('/api/researchers/me/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['skills'], {'Python': 70})
        self.assertEqual(response.data['analysis_status'], 'completed')
        self.assertEqual(response.data['notif_count'], 1)
        self.assertEqual([n['title'] for n in response.data['notifications']], ['My notification'])
        # A remote database pays a network round trip per query, even for seven profiles.
        self.assertLessEqual(len(queries), 7)


class ParticipantWorkflowTests(TestCase):
    def setUp(self):
        self.people = [Researcher.objects.create(user=User.objects.create_user(username=f'flow{i}'), full_name=f'Flow {i}', email=f'flow{i}@example.invalid') for i in range(3)]
        self.lead, self.member, self.other = self.people
        self.project = Project.objects.create(title='Workflow test', pi=self.lead)
        self.path = f'/api/projects/{self.project.pk}/researchers/'
        self.client = APIClient()
        self.client.force_authenticate(self.lead.user)

    def test_bad_member_ids_are_validation_errors_not_server_errors(self):
        for data in ({}, {'researcher_id': 'invalid'}, {'researcher_id': -1}, {'researcher_id': 2147483647}):
            with self.subTest(data=data):
                self.assertEqual(self.client.post(self.path, data, format='json').status_code, 400)
        self.assertFalse(ProjectResearcher.objects.exists())

    def test_add_and_remove_are_idempotent_and_do_not_delete_the_account(self):
        for _ in range(2):
            self.assertIn(self.client.post(self.path, {'researcher_id': self.member.pk}, format='json').status_code, (200, 201))
        self.assertEqual(ProjectResearcher.objects.count(), 1)
        for _ in range(2):
            self.assertEqual(self.client.delete(self.path, {'researcher_id': self.member.pk}, format='json').status_code, 204)
        self.assertTrue(User.objects.filter(pk=self.member.user_id).exists())
        self.assertTrue(Researcher.objects.filter(pk=self.member.pk).exists())
        self.assertFalse(ProjectResearcher.objects.exists())

    def test_members_cannot_remove_other_members_or_the_lead(self):
        ProjectResearcher.objects.create(project=self.project, researcher=self.member)
        self.client.force_authenticate(self.member.user)
        response = self.client.delete(self.path, {'researcher_id': self.lead.pk}, format='json')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(ProjectResearcher.objects.count(), 1)

    def test_project_lead_cannot_be_removed_or_added_as_duplicate_member(self):
        self.assertEqual(self.client.delete(self.path, {'researcher_id': self.lead.pk}, format='json').status_code, 400)
        self.assertEqual(self.client.post(self.path, {'researcher_id': self.lead.pk}, format='json').status_code, 400)

    def test_removed_user_loses_private_project_access(self):
        ProjectResearcher.objects.create(project=self.project, researcher=self.member)
        self.assertEqual(self.client.delete(self.path, {'researcher_id': self.member.pk}, format='json').status_code, 204)
        self.client.force_authenticate(self.member.user)
        for suffix in ('', 'researchers/', 'suggestions/', 'funding/'):
            self.assertEqual(self.client.get(f'/api/projects/{self.project.pk}/' + suffix).status_code, 404)

    def test_project_list_query_count_does_not_grow_per_project(self):
        with CaptureQueriesContext(connection) as first:
            self.assertEqual(self.client.get('/api/projects/').status_code, 200)
        for index in range(8):
            project = Project.objects.create(pi=self.lead, title=f'Batch project {index}')
            ProjectResearcher.objects.create(project=project, researcher=self.member)
        with CaptureQueriesContext(connection) as multiple:
            response = self.client.get('/api/projects/')
            self.assertEqual(len(response.data['results']), 9)
        self.assertLessEqual(len(multiple), len(first) + 3)

    def test_researcher_pages_cover_every_record_once(self):
        Researcher.objects.bulk_create([Researcher(full_name=f'Page {i}', email=f'page{i}@example.invalid') for i in range(9)])
        first = self.client.get('/api/researchers/').data
        second = self.client.get('/api/researchers/?page=2').data
        self.assertEqual(first['count'], 12)
        self.assertTrue(first['next'])
        ids = [row['researcher_id'] for row in first['results'] + second['results']]
        self.assertEqual(len(ids), 12)
        self.assertEqual(len(set(ids)), 12)

    def test_phase_update_preserves_analysis_finished_after_the_project_was_loaded(self):
        from core.analysis import enqueue, process_one
        from core.views import ProjectViewSet
        vector = [0.2] * 768
        job = enqueue(self.project)

        def loaded_before_worker_finished(*args, **kwargs):
            instance = Project.objects.get(pk=self.project.pk)
            with patch('core.services.generate_embedding', return_value=vector):
                process_one()
            return instance

        with patch.object(ProjectViewSet, 'get_object', side_effect=loaded_before_worker_finished):
            response = self.client.patch(f'/api/projects/{self.project.pk}/', {'phase': 'ACTIVE'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.project.refresh_from_db(); job.refresh_from_db()
        self.assertEqual(job.status, 'completed')
        self.assertEqual(self.project.embedding, vector)
        self.assertEqual(self.project.embedding_model, 'gemini-embedding-001')


class NotificationWorkflowTests(TestCase):
    def setUp(self):
        self.sender = Researcher.objects.create(full_name='Sender', email='sender@example.invalid', bio='Sender biography')
        self.receiver = Researcher.objects.create(full_name='Responding researcher', email='receiver@example.invalid', bio='Responder biography')

    def test_response_notification_displays_the_responder_and_preserves_both_messages(self):
        project = Project.objects.create(pi=self.sender, title='Messages')
        request = CollaborationRequest.objects.create(sender=self.sender, receiver=self.receiver, project=project, request_type='invite', status='accepted', message='Original cover note', response_message='Acceptance note')
        Notification.objects.create(recipient=self.sender, request_id=request.pk, event_kind='response', title='Answered', message='Accepted')
        note = ResearcherMeSerializer().get_notifications(self.sender)[0]
        self.assertEqual(note['sender_name'], self.receiver.full_name)
        self.assertEqual(note['sender_bio'], self.receiver.bio)
        self.assertEqual(note['request_message'], 'Original cover note')
        self.assertEqual(note['response_message'], 'Acceptance note')
        self.assertFalse(note['can_respond'])

    def test_notification_queries_stay_constant_as_the_inbox_grows(self):
        for index in range(12):
            project = Project.objects.create(pi=self.sender, title=f'Inbox {index}')
            request = CollaborationRequest.objects.create(sender=self.sender, receiver=self.receiver, project=project, request_type='invite')
            Notification.objects.create(recipient=self.receiver, request_id=request.pk, event_kind='pending', title='Review', message='Invitation')
        with CaptureQueriesContext(connection) as queries:
            notes = ResearcherMeSerializer().get_notifications(self.receiver)
        self.assertEqual(len(notes), 12)
        self.assertTrue(all(n['can_respond'] for n in notes))
        self.assertLessEqual(len(queries), 2)
