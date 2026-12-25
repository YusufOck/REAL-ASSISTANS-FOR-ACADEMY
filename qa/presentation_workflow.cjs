/* Two-account presentation rehearsal. Credentials stay in an external private file.
 * Usage: node qa/presentation_workflow.cjs accounts.json scenario.json output-dir --allow-live-writes
 * Creates one disposable project and deletes only its notifications and project.
 */
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

(async () => {
  const [accountsFile, scenarioFile, output, authorization] = process.argv.slice(2);
  assert.equal(authorization, '--allow-live-writes');
  const accounts = JSON.parse(fs.readFileSync(accountsFile)).accounts;
  const scenario = JSON.parse(fs.readFileSync(scenarioFile));
  const ui = 'https://www.reserchos.com.tr';
  const api = 'https://real-assistans-for-academy.onrender.com/api';
  const report = {started_at: new Date().toISOString(), ui, checks: [], cleanup: [], project_id: null};
  fs.mkdirSync(output, {recursive: true, mode: 0o700});
  const save = () => fs.writeFileSync(path.join(output, 'report.json'), JSON.stringify(report, null, 2), {mode: 0o600});
  const pass = name => { report.checks.push(name); save(); console.log('PASS ' + name); };
  let proxy;
  if (process.env.HTTPS_PROXY || process.env.https_proxy) {
    const p = new URL(process.env.HTTPS_PROXY || process.env.https_proxy);
    proxy = {server: p.origin};
    if (p.username) proxy.username = decodeURIComponent(p.username);
    if (p.password) proxy.password = decodeURIComponent(p.password);
  }
  const browser = await chromium.launch({executablePath: '/usr/bin/chromium', headless: true, args: ['--disable-dev-shm-usage'], ...(proxy ? {proxy} : {})});
  const actors = [];
  let projectId;
  async function login(account, viewport) {
    const context = await browser.newContext({viewport});
    const page = await context.newPage();
    page.setDefaultTimeout(45000);
    await page.goto(ui + '/login', {waitUntil: 'domcontentloaded', timeout: 90000});
    await page.locator('input[type=email]').fill(account.email);
    await page.locator('input[type=password]').fill(account.password);
    await page.locator('button[type=submit]').click();
    await page.waitForURL('**/dashboard', {timeout: 100000});
    await page.getByText('Expertise Radar', {exact: true}).waitFor();
    const actor = {context, page};
    actors.push(actor);
    return actor;
  }
  async function call(actor, method, endpoint, data) {
    const token = await actor.page.evaluate(() => localStorage.getItem('accessToken'));
    const r = await actor.context.request.fetch(api + endpoint, {method, headers: {Authorization: 'Bearer ' + token}, ...(data === undefined ? {} : {data}), timeout: 100000});
    let body; try { body = await r.json(); } catch { body = null; }
    return {status: r.status(), data: body};
  }
  async function notes(actor) {
    const response = await call(actor, 'GET', '/researchers/me/');
    assert.equal(response.status, 200);
    return response.data.notifications.filter(n => n.project_id === projectId);
  }
  try {
    const health = await browser.newContext();
    const h = await health.request.get(api.replace('/api', '') + '/health/');
    assert.equal(h.status(), 200);
    report.revision = h.headers()['x-researchos-revision'];
    await health.close();
    const lead = await login(accounts[0], {width: 1440, height: 1000});
    const member = await login(accounts[1], {width: 1366, height: 900});
    const leadMe = (await call(lead, 'GET', '/researchers/me/')).data;
    const memberMe = (await call(member, 'GET', '/researchers/me/')).data;
    report.actors = [leadMe, memberMe].map(m => ({researcher_id: m.researcher_id, name: m.full_name, analysis_status: m.analysis_status}));
    assert.equal(leadMe.analysis_status, 'completed');
    assert.equal(memberMe.analysis_status, 'completed');
    pass('Both accounts sign in through the real domain; profile AI analysis is completed');
    await lead.page.goto(ui + '/users');
    await lead.page.getByPlaceholder('Filter by name...').fill(memberMe.full_name);
    await lead.page.getByText(memberMe.full_name, {exact: true}).first().waitFor();
    pass('Researcher directory finds the second account');
    if (scenario.verify_empty_chat) {
      await lead.page.goto(ui + '/researcher/' + memberMe.researcher_id);
      await lead.page.getByRole('button', {name: 'Message', exact: true}).click();
      await lead.page.waitForURL('**/messages?peer=*');
      await lead.page.getByLabel('Connection status').filter({hasText: 'Live'}).waitFor();
      await lead.page.getByRole('log', {name: 'Message history'}).getByText('No messages yet. Start the conversation.', {exact: true}).waitFor();
      await lead.page.getByRole('link', {name: memberMe.full_name, exact: true}).waitFor();
      await lead.page.screenshot({path: path.join(output, '00-english-chat-ready.png'), fullPage: true});
      pass('English candidate profile opens an empty live private conversation without sending rehearsal messages');
    }
    await lead.page.goto(ui + '/projects');
    await lead.page.getByRole('button', {name: /START NEW PROJECT/}).click();
    await lead.page.getByPlaceholder('Project Name (e.g., Quantum AI Lab)').fill(scenario.title);
    await lead.page.getByPlaceholder('Project Topic (Summary)...').fill(scenario.summary);
    await lead.page.getByPlaceholder('Technical Requirements (AI analysis source)...').fill(scenario.requirements);
    await lead.page.getByPlaceholder('Estimated Budget ($)').fill(scenario.budget || '');
    const created = lead.page.waitForResponse(r => new URL(r.url()).pathname === '/api/projects/' && r.request().method() === 'POST');
    await lead.page.getByRole('button', {name: /START OPERATION/}).click();
    const response = await created;
    assert.equal(response.status(), 201);
    projectId = (await response.json()).project_id;
    report.project_id = projectId; save();
    pass('Lead creates the scenario project through the UI');
    const aiStart = Date.now();
    report.analysis_observations = [];
    let project;
    while (Date.now() - aiStart < 180000) {
      const current = await call(lead, 'GET', `/projects/${projectId}/`);
      assert.equal(current.status, 200);
      project = current.data;
      report.analysis_observations.push({status: project.analysis_status, dimensions: (project.embedding || []).length, model: project.embedding_model});
      save();
      // The job can commit between loading a project and serializing its job status.
      // Verify persisted output in a fresh read, rather than assuming one field proves readiness.
      if (project.analysis_status === 'failed' || (project.analysis_status === 'completed' && project.embedding?.length === 768 && project.embedding_model === 'gemini-embedding-001')) break;
      await new Promise(resolve => setTimeout(resolve, 4000));
    }
    report.project_analysis_seconds = Math.round((Date.now() - aiStart) / 100) / 10;
    assert.equal(project.analysis_status, 'completed', 'Real AI job must complete');
    assert.equal(project.embedding.length, 768);
    assert.equal(project.embedding_model, 'gemini-embedding-001');
    pass('Real project AI analysis completes and stores its 768-dimensional embedding');
    const suggestions = await call(lead, 'GET', `/projects/${projectId}/suggestions/`);
    assert.equal(suggestions.status, 200);
    const match = suggestions.data.find(s => s.researcher_id === memberMe.researcher_id);
    assert.ok(match, 'The intended second account must actually appear in the AI recommendations');
    report.expected_candidate = {researcher_id: match.researcher_id, name: match.full_name, score: match.score, rank: suggestions.data.indexOf(match) + 1};
    await lead.page.reload();
    await lead.page.getByRole('heading', {name: scenario.title, exact: true}).click();
    await lead.page.getByRole('button', {name: /ADD PARTICIPANT/}).click();
    await lead.page.getByRole('heading', {name: 'Project AI Matching', exact: true}).waitFor();
    const candidate = lead.page.getByText(memberMe.full_name, {exact: true}).locator('..').locator('..');
    await candidate.getByTitle('View Profile', {exact: true}).waitFor();
    await lead.page.screenshot({path: path.join(output, '01-ai-recommendation.png'), fullPage: true});
    await candidate.getByTitle('View Profile', {exact: true}).click();
    await lead.page.waitForURL('**/researcher/' + memberMe.researcher_id);
    await lead.page.getByRole('button', {name: 'Invite Peer', exact: true}).waitFor();
    pass('AI panel displays the intended candidate and opens that candidate profile');
    await lead.page.getByRole('button', {name: 'Invite Peer', exact: true}).click();
    await lead.page.getByText(scenario.title, {exact: true}).click();
    await lead.page.getByPlaceholder('Write a message to synchronize research objectives...').fill(scenario.invitation);
    const sent = lead.page.waitForResponse(r => new URL(r.url()).pathname.endsWith('/send-request/'));
    await lead.page.getByRole('button', {name: /Launch Operation/i}).click();
    assert.equal((await sent).status(), 201);
    const pending = (await notes(member)).find(n => n.status === 'pending');
    assert.equal(pending.request_message, scenario.invitation);
    report.request_id = pending.request_id; save();
    pass('Typed invitation reaches the second account unchanged');
    await member.page.reload();
    await member.page.getByRole('button', {name: 'View notifications'}).click();
    await member.page.getByText(scenario.title, {exact: false}).last().click();
    await member.page.getByRole('heading', {name: 'Researcher Review', exact: true}).waitFor();
    await member.page.getByText(scenario.invitation, {exact: false}).waitFor();
    await member.page.getByPlaceholder('Message to the researcher...').fill(scenario.reply);
    const accepted = member.page.waitForResponse(r => new URL(r.url()).pathname.endsWith('/respond-request/'));
    await member.page.getByRole('button', {name: 'ACCEPT', exact: true}).click();
    assert.equal((await accepted).status(), 200);
    pass('Second account reads the invitation and accepts with a typed reply');
    await lead.page.goto(ui + '/dashboard');
    await lead.page.getByRole('button', {name: 'View notifications'}).click();
    await lead.page.getByText(scenario.title, {exact: false}).last().click();
    await lead.page.getByRole('heading', {name: 'Request Summary', exact: true}).waitFor();
    await lead.page.getByText('Response Message', {exact: true}).waitFor();
    await lead.page.getByText(scenario.reply, {exact: false}).waitFor();
    await lead.page.screenshot({path: path.join(output, '02-acceptance-message.png'), fullPage: true});
    const answer = (await notes(lead)).find(n => n.request_id === pending.request_id);
    assert.equal(answer.response_message, scenario.reply);
    assert.equal(answer.sender_name, memberMe.full_name);
    pass('Lead sees the acceptance reply and correct responding person');
    await lead.page.goto(ui + '/projects');
    await lead.page.getByRole('heading', {name: scenario.title, exact: true}).click();
    await lead.page.getByRole('button', {name: 'Remove ' + memberMe.full_name, exact: true}).waitFor();
    let crew = await call(lead, 'GET', `/projects/${projectId}/researchers/`);
    assert.equal(crew.data.filter(m => m.researcher_id === memberMe.researcher_id).length, 1);
    assert.equal((await call(member, 'GET', `/projects/${projectId}/`)).status, 200);
    await lead.page.screenshot({path: path.join(output, '03-team-membership.png'), fullPage: true});
    pass('Acceptance adds exactly one member and grants that member project access');
    const phaseChange = lead.page.waitForResponse(r => r.request().method() === 'PATCH' && new URL(r.url()).pathname === `/api/projects/${projectId}/`);
    await lead.page.getByRole('button', {name: 'ACTIVE', exact: true}).click();
    assert.equal((await phaseChange).status(), 200);
    const updated = await call(lead, 'GET', `/projects/${projectId}/`);
    assert.equal(updated.data.phase, 'ACTIVE');
    assert.equal(updated.data.embedding.length, 768);
    pass('Project can become ACTIVE while preserving the completed AI output');
    const removed = lead.page.waitForResponse(r => r.request().method() === 'DELETE' && new URL(r.url()).pathname.endsWith('/researchers/'));
    await lead.page.getByRole('button', {name: 'Remove ' + memberMe.full_name, exact: true}).click();
    assert.equal((await removed).status(), 204);
    assert.equal((await call(member, 'GET', `/projects/${projectId}/`)).status, 404);
    assert.equal((await call(lead, 'GET', `/researchers/${memberMe.researcher_id}/`)).status, 200);
    pass('Lead removes the member; project access ends and the user account is preserved');
    for (const actor of [lead, member]) {
      for (const note of await notes(actor)) {
        assert.equal((await call(actor, 'DELETE', `/notifications/${note.notification_id}/`)).status, 204);
      }
    }
    pass('Both accounts can delete their own rehearsal notifications');
    report.success = true;
  } catch (error) {
    report.success = false; report.failure = error.message;
    console.error(error.message);
    for (const [i, actor] of actors.entries()) {
      try { await actor.page.screenshot({path: path.join(output, `failure-${i}.png`), fullPage: true}); } catch {}
    }
  } finally {
    if (projectId) {
      for (const actor of actors) {
        try {
          for (const note of await notes(actor)) {
            const r = await call(actor, 'DELETE', `/notifications/${note.notification_id}/`);
            report.cleanup.push({kind: 'notification', id: note.notification_id, status: r.status});
          }
        } catch { report.cleanup.push({kind: 'notifications', status: 'failed'}); }
      }
      try {
        const r = await call(actors[0], 'DELETE', `/projects/${projectId}/`);
        report.cleanup.push({kind: 'project', id: projectId, status: r.status});
        const verify = await call(actors[0], 'GET', `/projects/${projectId}/`);
        assert.equal(verify.status, 404);
      } catch { report.cleanup.push({kind: 'project verification', status: 'failed'}); }
    }
    if (report.cleanup.some(r => ![204, 404].includes(r.status))) report.success = false;
    report.finished_at = new Date().toISOString(); save();
    await browser.close();
    console.log(JSON.stringify({success: report.success, checks: report.checks.length, report: path.join(output, 'report.json')}));
  }
  if (!report.success) process.exitCode = 1;
})().catch(error => { console.error(error.message); process.exitCode = 1; });
