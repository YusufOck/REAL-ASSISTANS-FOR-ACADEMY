from unittest.mock import patch
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient
from core.models import AnalysisJob, CollaborationRequest, Department, Notification, Project, ProjectResearcher, Researcher, ResearcherSkill, Skill
from core.analysis import enqueue, process_one, sync_skills
from core.services import AIServiceError, generate_embedding


class RecoveryTests(TestCase):
    def setUp(self):
        self.dep = Department.objects.create(name='Recovery')
        self.people = [Researcher.objects.create(user=User.objects.create_user(username=f'user{i}', password='Recovery-test-89!'), full_name=f'User {i}', email=f'user{i}@example.invalid', department=self.dep) for i in range(3)]
        self.a, self.b, self.c = self.people
        self.client = APIClient()
        self.client.force_authenticate(self.a.user)
        self.project = Project.objects.create(pi=self.b, title='Protected project')

    def test_foreign_profile_is_not_writable(self):
        self.assertEqual(self.client.patch(f'/api/researchers/{self.b.pk}/', {'full_name': 'Intruder'}).status_code, 403)
        self.assertEqual(self.client.delete(f'/api/researchers/{self.b.pk}/').status_code, 403)
        self.b.refresh_from_db()
        self.assertEqual(self.b.full_name, 'User 1')

    def test_private_profile_fields_are_hidden(self):
        Notification.objects.create(recipient=self.b, title='Private', message='Secret')
        data = self.client.get(f'/api/researchers/{self.b.pk}/').data
        for key in ('notifications', 'received_requests', 'user', 'embedding', 'suggestions_json'):
            self.assertNotIn(key, data)

    def test_cannot_promote_own_role_or_assign_account(self):
        self.assertEqual(self.client.patch(f'/api/researchers/{self.a.pk}/', {'role': 'academician'}).status_code, 400)
        self.client.patch(f'/api/researchers/{self.a.pk}/', {'user': self.b.user_id})
        self.a.refresh_from_db()
        self.assertNotEqual(self.a.user_id, self.b.user_id)

    def test_member_cannot_mutate_project(self):
        ProjectResearcher.objects.create(project=self.project, researcher=self.a)
        self.assertEqual(self.client.patch(f'/api/projects/{self.project.pk}/', {'phase': 'COMPLETED'}).status_code, 403)
        self.assertEqual(self.client.delete(f'/api/projects/{self.project.pk}/').status_code, 403)

    def test_lead_can_update_phase(self):
        self.client.force_authenticate(self.b.user)
        self.assertEqual(self.client.patch(f'/api/projects/{self.project.pk}/', {'phase': 'ACTIVE'}).status_code, 200)
        self.project.refresh_from_db()
        self.assertEqual(self.project.phase, 'ACTIVE')

    def test_project_dates_validate_against_the_existing_partial_update(self):
        from datetime import date
        self.client.force_authenticate(self.b.user)
        self.project.start_date=date(2026,1,1);self.project.end_date=date(2026,6,1);self.project.save()
        for values in ({'end_date':'2025-12-31'}, {'start_date':'2026-07-01'}):
            response=self.client.patch(f'/api/projects/{self.project.pk}/',values,format='json')
            self.assertEqual(response.status_code,400)
            self.assertIn('end_date',response.data)
        self.project.refresh_from_db()
        self.assertEqual(self.project.start_date,date(2026,1,1))
        self.assertEqual(self.project.end_date,date(2026,6,1))
        self.assertEqual(self.client.patch(f'/api/projects/{self.project.pk}/',{'end_date':None},format='json').status_code,200)

    def test_negative_budget_and_reversed_dates_cannot_be_created(self):
        self.client.force_authenticate(self.b.user)
        for values in ({'estimated_budget':'-1.00'}, {'start_date':'2026-06-01','end_date':'2026-01-01'}):
            response=self.client.post('/api/projects/',{'title':'Invalid project',**values},format='json')
            self.assertEqual(response.status_code,400)
        self.assertFalse(Project.objects.filter(title='Invalid project').exists())
        self.assertFalse(AnalysisJob.objects.exists())

    def test_private_project_actions_require_visibility(self):
        for path in ('', 'suggestions/', 'researchers/', 'funding/'):
            self.assertEqual(self.client.get(f'/api/projects/{self.project.pk}/'+path).status_code, 404)

    def test_only_invite_recipient_can_respond(self):
        req = CollaborationRequest.objects.create(sender=self.b, receiver=self.c, project=self.project, request_type='invite')
        self.assertEqual(self.client.post('/api/researchers/respond-request/', {'request_id': req.pk, 'status': 'accepted'}).status_code, 403)
        self.assertFalse(ProjectResearcher.objects.filter(project=self.project, researcher=self.c).exists())

    def test_join_must_be_sent_to_lead(self):
        response = self.client.post(f'/api/researchers/{self.c.pk}/send-request/', {'receiver_id': self.c.pk, 'project_id': self.project.pk, 'request_type': 'join_request'})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(CollaborationRequest.objects.exists())

    def test_join_acceptance_is_idempotent(self):
        response = self.client.post(f'/api/researchers/{self.b.pk}/send-request/', {'receiver_id': self.b.pk, 'project_id': self.project.pk, 'request_type': 'join_request'})
        self.assertEqual(response.status_code, 201)
        req = CollaborationRequest.objects.get()
        self.client.force_authenticate(self.b.user)
        for _ in range(2):
            self.assertEqual(self.client.post('/api/researchers/respond-request/', {'request_id': req.pk, 'status': 'accepted'}).status_code, 200)
        self.assertEqual(ProjectResearcher.objects.filter(project=self.project, researcher=self.a).count(), 1)
        self.assertEqual(Notification.objects.filter(recipient=self.a, request_id=req.pk).count(), 1)
        self.assertEqual(self.client.post('/api/researchers/respond-request/', {'request_id': req.pk, 'status': 'rejected'}).status_code, 409)

    def test_skill_save_updates_both_stores(self):
        response = self.client.patch('/api/researchers/me/', {'skills': {'Python': 90}}, format='json')
        self.assertEqual(response.status_code, 200)
        self.a.refresh_from_db()
        self.assertEqual(self.a.skills, {'Python': 90})
        self.assertEqual(ResearcherSkill.objects.get(researcher=self.a).level, 90)
        self.assertEqual(self.client.get(f'/api/researchers/{self.a.pk}/skills/').data[0]['level'], 90)
        self.assertEqual(AnalysisJob.objects.get().kind, 'embedding')

    def test_invalid_skills_do_not_overwrite_data(self):
        self.a.skills = {'Python': 80}; self.a.save()
        response = self.client.patch('/api/researchers/me/', {'skills': {'DEBUG_RAW': 'timeout'}}, format='json')
        self.assertEqual(response.status_code, 400)
        self.a.refresh_from_db(); self.assertEqual(self.a.skills, {'Python': 80})

    def test_failed_analysis_preserves_previous_data(self):
        self.a.bio = 'Research in autonomous systems'; self.a.skills = {'Python': 80}; self.a.embedding = [1.] * 768; self.a.save()
        sync_skills(self.a, self.a.skills)
        job = enqueue(self.a)
        with patch('core.services.analyze_skills_with_gemini', side_effect=AIServiceError('Gemini timed out.')):
            self.assertTrue(process_one())
        self.a.refresh_from_db(); job.refresh_from_db()
        self.assertEqual(job.status, 'failed')
        self.assertEqual(self.a.skills, {'Python': 80})
        self.assertEqual(self.a.embedding, [1.] * 768)
        self.assertEqual(ResearcherSkill.objects.get(researcher=self.a).level, 80)
        self.assertFalse(self.a.is_analyzing)

    def test_successful_analysis_updates_all_skills_atomically(self):
        self.a.bio = 'Research in autonomous systems'; self.a.save(); job = enqueue(self.a)
        with patch('core.services.analyze_skills_with_gemini', return_value=({'Rust': 85}, '')), patch('core.services.generate_embedding', return_value=[1.] * 768):
            self.assertTrue(process_one())
        self.a.refresh_from_db(); job.refresh_from_db()
        self.assertEqual(job.status, 'completed')
        self.assertEqual(self.a.skills, {'Rust': 85})
        self.assertEqual(ResearcherSkill.objects.get(researcher=self.a).skill.name, 'Rust')

    def test_stale_analysis_cannot_overwrite_new_bio(self):
        self.a.bio = 'Original biography'; self.a.save(); job = enqueue(self.a)
        Researcher.objects.filter(pk=self.a.pk).update(bio='New biography')
        with patch('core.services.generate_embedding') as api:
            process_one(); api.assert_not_called()
        job.refresh_from_db(); self.assertEqual(job.status, 'superseded')

    def test_api_save_queues_without_network_call(self):
        with patch('core.services.generate_embedding') as embedding, patch('core.services.analyze_skills_with_gemini') as skills:
            response = self.client.patch(f'/api/researchers/{self.a.pk}/', {'bio': 'A new research biography'})
            self.assertEqual(response.status_code, 200)
            embedding.assert_not_called(); skills.assert_not_called()
        self.assertEqual(AnalysisJob.objects.get().status, 'pending')

    def test_project_requirements_queue_reanalysis(self):
        self.client.force_authenticate(self.b.user)
        self.assertEqual(self.client.patch(f'/api/projects/{self.project.pk}/', {'requirements': 'Python robotics'}).status_code, 200)
        self.assertEqual(AnalysisJob.objects.get().project_id, self.project.pk)

    def test_notification_cannot_be_forged(self):
        n = Notification.objects.create(recipient=self.a, title='Trusted', message='Original')
        self.client.patch(f'/api/notifications/{n.pk}/', {'title': 'Forged', 'recipient': self.b.pk, 'is_read': True})
        n.refresh_from_db(); self.assertEqual(n.title, 'Trusted'); self.assertEqual(n.recipient_id, self.a.pk); self.assertTrue(n.is_read)

    def test_zero_embedding_is_rejected(self):
        with patch('core.services._gemini_request', return_value={'embedding': {'values': [0.] * 768}}):
            with self.assertRaises(AIServiceError): generate_embedding('Robotics')

    def test_weak_registration_password_is_rejected(self):
        self.client.force_authenticate(user=None)
        response = self.client.post('/api/researchers/onboard/', {'full_name': 'Test', 'email': 'new@example.invalid', 'password': '123', 'department_id': self.dep.pk})
        self.assertEqual(response.status_code, 400)

    def test_reference_data_not_writable_by_normal_user(self):
        self.assertEqual(self.client.post('/api/departments/', {'name': 'Forged'}).status_code, 403)

    def test_legacy_debug_skill_data_does_not_break_other_recommendations(self):
        from core.services import get_collaboration_suggestions
        self.a.skills = {'Python': 20}; self.a.save()
        self.b.skills = [{'Python': 95}]; self.b.save()
        self.c.skills = {'DEBUG_RAW': 'timeout'}; self.c.save()
        result = get_collaboration_suggestions(self.a.pk)
        self.assertEqual([row['researcher_id'] for row in result], [self.b.pk])

    def test_me_route_cannot_change_role(self):
        self.assertEqual(self.client.patch('/api/researchers/me/', {'role': 'academician'}).status_code, 400)
        self.a.refresh_from_db(); self.assertEqual(self.a.role, 'student')

    def test_network_hides_team_edges_of_inaccessible_projects(self):
        ProjectResearcher.objects.create(project=self.project, researcher=self.c)
        response = self.client.get('/api/network/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['edges'], [])

    def test_project_funding_is_included_for_authorized_members(self):
        from core.models import FundingAgency, FundingAgencyGrant
        agency = FundingAgency.objects.create(name='Fixture agency')
        FundingAgencyGrant.objects.create(project=self.project, funding_agency=agency, amount=500)
        self.client.force_authenticate(self.b.user)
        response = self.client.get(f'/api/projects/{self.project.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['funding'][0]['agency_name'], 'Fixture agency')

    def test_staff_without_researcher_profile_can_review_projects(self):
        staff = User.objects.create_user(username='staff', is_staff=True)
        self.client.force_authenticate(staff)
        self.assertEqual(self.client.get(f'/api/projects/{self.project.pk}/').status_code, 200)

    def test_complementary_researcher_is_actually_recommended(self):
        from core.services import get_collaboration_suggestions
        self.a.embedding_model = 'test-model'; self.b.embedding_model = 'test-model'
        self.a.skills = {'Python': 20}; self.a.embedding = [1., 0.]; self.a.save()
        self.b.skills = {'Python': 95}; self.b.embedding = [1., 0.]; self.b.save()
        result = get_collaboration_suggestions(self.a.pk)
        self.assertEqual(result[0]['researcher_id'], self.b.pk)
        self.assertGreater(result[0]['score'], 0.7)
        response = self.client.get('/api/researchers/me/')
        self.assertEqual(response.data['suggestions'][0]['researcher_id'], self.b.pk)


class DemoSafetyTests(TestCase):
    def test_seed_dry_run_does_not_write(self):
        from django.core.management import call_command
        from io import StringIO
        call_command('demo_data', stdout=StringIO())
        self.assertEqual(User.objects.count(), 0)

    def test_seed_reset_backup_and_outside_reference_guard(self):
        import tempfile
        from pathlib import Path
        from io import StringIO
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from core.models import DemoDataset
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            call_command('demo_data', apply=True, credentials_file=str(path/'accounts1.json'), stdout=StringIO())
            self.assertEqual(User.objects.count(), 3)
            creds = __import__('json').loads((path/'accounts1.json').read_text())
            self.assertTrue(User.objects.get(username=creds['accounts'][0]['email']).check_password(creds['accounts'][0]['password']))
            demo_profile = Researcher.objects.first()
            sync_skills(demo_profile, {'New demo skill': 75})
            enqueue(demo_profile, kind='embedding')
            original = DemoDataset.objects.get().records
            call_command('demo_data', apply=True, reset=True, credentials_file=str(path/'accounts2.json'), backup_dir=str(path/'backups'), stdout=StringIO())
            self.assertEqual(User.objects.count(), 3)
            self.assertEqual(len(list((path/'backups').glob('*.json'))), 1)
            self.assertNotEqual(DemoDataset.objects.get().records, original)
            outsider = Researcher.objects.create(full_name='Real person', email='real@example.invalid', department=Department.objects.first())
            before = list(User.objects.values_list('pk',flat=True))
            with self.assertRaises(CommandError):
                call_command('demo_data', apply=True, reset=True, credentials_file=str(path/'accounts3.json'), backup_dir=str(path/'backups'), stdout=StringIO())
            self.assertEqual(list(User.objects.values_list('pk',flat=True)), before)
            self.assertTrue(Researcher.objects.filter(pk=outsider.pk).exists())
            self.assertFalse((path/'accounts3.json').exists())


from django.test import TransactionTestCase
from django.db import connection
from django.db.migrations.executor import MigrationExecutor


class MigrationRecoveryTests(TransactionTestCase):
    def test_existing_messages_survive_upgrade_and_phases_normalize(self):
        previous = [('core', '0021_researcher_is_analyzing')]
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes('core')
        executor.migrate(previous)
        try:
            old = executor.loader.project_state(previous).apps
            researcher = old.get_model('core', 'Researcher').objects.create(full_name='Migration fixture', email='migration@example.invalid')
            old.get_model('core', 'Project').objects.create(title='Migration fixture', pi_id=researcher.pk, phase='active')
            for message in ('First historical message', 'Second historical message'):
                old.get_model('core', 'Notification').objects.create(recipient_id=researcher.pk, request_id=42, title='History', message=message)
            executor = MigrationExecutor(connection)
            executor.migrate(latest)
            self.assertEqual(Notification.objects.count(), 2)
            self.assertEqual(set(Notification.objects.values_list('message', flat=True)), {'First historical message','Second historical message'})
            self.assertEqual(len(set(Notification.objects.values_list('event_kind',flat=True))), 2)
            self.assertEqual(Project.objects.get().phase, 'ACTIVE')
        finally:
            MigrationExecutor(connection).migrate(latest)


class LegacyDemoSafetyTests(TestCase):
    def test_only_explicit_reviewed_ids_are_registered_without_deleting(self):
        from django.core.management import call_command
        from io import StringIO
        from core.models import DemoDataset
        reviewed = Researcher.objects.create(full_name='Explicit fixture',email='fixture@example.invalid')
        real = Researcher.objects.create(full_name='Real fixture',email='real@example.invalid')
        call_command('register_legacy_demo',researcher_ids=str(reviewed.pk),stdout=StringIO())
        self.assertFalse(DemoDataset.objects.exists())
        call_command('register_legacy_demo',researcher_ids=str(reviewed.pk),apply=True,stdout=StringIO())
        self.assertEqual(DemoDataset.objects.get().records['core.Researcher'],[reviewed.pk])
        self.assertEqual(Researcher.objects.count(),2)
        self.assertTrue(Researcher.objects.filter(pk=real.pk).exists())

    def test_external_project_member_blocks_legacy_registration(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from io import StringIO
        from core.models import DemoDataset
        reviewed = Researcher.objects.create(full_name='Explicit fixture',email='fixture@example.invalid')
        real = Researcher.objects.create(full_name='Real fixture',email='real@example.invalid')
        project = Project.objects.create(pi=reviewed,title='Shared project')
        ProjectResearcher.objects.create(project=project,researcher=real)
        with self.assertRaises(CommandError):
            call_command('register_legacy_demo',researcher_ids=str(reviewed.pk),apply=True,stdout=StringIO())
        self.assertFalse(DemoDataset.objects.exists())
        self.assertEqual(Researcher.objects.count(),2)


class AllAccountRecoveryTests(TestCase):
    def setUp(self):
        from django.contrib.admin.models import LogEntry, ADDITION
        from django.contrib.contenttypes.models import ContentType
        from django.contrib.auth.models import Group
        from core.models import FundingAgency, FundingAgencyGrant
        self.owner = User.objects.create_superuser(username='old-owner', email='old-owner@example.invalid', password='Old-fixture-owner-89!')
        self.orphan = User.objects.create_user(username='old-unlinked', password='Old-unlinked-89!')
        self.profile = Researcher.objects.create(user=self.owner, full_name='Old fixture', email='old-owner@example.invalid')
        self.project = Project.objects.create(pi=self.profile, title='Old fixture project')
        self.agency = FundingAgency.objects.create(name='Preserved reference agency')
        FundingAgencyGrant.objects.create(project=self.project, funding_agency=self.agency, amount=500)
        self.group = Group.objects.create(name='Preserved reference group')
        self.owner.groups.add(self.group)
        LogEntry.objects.log_action(user_id=self.owner.pk, content_type_id=ContentType.objects.get_for_model(Project).pk, object_id=str(self.project.pk), object_repr='Old fixture project', action_flag=ADDITION)

    def test_all_account_dry_run_does_not_change_or_register_anything(self):
        from django.core.management import call_command
        from io import StringIO
        from core.models import DemoDataset
        call_command('register_legacy_demo', all_accounts_confirmed=True, stdout=StringIO())
        self.assertEqual(User.objects.count(),2)
        self.assertFalse(DemoDataset.objects.exists())

    def test_scoped_ids_still_refuse_staff(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from io import StringIO
        with self.assertRaises(CommandError):
            call_command('register_legacy_demo', researcher_ids=str(self.profile.pk), apply=True, stdout=StringIO())

    def test_all_account_reset_preserves_admin_access_and_backup_restores_originals(self):
        import json, tempfile
        from pathlib import Path
        from io import StringIO
        from django.core.management import call_command
        from django.contrib.admin.models import LogEntry
        from django.contrib.auth.models import Group
        from core.models import DemoDataset, FundingAgency, FundingAgencyGrant
        from core.management.commands.demo_data import DELETE_ORDER
        old_user_ids = set(User.objects.values_list('pk',flat=True))
        call_command('register_legacy_demo', all_accounts_confirmed=True, apply=True, stdout=StringIO())
        self.assertEqual(set(DemoDataset.objects.get().records['auth.User']),old_user_ids)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            call_command('demo_data', apply=True, reset=True, backup_dir=str(path/'backup'), credentials_file=str(path/'credentials.json'), stdout=StringIO())
            self.assertFalse(User.objects.filter(pk__in=old_user_ids).exists())
            self.assertEqual(User.objects.count(),4)
            credentials=json.loads((path/'credentials.json').read_text())['accounts']
            admin=next(account for account in credentials if account['is_staff'])
            replacement=User.objects.get(username=admin['email'])
            self.assertTrue(replacement.is_superuser)
            self.assertTrue(replacement.check_password(admin['password']))
            self.assertTrue(Group.objects.filter(pk=self.group.pk).exists())
            self.assertTrue(FundingAgency.objects.filter(pk=self.agency.pk).exists())
            backups=list((path/'backup').glob('*.json'))
            self.assertEqual(len(backups),1)
            self.assertEqual(backups[0].stat().st_mode & 0o777, 0o600)
            # Rehearse rollback only inside the isolated test DB: remove the new
            # registered dataset, restore its predecessor, then verify real links.
            from django.apps import apps
            current=DemoDataset.objects.get()
            for label in DELETE_ORDER:
                apps.get_model(label).objects.filter(pk__in=current.records.get(label,[])).delete()
            current.delete()
            call_command('loaddata',str(backups[0]),stdout=StringIO())
            self.assertEqual(set(User.objects.values_list('pk',flat=True)),old_user_ids)
            restored=User.objects.get(pk=self.owner.pk)
            self.assertTrue(restored.check_password('Old-fixture-owner-89!'))
            self.assertTrue(restored.groups.filter(pk=self.group.pk).exists())
            self.assertEqual(Project.objects.get().pi_id,self.profile.pk)
            self.assertEqual(FundingAgencyGrant.objects.get().project_id,self.project.pk)
            self.assertEqual(LogEntry.objects.get().user_id,self.owner.pk)

    def test_inventory_contains_unlinked_accounts_but_never_passwords(self):
        import json,tempfile
        from pathlib import Path
        from io import StringIO
        from django.core.management import call_command
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'inventory.json'
            call_command('database_inventory',output=str(path),stdout=StringIO())
            payload=path.read_text();data=json.loads(payload)
            self.assertEqual(len(data['auth_accounts']),2)
            self.assertNotIn(self.owner.password,payload)
            self.assertNotIn('password',data['auth_accounts'][0])


class HealthCheckTests(TestCase):
    def test_health_checks_database_without_authentication(self):
        response=self.client.get('/health/')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json(),{'status':'ok'})

    def test_unavailable_database_has_no_connection_details_in_response(self):
        from django.db import OperationalError
        with patch('research_backend.health.connection.cursor',side_effect=OperationalError('private database details')):
            response=self.client.get('/health/')
        self.assertEqual(response.status_code,503)
        self.assertEqual(response.json(),{'status':'unavailable'})


class AdminRecoveryAccessTests(TestCase):
    def test_staff_can_sign_in_to_admin_after_framework_upgrade(self):
        User.objects.create_superuser(username='admin-fixture',password='Admin-fixture-94!')
        self.assertTrue(self.client.login(username='admin-fixture',password='Admin-fixture-94!'))
        response=self.client.get('/admin/')
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'Site administration')


class AdminSkillConsistencyTests(TestCase):
    def setUp(self):
        from django.test import RequestFactory
        self.owner=User.objects.create_superuser(username='owner-admin',password='Admin-fixture-94!')
        self.profile=Researcher.objects.create(full_name='Skill fixture',email='skill@example.invalid')
        self.skill=Skill.objects.create(name='Python')
        self.request=RequestFactory().post('/admin/')
        self.request.user=self.owner

    def test_admin_skill_row_edit_updates_json_and_queues_without_network(self):
        from django.contrib import admin
        from types import SimpleNamespace
        row=ResearcherSkill(researcher=self.profile,skill=self.skill,level=85)
        with patch('core.services._gemini_request') as api:
            admin.site._registry[ResearcherSkill].save_model(self.request,row,SimpleNamespace(changed_data=['level']),False)
            api.assert_not_called()
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.skills,{'Python':85})
        self.assertEqual(AnalysisJob.objects.get().kind,'embedding')

    def test_admin_skill_rename_keeps_json_keys_consistent(self):
        from django.contrib import admin
        from types import SimpleNamespace
        ResearcherSkill.objects.create(researcher=self.profile,skill=self.skill,level=85)
        self.skill.name='Python Programming'
        admin.site._registry[Skill].save_model(self.request,self.skill,SimpleNamespace(changed_data=['name']),True)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.skills,{'Python Programming':85})

    def test_admin_skill_delete_clears_stale_vectors(self):
        from django.contrib import admin
        from core.analysis import refresh_skills_from_rows
        ResearcherSkill.objects.create(researcher=self.profile,skill=self.skill,level=85)
        refresh_skills_from_rows(self.profile.pk)
        self.profile.embedding=[1.]*768;self.profile.embedding_model='old-model';self.profile.save()
        admin.site._registry[Skill].delete_model(self.request,self.skill)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.skills,{})
        self.assertIsNone(self.profile.embedding)
        self.assertFalse(AnalysisJob.objects.filter(status='pending').exists())

    def test_skill_admin_form_enforces_same_zero_to_hundred_scale(self):
        from django.forms import modelform_factory
        form_class=modelform_factory(ResearcherSkill,fields=['researcher','skill','level'])
        self.assertFalse(form_class({'researcher':self.profile.pk,'skill':self.skill.pk,'level':101}).is_valid())
        self.assertTrue(form_class({'researcher':self.profile.pk,'skill':self.skill.pk,'level':85}).is_valid())

    def test_department_difference_alone_never_creates_a_recommendation(self):
        from core.services import get_collaboration_suggestions
        self.profile.skills={'Python':20};self.profile.department=Department.objects.create(name='First');self.profile.save()
        other=Researcher.objects.create(full_name='Unknown expertise',email='unknown@example.invalid',department=Department.objects.create(name='Second'))
        self.assertEqual(get_collaboration_suggestions(self.profile.pk),[])
        other.skills={'Rust':90};other.save()
        self.assertEqual(get_collaboration_suggestions(self.profile.pk),[])

    def test_researcher_admin_inline_updates_the_canonical_skill_state(self):
        from django.utils import timezone
        self.client.force_login(self.owner)
        now=timezone.now()
        payload={
            'full_name':self.profile.full_name,'email':self.profile.email,'role':'student','title':'','bio':'',
            'created_at_0':now.strftime('%Y-%m-%d'),'created_at_1':now.strftime('%H:%M:%S'),
            'researcher_skills-TOTAL_FORMS':'1','researcher_skills-INITIAL_FORMS':'0',
            'researcher_skills-MIN_NUM_FORMS':'0','researcher_skills-MAX_NUM_FORMS':'1000',
            'researcher_skills-0-researcher':str(self.profile.pk),'researcher_skills-0-skill':str(self.skill.pk),
            'researcher_skills-0-level':'80','_save':'Save',
        }
        response=self.client.post(f'/admin/core/researcher/{self.profile.pk}/change/',payload)
        self.assertEqual(response.status_code,302)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.skills,{'Python':80})
        self.assertEqual(ResearcherSkill.objects.get(researcher=self.profile).level,80)
        self.assertEqual(AnalysisJob.objects.get().kind,'embedding')


class OfflineInventoryReviewTests(TestCase):
    def inventory(self, last=None):
        from core.recovery_review import TABLES
        loader=MigrationExecutor(connection).loader
        leaf=loader.graph.leaf_nodes('core')[0]
        names=[name for app,name in loader.graph.forwards_plan(leaf) if app=='core']
        last=last or leaf[1]
        applied=names[:names.index(last)+1]
        state=loader.project_state([('core',last)])
        columns={model._meta.db_table:[field.column for field in model._meta.concrete_fields] for model in state.apps.get_models() if model._meta.db_table in TABLES}
        return {'counts':{'users':3,'staff':1,'researchers':2,'unlinked_users':1,'projects':1},'columns':columns,'core_migrations':applied}

    def test_valid_review_does_not_open_any_database_connection(self):
        from core.recovery_review import review_inventory
        payload=self.inventory()
        with self.assertNumQueries(0):report=review_inventory(payload)
        self.assertTrue(report['review_passed'])
        self.assertEqual(report['pending_migrations'],[])
        self.assertFalse(report['database_writes_performed'])

    def test_missing_critical_column_blocks_migration(self):
        from core.recovery_review import review_inventory
        payload=self.inventory();payload['columns']['researcher'].remove('role')
        report=review_inventory(payload)
        self.assertFalse(report['review_passed'])
        self.assertIn('role',report['column_differences']['researcher']['missing_columns'])

    def test_gapped_history_is_never_treated_as_an_upgrade_plan(self):
        from core.recovery_review import review_inventory
        payload=self.inventory();payload['core_migrations'].pop(1)
        report=review_inventory(payload)
        self.assertFalse(report['review_passed'])
        self.assertTrue(any('prefix' in message for message in report['errors']))

    def test_editor_wrapper_and_valid_legacy_schema_produce_pending_plan(self):
        from core.recovery_review import review_inventory
        payload=self.inventory('0021_researcher_is_analyzing')
        report=review_inventory([{'recovery_inventory':payload}])
        self.assertTrue(report['review_passed'])
        self.assertIn('0027_alter_researcherskill_level',report['pending_migrations'])

    def test_columns_ahead_of_recorded_history_require_manual_review(self):
        from core.recovery_review import review_inventory
        payload=self.inventory('0021_researcher_is_analyzing')
        payload['columns']['researcher'].append('embedding_model')
        report=review_inventory(payload)
        self.assertFalse(report['review_passed'])
        self.assertIn('embedding_model',report['column_differences']['researcher']['extra_columns'])

    def test_existing_data_without_any_history_is_not_treated_as_fresh_database(self):
        from core.recovery_review import review_inventory
        payload=self.inventory();payload['core_migrations']=[];payload['columns']={}
        report=review_inventory(payload)
        self.assertFalse(report['review_passed'])
        self.assertTrue(any('no declared' in message for message in report['errors']))

    def test_unknown_branch_still_blocks_but_exposes_extra_live_columns(self):
        from core.recovery_review import review_inventory
        payload=self.inventory('0021_researcher_is_analyzing')
        payload['core_migrations'] += ['0005_projectresearcher_contribution_pct_and_more', '0011_project_budget_researcher_idx_researcher_name_and_more']
        payload['columns']['project'] += ['budget', 'updated_at']
        payload['columns']['researcher'].append('updated_at')
        with self.assertNumQueries(0):report=review_inventory(payload)
        self.assertFalse(report['review_passed'])
        self.assertTrue(report['column_comparison_diagnostic_only'])
        self.assertEqual(report['column_comparison_basis'],'0021_researcher_is_analyzing')
        self.assertEqual(report['column_differences']['project']['extra_columns'],['budget','updated_at'])
        self.assertEqual(report['column_differences']['researcher']['extra_columns'],['updated_at'])

    def test_gapped_history_is_not_used_for_column_comparison(self):
        from core.recovery_review import review_inventory
        payload=self.inventory();payload['core_migrations'].pop(2)
        report=review_inventory(payload)
        self.assertIsNone(report['column_comparison_basis'])
        self.assertEqual(report['column_differences'],{})


class CleanupSchemaGuardTests(TestCase):
    def test_unknown_migration_blocks_registration_without_writes(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from django.db.migrations.recorder import MigrationRecorder
        from core.models import DemoDataset
        from io import StringIO
        owner=User.objects.create_superuser(username='schema-owner',password='Fixture-password-94!')
        MigrationRecorder(connection).record_applied('core','0011_project_budget_researcher_idx_researcher_name_and_more')
        with self.assertRaisesMessage(CommandError,'unknown core migration history'):
            call_command('register_legacy_demo',all_accounts_confirmed=True,apply=True,stdout=StringIO())
        self.assertFalse(DemoDataset.objects.exists())
        self.assertTrue(User.objects.filter(pk=owner.pk).exists())

    def test_unmapped_column_blocks_reset_before_backup_or_deletion(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from io import StringIO
        from pathlib import Path
        from types import SimpleNamespace
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            call_command('demo_data',apply=True,credentials_file=str(path/'original.json'),stdout=StringIO())
            users=list(User.objects.values_list('pk','password'))
            describe=connection.introspection.get_table_description
            def legacy_columns(cursor, table):
                columns=list(describe(cursor,table))
                return columns+[SimpleNamespace(name='updated_at')] if table=='researcher' else columns
            with patch.object(connection.introspection,'get_table_description',side_effect=legacy_columns):
                with self.assertRaisesMessage(CommandError,'unmapped or missing columns'):
                    call_command('demo_data',apply=True,reset=True,credentials_file=str(path/'replacement.json'),backup_dir=str(path/'backup'),stdout=StringIO())
            self.assertEqual(list(User.objects.values_list('pk','password')),users)
            self.assertFalse((path/'replacement.json').exists())
            self.assertFalse((path/'backup').exists())

    def test_pending_core_migration_blocks_recovery_writes(self):
        from core.recovery_schema import assert_cleanup_schema
        from core.management.commands.demo_data import DELETE_ORDER
        from django.db.migrations.recorder import MigrationRecorder
        from django.core.management.base import CommandError
        leaf=MigrationExecutor(connection).loader.graph.leaf_nodes('core')[0]
        MigrationRecorder(connection).record_unapplied(*leaf)
        with self.assertRaisesMessage(CommandError,'must be applied first'):
            assert_cleanup_schema(connection,DELETE_ORDER+['core.DemoDataset'])
