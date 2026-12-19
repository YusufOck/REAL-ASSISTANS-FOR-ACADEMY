import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import axios from 'axios';
import { buildDepartmentCatalog } from '../scripts/build-department-catalog.mjs';

globalThis.localStorage = { getItem: () => null };
globalThis.window = { location: { origin: 'https://frontend.example' } };
const { api } = await import('../src/lib/api.ts');
const { loadRegistrationDepartments } = await import('../src/lib/departments.ts');
const base = 'https://backend.example/api';
const cached = [{ department_id: 1, name: 'Robotics' }];
const fresh = [{ department_id: 2, name: 'Environmental Science' }];
const snapshot = (rows = cached) => ({ schema_version: 1, generated_at: new Date().toISOString(), api_base_url: base, departments: rows });
const ok = (config, data) => ({ status: 200, statusText: 'OK', headers: {}, config, data });
const tick = () => new Promise(resolve => setImmediate(resolve));
function deferred() { let resolve; const promise = new Promise(done => { resolve = done; }); return { promise, resolve }; }
beforeEach(() => { api.defaults.baseURL = base; });

test('database-derived deployment catalog renders before a sleeping backend responds, then live data replaces it', async () => {
  const gate = deferred(), updates = [];
  axios.defaults.adapter = async config => { assert.equal(config.headers.Authorization, undefined); return ok(config, snapshot()); };
  api.defaults.adapter = async config => { await gate.promise; return ok(config, fresh); };
  const task = loadRegistrationDepartments(rows => updates.push(rows));
  await tick();
  assert.deepEqual(updates, [cached]);
  gate.resolve(); await task;
  assert.deepEqual(updates, [cached, fresh]);
});

test('a late deployment catalog cannot overwrite a newer successful API response', async () => {
  const gate = deferred(), updates = [];
  axios.defaults.adapter = async config => { await gate.promise; return ok(config, snapshot()); };
  api.defaults.adapter = async config => ok(config, fresh);
  const task = loadRegistrationDepartments(rows => updates.push(rows));
  await tick(); assert.deepEqual(updates, [fresh]);
  gate.resolve(); await task; assert.deepEqual(updates, [fresh]);
});

test('a backend outage preserves available deployment departments', async () => {
  const updates = [];
  axios.defaults.adapter = async config => ok(config, snapshot());
  api.defaults.adapter = async () => { throw new Error('Backend asleep'); };
  await loadRegistrationDepartments(rows => updates.push(rows));
  assert.deepEqual(updates, [cached]);
});

test('a mismatched source or SPA HTML falls back to the real API without invented departments', async () => {
  for (const data of [{ ...snapshot(), api_base_url: 'https://old.example/api' }, '<html>SPA</html>']) {
    const updates = [];
    axios.defaults.adapter = async config => ok(config, data);
    api.defaults.adapter = async config => ok(config, fresh);
    await loadRegistrationDepartments(rows => updates.push(rows));
    assert.deepEqual(updates, [fresh]);
  }
});

test('both sources failing remains a visible load failure', async () => {
  axios.defaults.adapter = async () => { throw new Error('Catalog missing'); };
  api.defaults.adapter = async () => { throw new Error('Backend unavailable'); };
  await assert.rejects(loadRegistrationDepartments(() => assert.fail('Unexpected departments')), /Backend unavailable/);
});

test('an authoritative empty list replaces old options and canceled visits receive no late updates', async () => {
  const gate = deferred(), updates = [];
  axios.defaults.adapter = async config => ok(config, snapshot());
  api.defaults.adapter = async config => { await gate.promise; return ok(config, []); };
  let task = loadRegistrationDepartments(rows => updates.push(rows));
  await tick(); gate.resolve(); await task;
  assert.deepEqual(updates, [cached, []]);
  const controller = new AbortController(); controller.abort();
  task = loadRegistrationDepartments(() => assert.fail('Canceled visit received data'), { signal: controller.signal });
  await task;
});

test('build catalog follows all public API pages and publishes only IDs and names', async () => {
  const urls = [];
  const catalog = await buildDepartmentCatalog('https://backend.example', async (url, config) => {
    urls.push(url); assert.equal(config.redirect, 'error'); assert.equal(config.headers.Authorization, undefined);
    return { ok: true, json: async () => urls.length === 1
      ? { count: 2, results: [{ ...cached[0], internal: 'not-published' }], next: `${base}/departments/?page=2` }
      : { count: 2, results: fresh, next: null } };
  });
  assert.deepEqual(catalog.departments, [...cached, ...fresh]);
  assert.equal(urls.length, 2);
  assert.equal(catalog.api_base_url, base);
});

test('a failed, incomplete or redirected catalog source must fail the deployment', async () => {
  for (const data of [
    { count: 2, results: cached, next: null },
    { count: 2, results: [...cached, ...cached], next: null },
    { count: 1, results: cached, next: 'https://unrelated.example/api/departments/?page=2' },
    { count: 0, results: [], next: null },
  ]) await assert.rejects(buildDepartmentCatalog('https://backend.example', async () => ({ ok: true, json: async () => data })));
  await assert.rejects(buildDepartmentCatalog('https://backend.example', async () => ({ ok: false, status: 503 })), /HTTP 503/);
});
