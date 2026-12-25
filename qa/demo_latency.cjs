/* Bounded real-domain UX timing. One disposable AI project, no account edits.
 * Usage: node qa/demo_latency.cjs private-accounts.json private-output-dir --allow-live-writes
 * Timings include this browser's network path; no forced Render sleep or CPU throttling.
 */
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

(async () => {
  const [accountsFile, output, authorization] = process.argv.slice(2);
  assert.equal(authorization, '--allow-live-writes');
  const account = JSON.parse(fs.readFileSync(accountsFile)).accounts.find(a => a.email === 'demo.lead@researchos.example');
  assert.ok(account, 'Only the controlled legacy lead account may create the timing project');
  const scenario = JSON.parse(fs.readFileSync(path.join(__dirname, '../demo/sunum-senaryosu.json')));
  const ui = 'https://www.reserchos.com.tr';
  const api = 'https://real-assistans-for-academy.onrender.com/api';
  const report = {started_at: new Date().toISOString(), ui, timings: {}, api_requests: [], page_errors: [], cleanup: [], success: false};
  fs.mkdirSync(output, {recursive: true, mode: 0o700});
  const save = () => fs.writeFileSync(path.join(output, 'report.json'), JSON.stringify(report, null, 2), {mode: 0o600});
  const seconds = start => Math.round((performance.now() - start) / 10) / 100;
  let proxy;
  if (process.env.HTTPS_PROXY || process.env.https_proxy) {
    const p = new URL(process.env.HTTPS_PROXY || process.env.https_proxy);
    proxy = {server: p.origin};
    if (p.username) proxy.username = decodeURIComponent(p.username);
    if (p.password) proxy.password = decodeURIComponent(p.password);
  }
  const browser = await chromium.launch({executablePath: '/usr/bin/chromium', headless: true, args: ['--disable-dev-shm-usage'], ...(proxy ? {proxy} : {})});
  const context = await browser.newContext({viewport: {width: 1440, height: 1000}});
  const page = await context.newPage();
  page.setDefaultTimeout(45000);
  const requestStarts = new WeakMap();
  let stage = 'first_registration_load';
  page.on('pageerror', error => report.page_errors.push(error.message));
  page.on('request', request => requestStarts.set(request, performance.now()));
  page.on('requestfinished', async request => {
    if (!request.url().startsWith(api)) return;
    const response = await request.response();
    report.api_requests.push({stage, method: request.method(), path: new URL(request.url()).pathname, status: response.status(), seconds: seconds(requestStarts.get(request))});
  });
  async function call(method, endpoint, data) {
    const token = await page.evaluate(() => localStorage.getItem('accessToken'));
    return context.request.fetch(api + endpoint, {method, headers: {Authorization: 'Bearer ' + token}, ...(data ? {data} : {}), timeout: 60000});
  }
  let projectId;
  try {
    let start = performance.now();
    await page.goto(ui + '/register', {waitUntil: 'domcontentloaded', timeout: 90000});
    await page.locator('input[type=email]').waitFor();
    report.timings.fresh_browser_registration_form_seconds = seconds(start);
    await page.waitForFunction(() => document.querySelectorAll('select option').length > 1, null, {timeout: 90000});
    report.timings.fresh_browser_departments_ready_seconds = seconds(start);
    report.first_navigation = await page.evaluate(() => {
      const nav = performance.getEntriesByType('navigation')[0];
      return {document_ttfb_ms: Math.round(nav.responseStart - nav.requestStart), dom_content_loaded_ms: Math.round(nav.domContentLoadedEventEnd), first_contentful_paint_ms: Math.round(performance.getEntriesByName('first-contentful-paint')[0]?.startTime || 0)};
    });
    report.frontend_entry = await page.locator('script[type=module]').first().getAttribute('src');
    save();
    stage = 'login';
    await page.goto(ui + '/login', {waitUntil: 'domcontentloaded'});
    await page.locator('input[type=email]').fill(account.email);
    await page.locator('input[type=password]').fill(account.password);
    start = performance.now();
    await page.locator('button[type=submit]').click();
    await page.waitForURL('**/dashboard', {timeout: 90000});
    report.timings.login_click_to_dashboard_route_seconds = seconds(start);
    await page.getByText('Expertise Radar', {exact: true}).waitFor();
    report.timings.login_click_to_dashboard_data_seconds = seconds(start);
    const health = await context.request.get(api.replace('/api', '') + '/health/');
    assert.equal(health.status(), 200);
    report.revision = health.headers()['x-researchos-revision'];
    stage = 'directory';
    start = performance.now();
    const directoryResponse = page.waitForResponse(r => r.request().method() === 'GET' && new URL(r.url()).pathname === '/api/researchers/');
    await page.getByRole('link', {name: 'Users', exact: true}).click();
    await page.waitForURL('**/users');
    assert.equal((await directoryResponse).status(), 200);
    await page.getByRole('heading', {name: 'System Directory'}).waitFor();
    await page.getByRole('table').getByText('Demo Emma Carter', {exact: true}).waitFor();
    report.timings.directory_click_to_rows_seconds = seconds(start);
    stage = 'projects';
    start = performance.now();
    const projectsResponse = page.waitForResponse(r => r.request().method() === 'GET' && new URL(r.url()).pathname === '/api/projects/');
    await page.getByRole('link', {name: 'Project', exact: true}).click();
    await page.waitForURL('**/projects');
    assert.equal((await projectsResponse).status(), 200);
    await page.getByText('No operation detected in this sector.', {exact: true}).or(page.locator('h3').first()).waitFor();
    report.timings.projects_click_to_data_seconds = seconds(start);
    await page.getByRole('button', {name: /START NEW PROJECT/}).click();
    const title = 'QA Timing - ' + Date.now();
    await page.getByPlaceholder('Project Name (e.g., Quantum AI Lab)').fill(title);
    await page.getByPlaceholder('Project Topic (Summary)...').fill(scenario.summary);
    await page.getByPlaceholder('Technical Requirements (AI analysis source)...').fill(scenario.requirements);
    stage = 'project_create_to_recommendation';
    const created = page.waitForResponse(r => r.request().method() === 'POST' && new URL(r.url()).pathname === '/api/projects/');
    start = performance.now();
    await page.getByRole('button', {name: /START OPERATION/}).click();
    const response = await created;
    assert.equal(response.status(), 201);
    projectId = (await response.json()).project_id;
    report.project_id = projectId;
    report.timings.project_create_http_response_seconds = seconds(start);
    save();
    await page.getByRole('heading', {name: title, exact: true}).waitFor();
    report.timings.project_create_click_to_card_seconds = seconds(start);
    await page.getByRole('heading', {name: title, exact: true}).click();
    await page.getByRole('button', {name: /ADD PARTICIPANT/}).click();
    report.timings.project_create_click_to_matching_panel_seconds = seconds(start);
    await page.getByText('Demo Emma Carter', {exact: true}).waitFor({timeout: 120000});
    report.timings.project_create_click_to_visible_recommendations_seconds = seconds(start);
    await page.screenshot({path: path.join(output, 'recommendations-ready.png'), fullPage: true});
    const projectResponse = await call('GET', `/projects/${projectId}/`);
    assert.equal(projectResponse.status(), 200);
    const project = await projectResponse.json();
    assert.equal(project.analysis_status, 'completed');
    assert.equal(project.embedding.length, 768);
    report.real_ai = {status: project.analysis_status, dimensions: project.embedding.length, model: project.embedding_model};
    await page.getByLabel('Close project recommendations').click();
    start = performance.now();
    await page.getByRole('button', {name: /ADD PARTICIPANT/}).click();
    await page.getByText('Demo Emma Carter', {exact: true}).waitFor();
    report.timings.ready_project_open_to_recommendations_seconds = seconds(start);
    assert.equal(report.page_errors.length, 0);
    report.success = true;
  } catch (error) {
    report.failure = error.message;
    await page.screenshot({path: path.join(output, 'failure.png'), fullPage: true}).catch(() => {});
  } finally {
    stage = 'cleanup';
    if (projectId) {
      const deleted = await call('DELETE', `/projects/${projectId}/`);
      const verify = await call('GET', `/projects/${projectId}/`);
      report.cleanup.push({project_id: projectId, delete_status: deleted.status(), verify_status: verify.status()});
      if (deleted.status() !== 204 || verify.status() !== 404) report.success = false;
    }
    report.finished_at = new Date().toISOString();
    save();
    await browser.close();
  }
  console.log(JSON.stringify({success: report.success, timings: report.timings, failure: report.failure, report: path.join(output, 'report.json')}, null, 2));
  if (!report.success) process.exitCode = 1;
})().catch(error => { console.error(error.message); process.exitCode = 1; });
