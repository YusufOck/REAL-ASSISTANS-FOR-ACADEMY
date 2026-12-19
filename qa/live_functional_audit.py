"""Explicitly authorized live acceptance checks; credentials and tokens never enter reports."""
import argparse
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--accounts', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--allow-live-writes', action='store_true', required=True)
    args = parser.parse_args()
    base = 'https://real-assistans-for-academy.onrender.com/api'
    marker = 'QA-' + datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6]
    report = {'run': marker, 'target': base, 'checks': [], 'requests': [], 'cleanup': [], 'project_id': None}
    target = Path(args.report)
    target.parent.mkdir(parents=True, exist_ok=True)

    def save():
        target.write_text(json.dumps(report, indent=2, ensure_ascii=False))
        target.chmod(0o600)

    def check(name, passed, **details):
        report['checks'].append({'name': name, 'passed': bool(passed), **details})
        save()
        print(('PASS ' if passed else 'FAIL ') + name, flush=True)

    def call(actor, method, path, body=None, expected=None, name=None):
        start = time.monotonic()
        response = actor.request(method, base + path, json=body, timeout=(10, 100), allow_redirects=False)
        report['requests'].append({'method': method, 'path': path, 'status': response.status_code, 'seconds': round(time.monotonic() - start, 3)})
        if expected is not None:
            check(name or method + ' ' + path, response.status_code in expected, actual=response.status_code, expected=expected)
        save()
        try:
            data = response.json()
        except ValueError:
            data = None
        return response, data

    def rows(data):
        return data if isinstance(data, list) else data.get('results', []) if isinstance(data, dict) else []

    public = requests.Session()
    actors = {}
    profiles = {}
    before_notifications = {}
    project = None
    try:
        _, deps = call(public, 'GET', '/departments/', expected=[200], name='Public departments')
        dept = rows(deps)[0]['department_id']
        for path in ['/researchers/', '/projects/', '/notifications/']:
            call(public, 'GET', path, expected=[401], name='Anonymous access rejected: ' + path)
        accounts = json.loads(Path(args.accounts).read_text())['accounts']
        emails = {'lead': 'demo.lead@researchos.example', 'member': 'demo.researcher@researchos.example', 'partner': 'demo.partner@researchos.example', 'admin': 'demo.owner@researchos.example'}
        for role, email in emails.items():
            account = next(v for v in accounts if v['email'] == email)
            session = requests.Session()
            response, tokens = call(public, 'POST', '/token/', {'username': account['email'], 'password': account['password']}, [200], 'Login ' + role)
            if response.status_code != 200:
                raise RuntimeError('Required demo login failed')
            session.headers['Authorization'] = 'Bearer ' + tokens['access']
            actors[role] = session
            _, me = call(session, 'GET', '/researchers/me/', expected=[200], name='Own dashboard ' + role)
            profiles[role] = me
            _, notes = call(session, 'GET', '/notifications/?page_size=100')
            before_notifications[role] = {n['notification_id'] for n in rows(notes)}
            if role == 'lead':
                call(public, 'POST', '/token/refresh/', {'refresh': tokens['refresh']}, [200], 'Refresh session')
        lead, member, partner, admin = [actors[v] for v in ['lead', 'member', 'partner', 'admin']]
        lid, mid, pid, aid = [profiles[v]['researcher_id'] for v in ['lead', 'member', 'partner', 'admin']]
        _, directory = call(lead, 'GET', '/researchers/?page_size=1', expected=[200], name='Researcher pagination')
        check('Pagination metadata matches returned page', directory['count'] >= len(rows(directory)) and (bool(directory.get('next')) == (directory['count'] > len(rows(directory)))))
        _, detail = call(lead, 'GET', f'/researchers/{mid}/', expected=[200], name='View another researcher profile')
        check('Other profile omits private messages and vectors', not any(k in detail for k in ['notifications', 'received_requests', 'embedding', 'user', 'suggestions_json']))
        call(member, 'PATCH', f'/researchers/{lid}/', {'title': marker}, [403], 'Foreign profile editing denied')
        call(member, 'PATCH', '/researchers/me/', {'role': 'admin'}, [400], 'Self role promotion denied')
        old_title = profiles['member']['title']
        call(member, 'PATCH', '/researchers/me/', {'title': marker}, [200], 'Edit own profile')
        call(member, 'PATCH', '/researchers/me/', {'title': old_title}, [200], 'Restore own profile')
        call(lead, 'POST', '/projects/', {'title': marker, 'estimated_budget': '-1.00'}, [400], 'Negative project budget rejected')
        body = {'title': marker + ' Robotics validation', 'summary': 'Disposable acceptance test for robotics and environmental monitoring.', 'requirements': 'Python robotics machine learning sensor data analysis environmental monitoring', 'estimated_budget': '1250.00', 'phase': 'PLANNING', 'department': dept, 'start_date': '2026-01-01', 'end_date': '2027-01-01'}
        response, project = call(lead, 'POST', '/projects/', body, [201], 'Create project')
        if response.status_code != 201:
            raise RuntimeError('Test project creation failed')
        project_id = project['project_id']; report['project_id'] = project_id
        root = f'/projects/{project_id}/'
        check('Project owner assigned to authenticated lead', project['pi'] == lid)
        call(partner, 'GET', root, expected=[404], name='Private project hidden from outsider')
        call(lead, 'PATCH', root, {'phase': 'ACTIVE'}, [200], 'Update project phase')
        call(lead, 'PATCH', root, {'end_date': '2025-01-01'}, [400], 'Invalid partial date change rejected')
        # Real AI queue is observed rather than replaced with a fixture.
        deadline = time.monotonic() + 100
        while time.monotonic() < deadline:
            _, current = call(lead, 'GET', root)
            if current.get('analysis_status') in ['completed', 'failed']:
                break
            time.sleep(3)
        check('Real project AI job completes', current.get('analysis_status') == 'completed', analysis_status=current.get('analysis_status'))
        check('Completed AI output remains stored after a phase update', len(current.get('embedding') or []) == 768 and bool(current.get('embedding_model')), embedding_dimensions=len(current.get('embedding') or []), embedding_model=current.get('embedding_model'))
        _, suggestions = call(lead, 'GET', root + 'suggestions/', expected=[200], name='Project-specific recommendations')
        check('Project recommendations contain candidates with scores', isinstance(suggestions, list) and bool(suggestions) and all('researcher_id' in x and ('score' in x or 'match_score' in x) for x in suggestions))
        check('Project recommendations exclude the lead and use valid percentages', isinstance(suggestions, list) and all(x['researcher_id'] != lid and 0 <= x.get('score', x.get('match_score', -1)) <= 100 for x in suggestions))
        call(lead, 'POST', root + 'researchers/', {}, [400], 'Missing member ID gives validation error')
        call(lead, 'POST', root + 'researchers/', {'researcher_id': 2147483647}, [400, 404], 'Unknown member ID gives validation error')
        call(lead, 'POST', root + 'researchers/', {'researcher_id': aid, 'role': 'QA Collaborator'}, [201], 'Lead adds project participant')
        call(lead, 'POST', root + 'researchers/', {'researcher_id': aid}, [200, 201], 'Repeated participant add is idempotent')
        _, crew = call(lead, 'GET', root + 'researchers/', expected=[200], name='List project participants')
        check('Direct member appears once', sum(x['researcher_id'] == aid for x in crew) == 1)
        call(lead, 'DELETE', root + 'researchers/', {'researcher_id': aid}, [200, 204], 'Lead removes project participant')
        _, crew = call(lead, 'GET', root + 'researchers/')
        check('Removed participant no longer in crew', not any(x['researcher_id'] == aid for x in crew))

        def invite(receiver_role, kind='invite', sender_role='lead'):
            sender = actors[sender_role]; receiver_id = profiles[receiver_role]['researcher_id']
            return call(sender, 'POST', f'/researchers/{receiver_id}/send-request/', {'receiver_id': receiver_id, 'project_id': project_id, 'request_type': kind, 'message': marker + ' cover message'}, [201], kind + ' sent to ' + receiver_role)

        def relevant(role):
            _, me = call(actors[role], 'GET', '/researchers/me/')
            return [n for n in me['notifications'] if n.get('project_id') == project_id]

        invite('member')
        pending = next(n for n in relevant('member') if n['status'] == 'pending')
        check('Invitation preserves cover message', pending['request_message'] == marker + ' cover message')
        request_id = pending['request_id']
        call(partner, 'POST', '/researchers/respond-request/', {'request_id': request_id, 'status': 'accepted'}, [403], 'Only invitation recipient can respond')
        call(lead, 'POST', f'/researchers/{mid}/send-request/', {'receiver_id': mid, 'project_id': project_id, 'request_type': 'invite'}, [400], 'Duplicate pending invitation rejected')
        decision = {'request_id': request_id, 'status': 'accepted', 'response_message': marker + ' acceptance message'}
        call(member, 'POST', '/researchers/respond-request/', decision, [200], 'Accept invitation with response message')
        call(member, 'POST', '/researchers/respond-request/', decision, [200], 'Repeat acceptance does not duplicate membership')
        call(member, 'POST', '/researchers/respond-request/', {**decision, 'status': 'rejected'}, [409], 'Conflicting repeated decision rejected')
        _, crew = call(lead, 'GET', root + 'researchers/')
        check('Invitation adds the receiver exactly once', sum(x['researcher_id'] == mid for x in crew) == 1)
        lead_notes = relevant('lead')
        response_note = next(n for n in lead_notes if n['request_id'] == request_id)
        check('Sender receives decision message', response_note['rejection_note'] == marker + ' acceptance message')
        check('Response notification identifies the responding person', response_note['sender_name'] == profiles['member']['full_name'])
        call(member, 'POST', root + 'researchers/', {'researcher_id': pid}, [403], 'Member cannot add another participant')
        call(member, 'DELETE', root + 'researchers/', {'researcher_id': lid}, [403], 'Member cannot remove project lead')
        call(lead, 'PATCH', f"/notifications/{pending['notification_id']}/", {'is_read': True}, [404], 'Cannot mark another user notification read')
        own_note = response_note['notification_id']
        call(lead, 'PATCH', f'/notifications/{own_note}/', {'is_read': True}, [200], 'Mark own notification read')
        call(partner, 'DELETE', f'/notifications/{own_note}/', expected=[404], name='Cannot delete another user notification')
        call(lead, 'DELETE', f'/notifications/{own_note}/', expected=[204], name='Delete own notification')
        invite('partner')
        rejected = next(n for n in relevant('partner') if n['status'] == 'pending')
        call(partner, 'POST', '/researchers/respond-request/', {'request_id': rejected['request_id'], 'status': 'rejected', 'response_message': marker + ' rejection message'}, [200], 'Reject invitation with reason')
        _, crew = call(lead, 'GET', root + 'researchers/')
        check('Rejected invitation does not add a member', not any(x['researcher_id'] == pid for x in crew))
        call(lead, 'POST', f'/researchers/{pid}/send-request/', {'receiver_id': pid, 'project_id': project_id, 'request_type': 'invite'}, [403], 'Rejected invitation cooldown enforced')
        invite('lead', kind='join_request', sender_role='partner')
        join = next(n for n in relevant('lead') if n['status'] == 'pending')
        call(lead, 'POST', '/researchers/respond-request/', {'request_id': join['request_id'], 'status': 'accepted', 'response_message': marker + ' join approved'}, [200], 'Lead accepts a join request')
        _, crew = call(lead, 'GET', root + 'researchers/')
        check('Join request adds the applicant', any(x['researcher_id'] == pid for x in crew))
        call(lead, 'DELETE', root + 'researchers/', {'researcher_id': lid}, [400], 'Project lead cannot be removed')
        for path in ['/dashboard/general-stats/', '/dashboard/department-distribution/', '/dashboard/top-skills/', '/network/']:
            call(lead, 'GET', path, expected=[200], name='Statistics/network ' + path)
        call(member, 'POST', '/departments/', {'name': marker}, [403], 'Normal account cannot alter department catalog')
        call(lead, 'POST', '/notifications/', {'recipient': mid, 'message': marker}, [405], 'Notification forgery is not exposed as create')
    except Exception as exc:
        check('Audit infrastructure/completion', False, error=type(exc).__name__)
    finally:
        if project:
            # Cleanup exclusively touches notifications referencing this run's unique project.
            for role, actor in actors.items():
                try:
                    _, me = call(actor, 'GET', '/researchers/me/')
                    for n in me.get('notifications', []):
                        if n.get('project_id') == project['project_id'] and n['notification_id'] not in before_notifications.get(role, set()):
                            response, _ = call(actor, 'DELETE', f"/notifications/{n['notification_id']}/")
                            report['cleanup'].append({'kind': 'notification', 'id': n['notification_id'], 'status': response.status_code})
                except Exception:
                    report['cleanup'].append({'kind': 'notification', 'actor': role, 'status': 'failed'})
            try:
                response, _ = call(actors['lead'], 'DELETE', f"/projects/{project['project_id']}/")
                report['cleanup'].append({'kind': 'project', 'id': project['project_id'], 'status': response.status_code})
                check('Disposable project cleanup', response.status_code == 204)
            except Exception:
                check('Disposable project cleanup', False)
        report['passed'] = sum(x['passed'] for x in report['checks'])
        report['failed'] = sum(not x['passed'] for x in report['checks'])
        save()
        print(json.dumps({'report': str(target), 'passed': report['passed'], 'failed': report['failed']}), flush=True)
    return 1 if report['failed'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
