import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import axios, { AxiosError } from 'axios';

const values = new Map();
globalThis.localStorage = { getItem: key => values.get(key) ?? null, setItem: (key,value) => values.set(key,value), removeItem: key => values.delete(key) };
globalThis.window = { location: { pathname: '/dashboard', href: '', origin: 'http://localhost:5173' } };
const { api, getAll } = await import('../src/lib/api.ts');
const { normalizeSkills } = await import('../src/lib/skills.ts');
const ok = (config, data) => ({ status: 200, statusText: 'OK', headers: {}, config, data });
const expired = config => { throw new AxiosError('Expired', 'ERR_BAD_REQUEST', config, {}, {status:401, data:{}, headers:{}, config, statusText:'Unauthorized'}); };
beforeEach(() => { values.clear(); window.location.href = ''; window.location.pathname = '/dashboard'; });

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

test('legacy debug strings and invalid scores never become radar values', () => {
  assert.deepEqual(normalizeSkills({Python:90,DEBUG_RAW:'timeout',Invalid:NaN,TooHigh:101}),{Python:90});
  assert.deepEqual(normalizeSkills([{Rust:80}]),{Rust:80});
});
