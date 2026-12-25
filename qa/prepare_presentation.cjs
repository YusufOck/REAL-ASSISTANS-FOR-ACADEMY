/* Registers two fresh presentation accounts through the real UI, then analyzes their bios.
 * Requires a successful, cleaned first rehearsal. Passwords are generated into a private
 * file BEFORE any live write. A rerun reuses this file and existing accounts safely.
 * node qa/prepare_presentation.cjs rehearsal-report.json scenario.json private-accounts.json private-report.json --allow-live-writes
 */
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

(async () => {
  const [proofFile, scenarioFile, accountsFile, reportFile, authorization] = process.argv.slice(2);
  assert.equal(authorization, '--allow-live-writes');
  const proof = JSON.parse(fs.readFileSync(proofFile));
  assert.equal(proof.success, true, 'The first rehearsal must succeed before creating presentation accounts');
  assert.ok(proof.checks.includes('AI panel displays the intended candidate and opens that candidate profile'));
  assert.ok(proof.cleanup.some(r => r.kind === 'project' && r.status === 204));
  const repo = path.resolve(__dirname, '..');
  for (const file of [accountsFile, reportFile]) {
    const resolved = path.resolve(file);
    assert.ok(!resolved.startsWith(repo + path.sep), 'Private output must be outside the Git repository');
    fs.mkdirSync(path.dirname(resolved), {recursive: true, mode: 0o700});
  }
  const scenario = JSON.parse(fs.readFileSync(scenarioFile));
  assert.equal(scenario.profiles.length, 2);
  let state;
  const save = () => fs.writeFileSync(accountsFile, JSON.stringify(state, null, 2), {mode: 0o600});
  if (fs.existsSync(accountsFile)) {
    state = JSON.parse(fs.readFileSync(accountsFile));
    assert.equal(state.dataset, 'presentation-greenhouse-v1');
  } else {
    const suffix = crypto.randomBytes(3).toString('hex');
    state = {dataset: 'presentation-greenhouse-v1', created_at: new Date().toISOString(), accounts: scenario.profiles.map((profile, i) => ({...profile, email: `demo.${i === 0 ? 'daniel' : 'emma'}.${suffix}@researchos.example`, password: crypto.randomBytes(18).toString('base64url'), role: 'student', is_staff: false}))};
    save();
  }
  const report = {started_at: new Date().toISOString(), checks: [], accounts: []};
  const saveReport = () => fs.writeFileSync(reportFile, JSON.stringify(report, null, 2), {mode: 0o600});
  const pass = name => { report.checks.push(name); saveReport(); console.log('PASS ' + name); };
  let proxy;
  if (process.env.HTTPS_PROXY || process.env.https_proxy) {
    const p = new URL(process.env.HTTPS_PROXY || process.env.https_proxy); proxy = {server: p.origin};
    if (p.username) proxy.username = decodeURIComponent(p.username);
    if (p.password) proxy.password = decodeURIComponent(p.password);
  }
  const ui = 'https://www.reserchos.com.tr';
  const api = 'https://real-assistans-for-academy.onrender.com/api';
  const browser = await chromium.launch({executablePath: '/usr/bin/chromium', headless: true, args: ['--disable-dev-shm-usage'], ...(proxy ? {proxy} : {})});
  try {
    for (const [i, account] of state.accounts.entries()) {
      const context = await browser.newContext({viewport: {width: 1440, height: 1000}});
      const page = await context.newPage(); page.setDefaultTimeout(45000);
      // Check the saved credentials first; covers a previous interrupted registration.
      const login = await context.request.post(api + '/token/', {data: {username: account.email, password: account.password}, timeout: 100000});
      assert.ok([200, 401].includes(login.status()));
      if (login.status() === 401) {
        assert.ok(!account.researcher_id, 'Never replace a previously created account');
        await page.goto(ui + '/register', {waitUntil: 'domcontentloaded', timeout: 90000});
        await page.locator('#department_id option[value="' + account.department_id + '"]').waitFor({state: 'attached'});
        await page.locator('#full_name').fill(account.full_name);
        await page.locator('#email').fill(account.email);
        await page.locator('#department_id').selectOption(String(account.department_id));
        await page.locator('#password').fill(account.password);
        await page.locator('#confirmPassword').fill(account.password);
        const registered = page.waitForResponse(r => r.request().method() === 'POST' && new URL(r.url()).pathname.endsWith('/researchers/onboard/'));
        await page.locator('button[type=submit]').click();
        const r = await registered; assert.equal(r.status(), 201);
        account.researcher_id = (await r.json()).id; save();
        await page.waitForURL('**/login');
        pass(`Account ${i + 1} registers through the public registration UI with a real department`);
      } else {
        pass(`Account ${i + 1} resumes using its saved credentials`);
      }
      await page.goto(ui + '/login', {waitUntil: 'domcontentloaded', timeout: 90000});
      await page.locator('input[type=email]').fill(account.email);
      await page.locator('input[type=password]').fill(account.password);
      await page.locator('button[type=submit]').click();
      await page.waitForURL('**/dashboard', {timeout: 100000});
      const token = await page.evaluate(() => localStorage.getItem('accessToken'));
      async function get(endpoint) {
        const r = await context.request.get(api + endpoint, {headers: {Authorization: 'Bearer ' + token}, timeout: 100000});
        assert.equal(r.status(), 200); return r.json();
      }
      let me = await get('/researchers/me/');
      account.researcher_id = me.researcher_id; save();
      assert.equal(me.full_name, account.full_name);
      if (me.bio !== account.bio || me.title !== account.title) {
        await page.goto(ui + '/profile');
        await page.locator('#title').fill(account.title);
        await page.locator('#bio').fill(account.bio);
        const saved = page.waitForResponse(r => r.request().method() === 'PATCH' && new URL(r.url()).pathname.includes('/researchers/'));
        await page.getByRole('button', {name: /Seal & Sync Profile/i}).click();
        assert.equal((await saved).status(), 200);
        await page.waitForURL('**/dashboard');
      }
      const start = Date.now();
      let detail;
      while (Date.now() - start < 180000) {
        me = await get('/researchers/me/');
        detail = await get(`/researchers/${me.researcher_id}/`);
        if (me.analysis_status === 'failed' || (me.analysis_status === 'completed' && detail.embedding?.length === 768 && detail.embedding_model === 'gemini-embedding-001')) break;
        await new Promise(resolve => setTimeout(resolve, 4000));
      }
      assert.equal(me.analysis_status, 'completed', 'Profile AI must complete');
      assert.equal(detail.embedding.length, 768);
      assert.ok(Object.keys(me.skills || {}).length > 0);
      assert.equal((await get('/projects/')).count, 0);
      assert.equal((await get('/notifications/')).count, 0);
      account.analysis_ready = true; save();
      report.accounts.push({researcher_id: me.researcher_id, name: me.full_name, analysis_status: me.analysis_status, embedding_dimensions: detail.embedding.length, skills: me.skills, projects: 0, notifications: 0});
      pass(`Account ${i + 1} saves its bio through the UI and receives real AI skills and embedding`);
      await page.goto(ui + '/dashboard');
      await page.getByText('Expertise Radar', {exact: true}).waitFor();
      await page.screenshot({path: path.join(path.dirname(reportFile), `presentation-account-${i + 1}.png`), fullPage: true});
      await context.close();
    }
    report.success = true;
  } catch (error) {
    report.success = false; report.failure = error.message; console.error(error.message);
  } finally {
    report.finished_at = new Date().toISOString(); save(); saveReport(); await browser.close();
    console.log(JSON.stringify({success: report.success, checks: report.checks.length, report: reportFile}));
  }
  if (!report.success) process.exitCode = 1;
})().catch(error => { console.error(error.message); process.exitCode = 1; });
