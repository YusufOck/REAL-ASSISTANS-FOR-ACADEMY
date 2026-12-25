# Presentation UX and AI Latency — 25 December 2026

## What was measured

The real website, **https://www.reserchos.com.tr**, was opened in fresh Chromium contexts. The timing runner signs in through the UI, loads the researcher directory and project list, creates one disposable project, opens its AI panel immediately, verifies a real completed analysis with a stored **768-dimensional `gemini-embedding-001` embedding**, and deletes only that project afterward. Three verification runs are sequential, not concurrent load tests. Presentation accounts 6/7 are not used for these writes.

Measurements include this Cloud browser's network path and normal Playwright interaction overhead. A fresh browser cache does **not** mean the Render server was asleep. The service was not deliberately suspended, restarted, or forced into a cold start. API request duration includes network, authentication, and database work; it is not an isolated SQL benchmark.

## Baseline and changes

On application revision `a7863d0adc5a7ddecf016e50d43989b00eb82e0a`, the baseline observed **11.32 seconds from clicking START OPERATION to visible AI recommendations**, including project persistence, UI refresh, authorization lookup, and matching. Opening recommendations for an already analyzed project took **2.49 seconds**. The previously reported 1.9-second analysis observation started after project creation; it was **not** the complete create-to-result wait.

The implemented improvements are:

- Successful login navigates immediately, removing a deliberate one-second timer.
- A successfully saved project card is rendered from the server's create response. A background list refresh no longer blocks showing the new card.
- Project details reuse the authenticated researcher ID already returned in the private notification feed. A full profile lookup remains as a compatibility fallback when that field is unavailable. Server-side project permissions remain authoritative.
- Dashboard GET no longer preloads unused relational skill rows and the entire notification history, or starts an unnecessary explicit transaction. Profile writes and AI-job enqueueing remain atomic. A private-data regression enforces a seven-query dashboard budget with forced authentication in the isolated test fixture; JWT authentication and remote connection setup are outside that count.
- Pending AI analysis shows clear English progress text. The open panel updates automatically when the real job completes. Failed analysis shows an explicit error and does not present stale matches as successful. The runner verifies a genuine embedding separately.
- Analysis refresh uses one request at a time, skips hidden/offline tabs, and does not compete with an in-flight list read. The final UI checks again one second after the preceding request completes, rather than starting overlapping fixed-interval reads on a slow connection.

The baseline directory and project-route durations were excluded: their first selectors could match the outgoing page. The corrected runner waits for the destination route, its API response, and the actual destination content. An intermediate run stopped on a duplicate responsive-table selector before creating a project; this was a test locator problem, not an application failure.

## Final live measurements

All three runs succeeded against backend revision **`99361100b06d236c8d9009d92f8b692057877930`**. Runs 1/2 used the initial UI improvements; the last column uses the additional sequential-refresh UI revision **`929e4641a70c6b23935ea886edf82ec53022600c`**, with Vercel success confirmed and `/assets/index-BCBBUDyH.js` observed in the real browser.

| User-visible step | Run 1 | Run 2 | Final UI run |
| --- | ---: | ---: | ---: |
| Fresh registration form visible | 2.28 s | 1.69 s | 2.03 s |
| Department options usable | 2.59 s | 1.72 s | 2.06 s |
| Sign-in click to populated dashboard | 8.35 s | 7.33 s | 8.40 s |
| Users click to directory rows | 3.32 s | 3.73 s | 3.23 s |
| Project click to project data | 2.57 s | 2.42 s | 2.66 s |
| Create click to saved project card | 3.15 s | 3.22 s | 3.22 s |
| Create click to AI panel open | 3.50 s | 3.70 s | 3.56 s |
| Create click to real recommendations visible | **12.88 s** | **8.01 s** | **11.40 s** |
| Reopen recommendations after analysis is ready | 2.60 s | 2.44 s | 2.47 s |

Each project had a completed genuine analysis with a persisted 768-dimensional embedding. Disposable projects **17, 18, and 19** were deleted with HTTP 204 and verified absent with HTTP 404. The baseline's project 16 was also cleaned. No browser runtime errors were recorded.

Final read-only postflight confirmed all four timing projects are absent, existing projects **1/2** and all **7 researcher profiles** are preserved, and presentation accounts **6/7** still have completed analyses and **zero projects, notifications, conversation threads, or unread messages**. Health returned HTTP 200 on backend 9936110 and realtime delivery remained enabled. Their login details were unchanged.

The new saved card appears sooner than the baseline's 5.55 seconds, and opening the AI panel no longer waits for the full profile lookup. **The complete AI result is still variable: 8–13 seconds were observed.** The final 11.40-second result is close to the 11.32-second baseline, so these small samples do not establish an overall AI speedup. They demonstrate that the waiting state remains usable and results appear automatically. Dashboard sign-in is also still a several-second operation; it should be completed before screen sharing.

## First public homepage load

A separate fresh-browser, read-only visit observed first contentful paint at **1.144 seconds**, the promo UI at **1.97 seconds**, and the first video frame and carousel image ready by **2.91 seconds**. After dismissing the existing promo overlay, the login form was visible by **3.46 seconds from initial navigation**. No browser runtime errors were recorded.

This is one unthrottled observation. The homepage contains large existing promotional images/video; slower networks can take longer. The presentation guide uses the direct login route to focus the demonstration on the actual application.

## Regression evidence and scope

- Frontend: **26/26 unit tests**, ESLint, TypeScript, and production build passed.
- Local browser fixtures: **5/5 checks** passed for immediate saved-card rendering while the list read is held across a refresh interval without overlapping requests, pending-to-completed updates in the same open panel, explicit AI failure, older-feed identity fallback, read-only controls for another identity, and immediate post-authentication navigation. These are simulated failure/latency checks, separate from the real live AI timing runs.
- Backend: the affected workflow, recovery, and messaging suites passed **78/78**, and the new query-budget/private-data test passed independently.
- Earlier bounded HTTP/WebSocket load measurements remain in [CURRENT_PERFORMANCE_REPORT.md](CURRENT_PERFORMANCE_REPORT.md). They are not relabeled as measurements of these later UI/database changes.

New biography analysis makes separate text-generation and embedding requests and may take longer than project embedding. The prepared English presentation profiles already have completed real analyses. Repeated biography changes immediately before the presentation create avoidable new AI work.

Free-service wake-up time, external AI availability, weak networks, and large production datasets are outside these short warm-path observations. No fixed maximum latency or 24-hour availability is promised.

Private evidence: `/workspace/.academy/demo-latency-baseline/report.json`, `demo-latency-verified-1/report.json`, `demo-latency-verified-2/report.json`, `demo-latency-final-ui/report.json`, `demo-latency-postflight.json`, `landing-timing.json`, `demo-feedback-regression-final.log`, and `demo-latency-backend-regression.log`. Credentials and JWTs are not included in the reports.

## Reproduce

```sh
node qa/demo_latency.cjs /private/controlled-legacy-accounts.json /private/demo-timing --allow-live-writes
```

The live runner is pinned to the authorized domain and controlled legacy project-lead account. Run one at a time; it does not edit account profiles, send invitations, or send messages. Use the trusted environment CA with Chromium rather than disabling certificate validation. For the isolated regression, serve the local production build on `127.0.0.1:4173` and run `node qa/demo_feedback.cjs`; all API traffic is intercepted fixtures.
