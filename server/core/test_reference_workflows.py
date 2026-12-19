from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient
from core.models import AuthorPublication, Department, Project, Researcher


class ReferenceLifecycleTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username='qa-admin', is_staff=True)
        self.person = Researcher.objects.create(user=self.admin, full_name='QA Admin', email='qa-admin@example.invalid')
        self.project = Project.objects.create(pi=self.person, title='Reference workflow')
        self.client = APIClient(); self.client.force_authenticate(self.admin)

    def test_staff_reference_lifecycles_and_project_funding_are_consistent(self):
        created = []
        def create(route, values, key):
            response = self.client.post('/api/'+route+'/', values, format='json')
            self.assertEqual(response.status_code, 201, response.data)
            item = response.data[key]; created.append((route, item))
            self.assertEqual(self.client.get(f'/api/{route}/{item}/').status_code, 200)
            return item
        create('departments', {'name':'QA Department','code':'QA-REF'}, 'department_id')
        create('skills', {'name':'QA Skill'}, 'skill_id')
        tag = create('tags', {'name':'QA Tag'}, 'tag_id')
        create('entity-tags', {'tag':tag,'entity_type':'project','entity_id':self.project.pk}, 'entity_tag_id')
        agency = create('funding-agencies', {'name':'QA Agency','country':'TR'}, 'funding_agency_id')
        grant = create('funding-grants', {'project':self.project.pk,'funding_agency':agency,'amount':'100.00','currency':'TRY','program_name':'QA Program'}, 'grant_id')
        self.assertEqual(self.client.patch(f'/api/funding-grants/{grant}/',{'amount':'150.00'},format='json').status_code,200)
        funding = self.client.get(f'/api/projects/{self.project.pk}/funding/').data
        self.assertEqual(funding[0]['amount'], '150.00')
        projects = self.client.get(f'/api/funding-agencies/{agency}/projects/').data
        self.assertEqual(projects[0]['project_id'],self.project.pk)
        publication = create('publications', {'title':'QA Publication','year':2026,'project':self.project.pk}, 'publication_id')
        AuthorPublication.objects.create(publication_id=publication, researcher=self.person, author_order=1)
        authors = self.client.get(f'/api/publications/{publication}/authors/').data
        self.assertEqual(authors, [{'researcher_id': self.person.pk, 'full_name': self.person.full_name, 'order': 1}])
        for route, item in reversed(created):
            self.assertEqual(self.client.delete(f'/api/{route}/{item}/').status_code,204)
        self.assertEqual(Department.objects.count(),0)

    def test_normal_accounts_cannot_create_or_mutate_reference_data(self):
        self.client.force_authenticate(User.objects.create_user(username='qa-normal'))
        for route in ['departments','skills','tags','entity-tags','funding-agencies','funding-grants','publications']:
            self.assertEqual(self.client.post('/api/'+route+'/',{},format='json').status_code,403)
