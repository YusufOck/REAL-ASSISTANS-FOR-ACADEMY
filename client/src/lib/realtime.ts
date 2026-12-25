export interface LiveEvent {
  type: string;
  message?: { id: number; sender_id: number; recipient_id: number; body: string; client_id: string; created_at: string; read_at: string | null; sender_name: string; recipient_name: string };
  reader_id?: number;
  through_id?: number;
}

export function websocketURL(base: string, origin: string): string {
  const url = new URL(base, origin);
  if (!['https:', 'http:'].includes(url.protocol)) throw new Error('Unsupported realtime origin');
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  url.pathname = '/ws/communications/'; url.search = ''; url.hash = '';
  return url.toString();
}

export function startRealtime(options: {
  url: string;
  token: () => string | null;
  refreshAuth: () => Promise<void>;
  onState: (connected: boolean) => void;
  onEvent: (event: LiveEvent) => void;
  createSocket?: (url: string) => WebSocket;
}) {
  let stopped = false;
  let socket: WebSocket | undefined;
  let timer: ReturnType<typeof setTimeout>;
  let readyTimer: ReturnType<typeof setTimeout>;
  let attempt = 0;
  let refreshing = false;
  const active = () => document.visibilityState !== 'hidden' && navigator.onLine !== false;
  const create = options.createSocket || (url => new WebSocket(url));
  function connect() {
    clearTimeout(timer);
    if (stopped || !active() || !options.token() || socket) return;
    const ws = create(options.url); socket = ws;
    readyTimer = setTimeout(() => ws.close(), 10000);
    ws.onopen = () => ws.send(JSON.stringify({ type: 'authenticate', token: options.token() }));
    ws.onmessage = ({ data }) => {
      let event: LiveEvent;
      try { event = JSON.parse(String(data)) as LiveEvent; } catch { return; }
      if (!event || typeof event !== 'object' || typeof event.type !== 'string') return;
      if (event.type === 'ready') {
        clearTimeout(readyTimer); attempt = 0; options.onState(true); options.onEvent({ type: 'sync' });
      } else if (['message.created', 'messages.read', 'notifications.changed'].includes(event.type)) options.onEvent(event);
    };
    ws.onerror = () => ws.close();
    ws.onclose = async ({ code }) => {
      clearTimeout(readyTimer);
      if (socket === ws) socket = undefined;
      options.onState(false);
      if (stopped) return;
      if (code === 4001 && !refreshing) {
        refreshing = true;
        try { await options.refreshAuth(); } catch { /* HTTP authentication handles expired sessions. */ }
        finally { refreshing = false; }
      }
      if (!stopped && active()) timer = setTimeout(connect, Math.min(30000, 1000 * 2 ** Math.min(attempt++, 5)));
    };
  }
  const visibility = () => {
    if (!active()) { clearTimeout(timer); socket?.close(); options.onState(false); }
    else connect();
  };
  document.addEventListener('visibilitychange', visibility);
  window.addEventListener('online', visibility);
  window.addEventListener('offline', visibility);
  window.addEventListener('focus', visibility);
  connect();
  return () => {
    stopped = true; clearTimeout(timer); clearTimeout(readyTimer); socket?.close();
    document.removeEventListener('visibilitychange', visibility);
    window.removeEventListener('online', visibility);
    window.removeEventListener('offline', visibility);
    window.removeEventListener('focus', visibility);
  };
}

export const LIVE_EVENT = 'researchos:live';
