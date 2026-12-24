import { test, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { startPolling } from '../src/lib/polling.ts';

const flush = async () => { for (let i=0;i<6;i++) await Promise.resolve(); };
beforeEach(() => {
  globalThis.document = Object.assign(new EventTarget(), { visibilityState: 'visible' });
  globalThis.window = new EventTarget();
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { onLine: true } });
});
afterEach(t => t.mock.timers.reset());

test('polling never overlaps and cleanup aborts an in-flight request', async t => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  let calls = 0, release, signal;
  const stop = startPolling(async s => { calls++; signal=s; await new Promise(resolve => { release=resolve; }); });
  window.dispatchEvent(new Event('focus'));
  t.mock.timers.tick(50000);
  assert.equal(calls, 1);
  stop(); assert.equal(signal.aborted, true);
  release(); await flush(); t.mock.timers.tick(60000);
  assert.equal(calls, 1);
});

test('hidden and offline tabs make no requests and resume when active', async t => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  document.visibilityState='hidden'; let calls=0;
  const stop=startPolling(async () => { calls++; });
  t.mock.timers.tick(8000); await flush(); assert.equal(calls,0);
  document.visibilityState='visible'; navigator.onLine=false;
  document.dispatchEvent(new Event('visibilitychange')); assert.equal(calls,0);
  navigator.onLine=true; window.dispatchEvent(new Event('online')); await flush();
  assert.equal(calls,1); stop();
});

test('outages back off and a successful request restores the interval', async t => {
  t.mock.timers.enable({ apis: ['setTimeout'] }); let calls=0;
  const stop=startPolling(async () => { calls++; if(calls===1) throw Error('outage'); });
  await flush(); t.mock.timers.tick(8000); await flush(); assert.equal(calls,1);
  t.mock.timers.tick(8000); await flush(); assert.equal(calls,2);
  t.mock.timers.tick(8000); await flush(); assert.equal(calls,3); stop();
});
