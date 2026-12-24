"""Bounded read-only HTTP load with explicit live mode and stop conditions."""
import argparse
import concurrent.futures
import json
import math
import threading
import time
from pathlib import Path
from urllib.parse import urlparse
import requests


def percentile(values, fraction):
    ordered = sorted(values)
    return round(ordered[max(0, math.ceil(len(ordered) * fraction) - 1)], 3)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--base', required=True)
    p.add_argument('--accounts', required=True)
    p.add_argument('--report', required=True)
    p.add_argument('--live', action='store_true')
    args = p.parse_args()
    origin = urlparse(args.base)
    if args.live:
        assert args.base == 'https://real-assistans-for-academy.onrender.com/api'
    else:
        assert origin.hostname in ('127.0.0.1', 'localhost'), 'Stress mode only accepts an isolated local target'
    health = requests.get(args.base.removesuffix('/api') + '/health/', timeout=90)
    health.raise_for_status()
    accounts = json.loads(Path(args.accounts).read_text())['accounts']
    account = next((a for a in accounts if a['email'] == 'demo.lead@researchos.example'), accounts[0])
    response = requests.post(args.base + '/token/', json={'username': account['email'], 'password': account['password']}, timeout=90)
    response.raise_for_status()
    token = response.json()['access']
    endpoints = ['/researchers/me/', '/projects/', '/researchers/', '/dashboard/general-stats/', '/departments/', '/notifications/']
    phases = [(1, 12), (2, 16), (4, 24), (8, 32)] if args.live else [(1, 24), (5, 50), (10, 80), (20, 100), (40, 120)]
    report = {'target': args.base, 'backend_revision': health.headers.get('X-ResearchOS-Revision'), 'live': args.live, 'read_only': True, 'stages': [], 'stop_reason': None}
    target = Path(args.report)
    state = threading.local()
    lock = threading.Lock()
    next_start = [0.0]

    def request(index):
        if not hasattr(state, 'session'):
            state.session = requests.Session()
            state.session.headers['Authorization'] = 'Bearer ' + token
        if args.live:
            with lock:
                planned = max(time.monotonic(), next_start[0])
                next_start[0] = planned + 0.25
            time.sleep(max(0, planned - time.monotonic()))
        start = time.monotonic()
        endpoint = endpoints[index % len(endpoints)]
        try:
            r = state.session.get(args.base + endpoint, timeout=(5, 20 if args.live else 30), allow_redirects=False)
            status = r.status_code
        except requests.RequestException:
            status = 0
        return {'path': endpoint, 'status': status, 'seconds': round(time.monotonic() - start, 4)}

    for concurrency, count in phases:
        start = time.monotonic()
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
            results = list(pool.map(request, range(count)))
        duration = time.monotonic() - start
        timings = [v['seconds'] for v in results]
        errors = sum(v['status'] != 200 for v in results)
        stage = {'concurrency': concurrency, 'requests': count, 'errors': errors, 'error_rate': round(errors / count, 3), 'p50_seconds': percentile(timings, .5), 'p95_seconds': percentile(timings, .95), 'max_seconds': max(timings), 'requests_per_second': round(count / duration, 2), 'statuses': {str(code): sum(v['status'] == code for v in results) for code in sorted({v['status'] for v in results})}, 'samples': results}
        report['stages'].append(stage)
        if errors / count >= .05 or sum(v['status'] == 0 for v in results) >= 2 or (args.live and stage['p95_seconds'] > 15):
            report['stop_reason'] = 'Error/timeout/latency threshold reached; higher load not attempted'
        target.write_text(json.dumps(report, indent=2)); target.chmod(0o600)
        print(json.dumps({k: v for k, v in stage.items() if k != 'samples'}), flush=True)
        if report['stop_reason']:
            break
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
