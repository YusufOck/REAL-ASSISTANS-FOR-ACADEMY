# English Presentation Demo Verification

Updated on **25 December 2026** for an English-speaking audience.

## Presentation identities

| Purpose | Existing profile | Display name | Professional title |
| --- | ---: | --- | --- |
| Project lead | 6 | Demo Daniel Miller | Greenhouse Research Project Coordinator |
| Research collaborator | 7 | Demo Emma Carter | Machine Learning and Sensor Data Researcher |

The existing accounts were updated in place. Login email addresses and passwords are unchanged; they remain private. Usernames are identifiers, not presentation text. No replacement accounts or passwords were generated.

Both biographies are in English. Genuine profile AI analysis completed again after the title changes; each profile has a stored **768-dimensional embedding** and model-generated skills. The example department is **Demo Robotics**. Recommendation explanations and generic notification labels were translated into English without changing ranking weights or permissions.

## English scenario

Project: **Smart Greenhouse - Water Savings and Irrigation Prediction**.

Project summary, technical requirements, private message examples, invitation, acceptance reply, presenter narration, and the complete [presentation guide](SUNUM_SENARYOSU.md) are in English. Copyable data is in [sunum-senaryosu.json](sunum-senaryosu.json).

The scenario demonstrates collaboration management. Daniel and Emma are fictional researchers; AI output, project recommendations, messages, requests, and membership changes use the real application. It does not claim that greenhouse hardware or an irrigation model is deployed.

## Final verification

The final two-account browser rehearsal passed **13/13 checks** on the real domain, using deployed application revision **`a7863d0adc5a7ddecf016e50d43989b00eb82e0a`**. Both accounts signed in, the directory found Emma, and her English profile opened an empty private conversation with the **Live** connection indicator.

Daniel created the English Smart Greenhouse project through the UI. Its genuine AI analysis completed with a stored **768-dimensional `gemini-embedding-001` embedding**. Emma appeared **first**, with a calculated match score of **79** in this run. Scores may change with profile or project edits; this is a ranking measure, not a probability.

The English invitation reached Emma unchanged. Emma accepted with the specified English reply; Daniel saw her identity and response. Acceptance added exactly one member and granted project access. The project changed to **ACTIVE** while retaining its completed analysis. Removing Emma revoked that project access while preserving her account. Both accounts deleted their own rehearsal notifications. The runner deleted only its disposable project **15** with HTTP 204 and verified HTTP 404 afterward.

No rehearsal chat messages were sent to the presentation pair, so the first private conversation remains available for the professor's live demonstration. Actual persisted message delivery, replies, read receipts, and WebSocket fallback were verified separately in the [WebSocket report](../qa/WEBSOCKET_REPORT.md). The new bounded WebSocket load run also verified 111/111 frame deliveries.

The final read-only postflight confirmed both presentation accounts have **zero projects, zero notifications, zero conversation threads, and zero unread messages**, with profile analysis completed. Both English names are searchable. Existing projects **1 and 2** and all **7 researcher profiles** remain present; rehearsal project 15 is absent. Health returned HTTP 200 on the same revision, and realtime delivery was enabled.

Private evidence: `/workspace/.academy/english-demo-profile-report.json`, `english-presentation-rehearsal/report.json`, `english-demo-postflight.json`, and four screenshots in the rehearsal directory. Credentials are in `/workspace/.academy/SUNUM_HESAPLARI.md`, outside Git. Keep that file closed during screen sharing.

Current bounded infrastructure measurements are documented separately in [CURRENT_PERFORMANCE_REPORT.md](../qa/CURRENT_PERFORMANCE_REPORT.md).
