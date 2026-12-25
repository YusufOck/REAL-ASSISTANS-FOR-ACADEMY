# Current HTTP and WebSocket Performance — 25 December 2026

These are new measurements of the deployed ASGI/WebSocket version **`b9ae49581f0f3e6968eac265bf08f049fd8541a3`**, not a reuse of the earlier WSGI results. The live dataset contained **7 researchers and 2 projects**. Profile changes and AI jobs for the English presentation were started only after both load runs finished.

Later user-visible page/AI timing checks and the subsequent UI/dashboard-read improvements are recorded in [DEMO_LATENCY_REPORT.md](DEMO_LATENCY_REPORT.md). The load figures below remain measurements of the version named above.

## Read-only HTTP load

The test issued **84 GET requests with zero errors**. Starts were capped at four requests per second; a failed/slow stage would stop higher concurrency.

| Concurrent clients | Requests | Errors | Median response | 95th percentile | Observed requests/s |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 12 | 0 | 1.834 s | 2.951 s | 0.53 |
| 2 | 16 | 0 | 1.890 s | 2.867 s | 1.02 |
| 4 | 24 | 0 | 1.714 s | 2.901 s | 1.87 |
| 8 | 32 | 0 | 1.984 s | 2.883 s | 2.80 |

Endpoints included the authenticated profile, project list, researcher directory, dashboard statistics, departments, and notifications. The current 8-client p95 of **2.883 s** is close to the previously recorded threaded WSGI result of 2.942 s; this does not establish a universal speed improvement. The current architecture's main messaging improvement is event-driven delivery without waiting for a polling interval.

## Concurrent WebSocket delivery

The bounded test grew from **2 to 20 authenticated open WebSockets** across the two controlled legacy demo accounts. It persisted three messages per stage, at most one HTTP send at a time, and checked delivery to every subscribed connection. A final 30-second hold exercised idle connections and heartbeat traffic. Total measured run time was **117.6 seconds**.

| Open connections | Persisted messages | Expected / received frames | Duplicates | Median delivery | 95th percentile delivery | Maximum |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 3 | 6 / 6 | 0 | 2.015 s | 2.087 s | 2.087 s |
| 5 | 3 | 15 / 15 | 0 | 2.010 s | 2.018 s | 2.018 s |
| 10 | 3 | 30 / 30 | 0 | 1.979 s | 2.039 s | 2.039 s |
| 20 | 3 | 60 / 60 | 0 | 2.202 s | 2.513 s | 2.520 s |

Result: **12 persisted messages, 111/111 expected frame deliveries, zero duplicates, zero recorded connection/request errors**. All sockets were closed after the test. The 12 clearly marked performance messages remain only in the two controlled legacy accounts; presentation accounts 6/7 were not used.

Delivery timing starts when the HTTP save request is initiated and ends when the WebSocket frame is received. It includes database and network time. It is not a measurement of Redis forwarding latency alone. The p95 at 20 connections was **2.513 s** on this client/network path.

## Practical scope

- This is a **short, bounded load and delivery check**, not a 24-hour soak test or proof of maximum capacity.
- Twenty sockets used two controlled identities, not twenty distinct researchers. The live dataset is small; large-directory/AI workloads were not simulated in this run.
- The free Render service's cold start, monthly quotas, regional network conditions, and external AI availability are outside these warm-run measurements.
- Earlier isolated tests with 507 profiles, 51 projects, and up to 40 clients are historical results in [QA_REPORT.md](QA_REPORT.md); they are not relabeled as measurements of this new WebSocket release.
- English demo changes after these measurements affect profile text and translated response labels. They do not change ASGI workers, transport, query algorithms, or connection limits.

## Reproduce safely

```sh
python qa/load_audit.py --base https://real-assistans-for-academy.onrender.com/api --accounts /private/live-accounts.json --report /private/http-load.json --live
python qa/websocket_load.py --accounts /private/live-accounts.json --report /private/websocket-load.json --allow-live-writes
```

Run the two commands sequentially. Do not mix profile edits, analysis jobs, or functional write tests into the timing window. The WebSocket runner is pinned to the authorized domain and two controlled legacy accounts, caps connections/messages, and stops on failures. It must not be changed into an unrestricted production stress generator.

Private evidence: `/workspace/.academy/current-asgi-http-load.json`, `current-asgi-http-load.log`, `current-websocket-load.json`, `current-websocket-load.log`. Credentials and JWTs are not stored in these reports.
