# ResearchOS — Live Presentation Guide

Website: **https://www.reserchos.com.tr**

**Goal:** create a research project, discover a suitable researcher, discuss the work, send an invitation, and form a team after acceptance. The example is a **Smart Greenhouse** research project. This demonstration covers collaboration management; it does not claim that greenhouse hardware or a trained irrigation model has been deployed.

## Before the presentation

- Open **Demo Daniel Miller** in a normal browser window and **Demo Emma Carter** in an incognito window. Two ordinary tabs share the same login session.
- Login details are in the private file **`/workspace/.academy/SUNUM_HESAPLARI.md`**. Keep this file closed while sharing your screen. Existing email addresses and passwords are unchanged; display names and profile content are in English.
- Reload the website once to load the latest version. On the Messages page, **Live** confirms that the WebSocket connection is ready. Initial connection may take a few seconds.
- Both profiles have genuine AI-generated skills and embeddings. Start with empty project, invitation, and conversation lists.
- Sign in a few minutes early. The free Render service may take longer to answer after a period of inactivity.

## Five-minute presentation preparation

1. Open https://real-assistans-for-academy.onrender.com/health/ once and wait for `status: ok`. This wakes an idle service; it is not a guarantee of database or AI availability.
2. Sign in to Daniel and Emma in separate browser sessions. Open both dashboards and confirm their skills and **AI Index Ready** status. Keep both windows open.
3. Keep the English project and message text below ready to copy. Avoid changing biographies immediately before the presentation: profile analysis makes separate AI requests and can take longer than project matching.
4. Open Daniel's Projects and Users pages once. Check that the directory finds Emma. Do not create the presentation project until the live demonstration.
5. After creating the project, open **ADD PARTICIPANT (AI)** and keep the panel open. While it says **Analyzing project requirements**, explain the research question. Matches appear automatically when the real job finishes; no repeated clicking or manual reload is needed.

An external AI provider or sleeping free service can still respond slowly. If an analysis fails, show the error honestly and continue with the already prepared profiles and messaging. Recorded rehearsal screenshots can be shown as recorded evidence, not described as a live result.

Live timing checks observed **8–13 seconds from creating a project to seeing genuine AI recommendations**, and about **2.5 seconds to open recommendations for an already analyzed project**. Explain the research question during that short analysis interval. If the presentation must have no live analysis wait, create the project a few minutes beforehand and clearly introduce it as a prepared example. Do not claim that a prepared result was generated live. Full measurements are in [DEMO_LATENCY_REPORT.md](../qa/DEMO_LATENCY_REPORT.md).

## 1. Introduce the problem — 30 seconds

“Researchers need to find collaborators whose skills match a project and manage the invitation process. I will describe a project, inspect an AI-recommended researcher, discuss the research, and build a team after the invitation is accepted.”

## 2. Show the profiles — 1 minute

In Daniel's window, open **Settings / Profile**: https://www.reserchos.com.tr/profile . Show his biography and **AI Index Ready** status.

Open **Users**: https://www.reserchos.com.tr/users . Search for **Demo Emma Carter**, open her profile, and show her skills.

“Daniel coordinates research design and sensor integration. Emma specializes in Python, Pandas, machine learning, and sensor data analysis. The system analyzes biographies to extract skills and compare research interests.”

## 3. Demonstrate private messaging — 1 minute

On Emma's profile in Daniel's window, click **Message**. Send:

```text
Hi Emma, I would like to discuss a smart greenhouse research project with you.
```

In Emma's window, open **Messages**, select Daniel's conversation, and reply:

```text
Hi Daniel, I can contribute sensor data analysis and irrigation prediction modeling.
```

Show the reply arriving in Daniel's open conversation without reloading. Show **Read** after Emma opens the message. Explain that this conversation works independently of projects and invitations.

## 4. Create the project — 1 minute

In Daniel's window, open https://www.reserchos.com.tr/projects and click **START NEW PROJECT**.

**Project Name:**

```text
Smart Greenhouse - Water Savings and Irrigation Prediction
```

**Project Topic / Summary:**

```text
An academic research project that uses greenhouse soil moisture and temperature sensor data to predict irrigation needs. The goal is to evaluate measurable water savings through a reproducible data analysis workflow.
```

**Technical Requirements:**

```text
Python, Machine Learning, Pandas, Sensor Data Analysis, Environmental Monitoring, IoT. Analyze greenhouse soil moisture and temperature sensor data using Pandas, train a machine learning model to predict irrigation needs, and evaluate water savings with a reproducible Python pipeline.
```

**Estimated Budget ($):** `1500`

Click **START OPERATION**, then open the project card.

## 5. Show the AI recommendation — 1 minute

Click **ADD PARTICIPANT (AI)** to open **Project AI Matching**.

If the project analysis is still pending, leave the panel open. It shows **Analyzing project requirements** and automatically displays the recommendations when ready. The analysis runs through the real AI service. If it takes longer than a minute, show the profiles while waiting; do not describe an unsuccessful analysis as successful.

Show **Demo Emma Carter** and her calculated match score. The score is a ranking measure, not a probability of success. Click the **View Profile** icon on Emma's row.

“The recommendation is specific to this project's requirements. I can inspect the researcher's profile before deciding whether to invite them.”

## 6. Send the invitation — 1 minute

On Emma's profile, click **Invite Peer**. Select the Smart Greenhouse project and enter:

```text
Hi Emma, your Python and machine learning experience matches our Smart Greenhouse project. Would you join the team to analyze sensor data and develop an irrigation prediction model?
```

Click **Launch Operation**.

## 7. Accept as Emma — 1 minute

Switch to Emma's window and open https://www.reserchos.com.tr/dashboard . Open the notification bell and select the Smart Greenhouse invitation. Notifications arrive through the live connection without manually reloading the page.

In **Researcher Review**, show Daniel's invitation. Enter:

```text
Hi Daniel, I accept your invitation. I can take responsibility for cleaning the sensor data with Python and Pandas and developing the irrigation prediction model.
```

Click **ACCEPT**. Open Emma's Projects page to show that she now has access to the project.

## 8. Show the result as Daniel — 1 minute

Return to Daniel's dashboard. Open the acceptance notification. In **Request Summary → Response Message**, show Emma's reply.

Open **Projects → Smart Greenhouse** and show Emma in the team. Click **ACTIVE** to change the project phase.

“Acceptance creates the membership and grants project access. The project lead can manage the team and the project phase.”

## 9. Optional checks — 1 minute

- **Remove a member:** in Daniel's project details, remove Emma. Refresh Emma's Projects page and show that access has ended. Her researcher account and profile still exist. Leave this until the end because it removes the team you just demonstrated.
- **Delete a notification:** use the notification row's delete button. Only that account's notification is removed.
- **Find the researcher again:** show that removing someone from a project does not delete their account.

## Optional registration demonstration

The prepared accounts were created and tested through the real registration UI. To demonstrate another registration, use an unused email at https://www.reserchos.com.tr/register . Enter a name, select **Demo Robotics**, set and confirm a password, and click **SEAL & ONBOARD**.

After signing in, use **Settings / Profile** to save an English professional title and research biography with **Seal & Sync Profile**. Wait for genuine AI analysis before expecting that account to appear in AI recommendations. Biography examples are in [sunum-senaryosu.json](sunum-senaryosu.json). For the shortest presentation, use the two prepared accounts.

## Technical explanation

Gemini extracts skills from biographies and generates text embeddings. Project ranking combines **semantic similarity (50%), required-skill overlap (40%), and shared department (10%)**. The project lead and existing members are excluded from project recommendations.

Messages are persisted through the authenticated HTTP API. After the database transaction commits, Django Channels and a shared Redis layer deliver the event through WebSocket to the relevant users. The recipient's acceptance creates project membership. Removing membership closes access to that project's private data.

Daniel and Emma are fictional presentation researchers. Their AI analyses and the messages, requests, and memberships created during the presentation are real application results.

## Scope and practical limits

- **Live** indicates WebSocket delivery. Network and database latency still apply; a previous live acceptance run measured about 2.3 seconds from clicking Send to receipt.
- If WebSocket disconnects, HTTP checks resume at approximately 5 seconds for messages and 8 seconds for notifications. A 60-second reconciliation remains active while connected. Hidden or offline tabs reconnect when active again.
- Browser-closed push notifications, attachments, and group chat are outside this demo.
- AI analysis depends on the external provider. The department catalog currently contains two demo departments.
- Repeat the workflow with a new project title such as `Smart Greenhouse - Presentation 2`; do not reset user accounts or unrelated projects.

English demo verification: [ENGLISH_DEMO_VERIFICATION.md](ENGLISH_DEMO_VERIFICATION.md). Current load measurements: [CURRENT_PERFORMANCE_REPORT.md](../qa/CURRENT_PERFORMANCE_REPORT.md). Earlier test history remains in [DEMO_TEST_SONUCU.md](DEMO_TEST_SONUCU.md).
