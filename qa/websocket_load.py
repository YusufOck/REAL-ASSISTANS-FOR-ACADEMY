"""Bounded live WebSocket delivery check, not an unrestricted stress generator.

Uses only the two controlled legacy demo accounts. At most 20 connections,
12 persisted messages, one HTTP send at a time, and a 30-second final hold.
Presentation accounts and unrelated records are never changed.
"""
import argparse
import asyncio
import json
import math
import os
import ssl
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests
from websockets.asyncio.client import connect


def percentile(values, fraction):
    values = sorted(values)
    return round(values[max(0, math.ceil(len(values) * fraction) - 1)], 3) if values else None


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--accounts', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--allow-live-writes', action='store_true', required=True)
    args = parser.parse_args()
    base = 'https://real-assistans-for-academy.onrender.com'
    report_path = Path(args.report)
    marker = 'PERF-WS-' + datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    report = {'started_at': datetime.now(timezone.utc).isoformat(), 'target': base,
              'marker': marker, 'connection_limit': 20, 'message_limit': 12,
              'messages_retained_in_controlled_accounts': True, 'stages': [], 'errors': []}

    def save():
        report_path.write_text(json.dumps(report, indent=2))
        report_path.chmod(0o600)

    response = requests.get(base + '/health/', timeout=60)
    response.raise_for_status()
    report['backend_revision'] = response.headers.get('X-ResearchOS-Revision')
    accounts = json.loads(Path(args.accounts).read_text())['accounts']
    actors = []
    for email in ['demo.lead@researchos.example', 'demo.researcher@researchos.example']:
        account = next(a for a in accounts if a['email'] == email)
        session = requests.Session()
        token = session.post(base + '/api/token/', json={'username': email, 'password': account['password']}, timeout=45)
        token.raise_for_status()
        access = token.json()['access']
        session.headers['Authorization'] = 'Bearer ' + access
        me = session.get(base + '/api/researchers/me/', timeout=30)
        me.raise_for_status()
        actors.append({'session': session, 'token': access, 'id': me.json()['researcher_id']})
    context = ssl.create_default_context()
    ca = Path('/usr/local/share/ca-certificates/environment-proxy-ca.crt')
    if ca.exists():
        context.load_verify_locations(cafile=str(ca))
    sockets, pumps, pending = [], [], {}
    started = time.monotonic()
    closing = False

    async def receive(index, socket):
        try:
            async for raw in socket:
                event = json.loads(raw)
                if event.get('type') != 'message.created':
                    continue
                message = event.get('message', {})
                state = pending.get(message.get('client_id'))
                if state:
                    if index in state['seen']:
                        state['duplicates'] += 1
                    else:
                        state['seen'][index] = time.monotonic() - state['started']
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            if not closing:
                report['errors'].append({'connection': index, 'error_type': type(exc).__name__})
                save()

    try:
        for count in [2, 5, 10, 20]:
            if time.monotonic() - started > 180:
                report['stop_reason'] = 'Time budget reached; higher concurrency not attempted'
                break
            while len(sockets) < count:
                index = len(sockets)
                actor = actors[index % 2]
                socket = await connect(
                    base.replace('https:', 'wss:') + '/ws/communications/',
                    origin='https://www.reserchos.com.tr', ssl=context,
                    proxy=os.getenv('HTTPS_PROXY') or True,
                    open_timeout=15, close_timeout=3, ping_interval=20,
                    ping_timeout=20, max_size=65536, max_queue=32,
                )
                await socket.send(json.dumps({'type': 'authenticate', 'token': actor['token']}))
                ready = json.loads(await asyncio.wait_for(socket.recv(), 10))
                if ready.get('type') != 'ready' or ready.get('researcher_id') != actor['id']:
                    raise RuntimeError('WebSocket authentication readiness mismatch')
                sockets.append(socket)
                pumps.append(asyncio.create_task(receive(index, socket)))
                await asyncio.sleep(.5)
            latencies, statuses, message_ids, total_frames, duplicates = [], [], [], 0, 0
            for number in range(3):
                if report['errors']:
                    raise RuntimeError('A connection failed; higher load not attempted')
                key = str(uuid.uuid4())
                state = {'started': time.monotonic(), 'seen': {}, 'duplicates': 0}
                pending[key] = state
                response = await asyncio.to_thread(
                    actors[0]['session'].post, base + '/api/messages/',
                    json={'recipient_id': actors[1]['id'], 'body': f'{marker} controlled delivery check {count}/{number+1}', 'client_id': key},
                    timeout=30,
                )
                statuses.append(response.status_code)
                if response.status_code != 201:
                    raise RuntimeError('Send did not succeed; higher load not attempted')
                message_ids.append(response.json()['id'])
                deadline = time.monotonic() + 15
                while len(state['seen']) < count and time.monotonic() < deadline:
                    await asyncio.sleep(.02)
                if len(state['seen']) != count:
                    raise RuntimeError('Delivery timeout; higher load not attempted')
                latencies.extend(state['seen'].values())
                duplicates += state['duplicates']
                total_frames += len(state['seen'])
                await asyncio.sleep(1)
            stage = {'connections': count, 'messages': 3, 'expected_frames': count * 3,
                     'received_frames': total_frames, 'duplicate_frames': duplicates,
                     'send_statuses': statuses, 'message_ids': message_ids,
                     'delivery_p50_seconds': percentile(latencies, .5),
                     'delivery_p95_seconds': percentile(latencies, .95),
                     'delivery_max_seconds': round(max(latencies), 3)}
            report['stages'].append(stage)
            save()
            print(json.dumps(stage), flush=True)
            if stage['delivery_p95_seconds'] > 15 or duplicates:
                report['stop_reason'] = 'Delivery or duplication threshold reached'
                break
        await asyncio.sleep(30)
        report['stable_hold_seconds'] = 30
        report['success'] = len(report['stages']) == 4 and not report['errors'] and not report.get('stop_reason')
    except Exception as exc:
        report['success'] = False
        report['failure_type'] = type(exc).__name__
        report['stop_reason'] = str(exc) if isinstance(exc, RuntimeError) else 'Connection/request failed; higher load not attempted'
    finally:
        closing = True
        for task in pumps:
            task.cancel()
        await asyncio.gather(*pumps, return_exceptions=True)
        await asyncio.gather(*(s.close() for s in sockets), return_exceptions=True)
        report['elapsed_seconds'] = round(time.monotonic() - started, 1)
        report['finished_at'] = datetime.now(timezone.utc).isoformat()
        save()
        print(json.dumps({'success': report['success'], 'errors': report['errors'], 'elapsed_seconds': report['elapsed_seconds']}), flush=True)
    if not report['success']:
        raise SystemExit(1)


if __name__ == '__main__':
    asyncio.run(main())
