import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import axios, { AxiosError } from 'axios';

const values = new Map();
globalThis.localStorage = { getItem: key => values.get(key) ?? null, setItem: (key,value) => values.set(key,value), removeItem: key => values.delete(key) };
globalThis.window = { location: { pathname: '/dashboard', href: '', origin: 'http://localhost:5173' } };
const { api, getAll, resolveApiBaseURL } = await import('../src/lib/api.ts');
const { normalizeSkills } = await import('../src/lib/skills.ts');
const ok = (config, data) => ({ status: 200, statusText: 'OK', headers: {}, config, data });
const expired = config => { throw new AxiosError('Expired', 'ERR_BAD_REQUEST', config, {}, {status:401, data:{}, headers:{}, config, statusText:'Unauthorized'}); };
beforeEach(() => { values.clear(); window.location.href = ''; window.location.pathname = '/dashboard'; });

test('configured API origins and full API roots both target one API prefix', () => {
  assert.equal(resolveApiBaseURL(' https://backend.example/ '),'https://backend.example/api');
  assert.equal(resolveApiBaseURL('https://backend.example/api/'),'https://backend.example/api');
  assert.equal(resolveApiBaseURL('/api/'),'/api');
  assert.equal(resolveApiBaseURL(''),'/backend/api');
});

test('simultaneous expired requests refresh once and preserve the session', async () => {
  values.set('accessToken','expired-test-token'); values.set('refreshToken','test-refresh');
  let refreshes = 0;
  axios.defaults.adapter = async config => { refreshes++; await new Promise(resolve => setTimeout(resolve,5)); return ok(config,{access:'new-test-token'}); };
  api.defaults.adapter = async config => config.headers.Authorization === 'Bearer new-test-token' ? ok(config,{allowed:true}) : expired(config);
  const responses = await Promise.all([api.get('/projects/'),api.get('/researchers/me/')]);
  assert.equal(refreshes,1); assert.ok(responses.every(r => r.data.allowed));
  assert.equal(values.get('accessToken'),'new-test-token'); assert.equal(window.location.href,'');
});

test('expired refresh clears credentials and returns to login', async () => {
  values.set('accessToken','expired'); values.set('refreshToken','expired-refresh');
  axios.defaults.adapter = async config => expired(config);
  api.defaults.adapter = async config => expired(config);
  await assert.rejects(api.get('/projects/'));
  assert.equal(values.size,0); assert.equal(window.location.href,'/login');
});

test('incorrect login does not attempt refresh or loop', async () => {
  let refreshes = 0;
  axios.defaults.adapter = async config => { refreshes++; return ok(config,{}); };
  api.defaults.adapter = async config => expired(config);
  window.location.pathname='/login';
  await assert.rejects(api.post('/token/',{username:'example',password:'incorrect-test-password'}));
  assert.equal(refreshes,0); assert.equal(window.location.href,'');
});

test('reference selectors load later pages through the configured API', async () => {
  const urls=[];
  api.defaults.adapter=async config => {
    urls.push(config.url);
    return ok(config,config.url.includes('page=2') ? {results:[{name:'Last department'}],next:null} : {results:[{name:'First department'}],next:'https://unrelated.invalid/api/departments/?page=2'});
  };
  assert.deepEqual(await getAll('/departments/'),[{name:'First department'},{name:'Last department'}]);
  assert.deepEqual(urls,['/departments/','/departments/?page=2']);
});

test('public department pages load without stale credentials and retain request limits', async () => {
  values.set('accessToken','expired-token'); values.set('refreshToken','old-refresh');
  const controller = new AbortController();
  const urls=[];
  api.defaults.adapter=async config => {
    assert.equal(config.headers.Authorization,undefined);
    assert.equal(config.timeout,90000);
    assert.equal(config.signal,controller.signal);
    urls.push(config.url);
    return ok(config,config.url.includes('page=2') ? {results:[{name:'Environmental Science'}],next:null} : {results:[{name:'Robotics'}],next:'https://example.invalid/api/departments/?page=2'});
  };
  assert.equal((await getAll('/departments/',{signal:controller.signal,timeout:90000})).length,2);
  assert.equal(urls.length,2);
  assert.equal(values.get('accessToken'),'expired-token');
});

test('department failures do not refresh credentials or redirect the registration page', async () => {
  values.set('accessToken','expired-token'); values.set('refreshToken','old-refresh');
  window.location.pathname='/register';
  let refreshes=0;
  axios.defaults.adapter=async config => {refreshes++;return ok(config,{access:'new-token'});};
  api.defaults.adapter=async config => expired(config);
  await assert.rejects(getAll('/departments/'));
  assert.equal(refreshes,0);
  assert.equal(window.location.href,'');
  assert.equal(values.size,2);
});

test('public signup does not inherit a stale access token while department edits stay authenticated', async () => {
  values.set('accessToken','admin-token');
  api.defaults.adapter=async config => {
    assert.equal(config.headers.Authorization,config.method==='patch' ? 'Bearer admin-token' : undefined);
    return ok(config,{});
  };
  await api.post('/researchers/onboard/',{},{headers:{Authorization:'Bearer stale-token'}});
  await api.patch('/departments/1/',{name:'Updated department'});
});

test('a missing API route returning SPA HTML cannot masquerade as an empty department list', async () => {
  api.defaults.adapter=async config => ok(config,'<!doctype html><html></html>');
  await assert.rejects(getAll('/departments/'),/invalid list/);
});

test('canceled department requests never proceed to the transport adapter', async () => {
  const controller=new AbortController(); controller.abort();
  let requests=0;
  api.defaults.adapter=async config => {requests++;return ok(config,[]);};
  await assert.rejects(getAll('/departments/',{signal:controller.signal}),error => error.code==='ERR_CANCELED');
  assert.equal(requests,0);
});

test('legacy debug strings and invalid scores never become radar values', () => {
  assert.deepEqual(normalizeSkills({Python:90,DEBUG_RAW:'timeout',Invalid:NaN,TooHigh:101}),{Python:90});
  assert.deepEqual(normalizeSkills([{Rust:80}]),{Rust:80});
});
