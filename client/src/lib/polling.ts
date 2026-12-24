/** One request at a time; stop when hidden/offline and back off during outages. */
export function startPolling(task: (signal: AbortSignal) => Promise<void>, interval = 8000, immediate = true) {
  let stopped = false;
  let running = false;
  let delay = interval;
  let timer: ReturnType<typeof setTimeout>;
  let controller: AbortController | undefined;
  const active = () => document.visibilityState !== 'hidden' && navigator.onLine !== false;
  const schedule = () => { if (!stopped) timer = setTimeout(tick, delay); };
  async function tick() {
    if (stopped || running) return;
    clearTimeout(timer);
    if (!active()) { schedule(); return; }
    running = true;
    controller = new AbortController();
    try { await task(controller.signal); delay = interval; }
    catch { delay = Math.min(60000, delay * 2); }
    finally { running = false; schedule(); }
  }
  const resume = () => { if (active()) { delay = interval; void tick(); } };
  document.addEventListener('visibilitychange', resume);
  window.addEventListener('focus', resume);
  window.addEventListener('online', resume);
  if (immediate) void tick(); else schedule();
  return () => {
    stopped = true; clearTimeout(timer); controller?.abort();
    document.removeEventListener('visibilitychange', resume);
    window.removeEventListener('focus', resume);
    window.removeEventListener('online', resume);
  };
}
