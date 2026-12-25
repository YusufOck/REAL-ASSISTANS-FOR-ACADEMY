import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useOutletContext, useSearchParams } from 'react-router-dom'
import { Menu, Send, MessageSquare } from 'lucide-react'
import { api, errorDetail, type Page } from '@/lib/api'
import { startPolling } from '@/lib/polling'
import type { CommunicationsContext, DirectMessage, MessageThread } from '@/lib/communications'
import { LIVE_EVENT, type LiveEvent } from '@/lib/realtime'

function Conversation({ peer, refreshFeed, realtimeConnected }: { peer: number; refreshFeed: () => void; realtimeConnected: boolean }) {
  const [name, setName] = useState('Researcher')
  const [messages, setMessages] = useState<DirectMessage[]>([])
  const [next, setNext] = useState<string | null>(null)
  const [draft, setDraft] = useState('')
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const [syncError, setSyncError] = useState(false)
  const [peerReadThrough, setPeerReadThrough] = useState(0)
  const readThrough = useRef(0)
  const bottom = useRef<HTMLDivElement>(null)
  const initialScroll = useRef(true)
  const lastSeen = useRef(0)
  const pending = useRef<{ client_id: string; body: string } | null>(null)
  const load = useCallback(async (signal: AbortSignal) => {
    try {
      const scroller = bottom.current?.parentElement
      const following = scroller ? scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 80 : true
      const first = lastSeen.current === 0
      const { data } = await api.get<Page<DirectMessage> & { read_through: number }>(`/messages/?peer=${peer}${first ? '' : `&after=${lastSeen.current}`}`, { signal, timeout: 15000 })
      if (signal.aborted) return
      setMessages(current => mergeMessages(current, data.results))
      if (first) setNext(data.next)
      setSyncError(false)
      setLoading(false)
      setPeerReadThrough(data.read_through)
      if (initialScroll.current || (following && data.results.length > 0)) { initialScroll.current = false; setTimeout(() => bottom.current?.scrollIntoView(), 0) }
      // Only acknowledge the incoming messages actually fetched while this tab is visible.
      const incoming = data.results.filter(m => m.sender_id === peer)
      const through = Math.max(0, ...incoming.map(m => m.id))
      if (through > readThrough.current && document.visibilityState !== 'hidden') {
        await api.post('/messages/read/', { peer_id: peer, through_id: through }, { signal, timeout: 15000 })
        readThrough.current = through
        refreshFeed()
      }
      // Advance only after acknowledgement succeeds, so a failed read retries safely.
      lastSeen.current = Math.max(lastSeen.current, ...data.results.map(m => m.id))
    } catch (e) {
      if (!signal.aborted) setSyncError(true)
      throw e
    } finally { if (!signal.aborted) setLoading(false) }
  }, [peer, refreshFeed])
  useEffect(() => {
    const controller = new AbortController()
    void api.get(`/researchers/${peer}/`, { signal: controller.signal, timeout: 15000 })
      .then(({ data }) => setName(data.full_name))
      .catch(() => { /* Keep history and a useful generic title if the profile is unavailable. */ })
    const stop = startPolling(load, realtimeConnected ? 60000 : 5000)
    return () => { controller.abort(); stop() }
  }, [peer, load, realtimeConnected])
  useEffect(() => {
    const receive = (raw: Event) => {
      const event = (raw as CustomEvent<LiveEvent>).detail
      if (event.type === 'message.created' && event.message) {
        const m = event.message
        if (m.sender_id !== peer && m.recipient_id !== peer) return
        setMessages(current => mergeMessages(current, [m]))
        setTimeout(() => bottom.current?.scrollIntoView(), 0)
        if (m.sender_id === peer && document.visibilityState !== 'hidden') {
          void api.post('/messages/read/', { peer_id: peer, through_id: m.id }, { timeout: 15000 })
            .then(() => { readThrough.current = Math.max(readThrough.current, m.id); refreshFeed() })
            .catch(() => { /* The next HTTP reconciliation retries unread state. */ })
        }
      } else if (event.type === 'messages.read' && event.reader_id === peer && typeof event.through_id === 'number') {
        setPeerReadThrough(current => Math.max(current, event.through_id || 0))
      }
    }
    window.addEventListener(LIVE_EVENT, receive)
    return () => window.removeEventListener(LIVE_EVENT, receive)
  }, [peer, refreshFeed])
  async function send(event: FormEvent) {
    event.preventDefault()
    const body = draft.trim()
    if (!body || sending) return
    pending.current = pending.current?.body === body ? pending.current : { client_id: crypto.randomUUID(), body }
    setSending(true); setError('')
    try {
      const { data } = await api.post<DirectMessage>('/messages/', { recipient_id: peer, ...pending.current }, { timeout: 15000 })
      setMessages(current => mergeMessages(current, [data]))
      setDraft(''); pending.current = null
      refreshFeed()
      setTimeout(() => bottom.current?.scrollIntoView({ behavior: 'smooth' }), 0)
    } catch (e) { setError(errorDetail(e, 'Message could not be sent. Your draft is preserved; retry to send it once.')) }
    finally { setSending(false) }
  }
  async function older() {
    if (!next) return
    try {
      const oldest = Math.min(...messages.map(m => m.id))
      const { data } = await api.get<Page<DirectMessage>>(`/messages/?peer=${peer}&before=${oldest}`, { timeout: 15000 })
      setMessages(current => mergeMessages(current, data.results)); setNext(data.next); setError('')
    } catch (e) { setError(errorDetail(e, 'Older messages could not be loaded.')) }
  }
  return <section className="min-w-0 flex-1 flex flex-col overflow-hidden rounded-2xl border border-white/10 bg-white/[0.03]" aria-label="Conversation">
    <header className="p-4 border-b border-white/10 flex justify-between gap-3">
      <Link to={`/researcher/${peer}`} className="font-bold text-indigo-200 truncate">{name}</Link>
      <span className="text-xs text-slate-400 shrink-0">Private conversation</span>
    </header>
    {syncError && <p role="status" className="px-4 py-2 text-sm text-amber-300">Connection interrupted. Retrying automatically…</p>}
    <div role="log" aria-label="Message history" className="flex-1 overflow-y-auto p-4 space-y-3">
      {next && <button onClick={older} className="text-sm text-indigo-300">Load older messages</button>}
      {loading ? <p role="status">Loading messages…</p> : messages.length === 0 && <p className="text-slate-400">No messages yet. Start the conversation.</p>}
      {messages.map(m => <article key={m.id} className={`max-w-[90%] sm:max-w-[80%] rounded-2xl p-3 ${m.sender_id === peer ? 'bg-white/10 mr-auto' : 'bg-indigo-600/40 ml-auto'}`}>
        <p className="whitespace-pre-wrap break-words [overflow-wrap:anywhere] text-sm">{m.body}</p>
        <p className="text-[10px] text-slate-400 mt-2">{new Date(m.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}{m.sender_id !== peer && ` · ${m.read_at || m.id <= peerReadThrough ? 'Read' : 'Sent'}`}</p>
      </article>)}
      <div ref={bottom} />
    </div>
    <form onSubmit={send} className="p-3 border-t border-white/10 space-y-2">
      {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
      <label htmlFor="message-draft" className="sr-only">Your message</label>
      <textarea id="message-draft" value={draft} onChange={e => setDraft(e.target.value)} maxLength={4000} disabled={sending} placeholder="Write a private message…" className="w-full min-h-24 max-h-40 resize-y rounded-xl border border-white/10 bg-[#0b1020] p-3 text-sm focus:outline-indigo-400" />
      <div className="flex justify-between items-center gap-3"><span className="text-xs text-slate-500">{draft.length}/4000</span><button type="submit" disabled={sending || !draft.trim()} className="flex gap-2 items-center rounded-xl bg-indigo-600 px-4 py-2 font-bold text-sm disabled:opacity-40"><Send size={16} />{sending ? 'Sending…' : 'Send message'}</button></div>
    </form>
  </section>
}

function mergeMessages(current: DirectMessage[], incoming: DirectMessage[]) {
  return [...new Map([...current, ...incoming].map(m => [m.id, m])).values()].sort((a, b) => a.id - b.id)
}

export default function Messages() {
  const [params, setParams] = useSearchParams()
  const peer = Number(params.get('peer'))
  const validPeer = Number.isSafeInteger(peer) && peer > 0
  const { setIsMobileMenuOpen, refreshFeed, feed, realtimeConnected } = useOutletContext<CommunicationsContext & { setIsMobileMenuOpen: (v: boolean) => void }>()
  const [threads, setThreads] = useState<MessageThread[]>([])
  const [next, setNext] = useState<string | null>(null)
  const [error, setError] = useState('')
  const olderLoaded = useRef(false)
  const fetchThreads = useCallback(async (signal: AbortSignal) => {
    const { data } = await api.get<Page<MessageThread>>('/messages/threads/', { signal, timeout: 15000 })
    setThreads(current => [...new Map([...current, ...data.results].map(t => [t.peer_id, t])).values()].sort((a, b) => b.last_message_id - a.last_message_id))
    if (!olderLoaded.current) setNext(data.next)
    setError('')
  }, [])
  useEffect(() => startPolling(async signal => {
    try { await fetchThreads(signal) }
    catch (e) { if (!signal.aborted) setError(errorDetail(e, 'Conversations could not be synchronized. Retrying…')); throw e }
  }, realtimeConnected ? 60000 : 8000), [fetchThreads, feed?.message_unread_count, realtimeConnected])
  useEffect(() => {
    const receive = (raw: Event) => {
      const event = (raw as CustomEvent<LiveEvent>).detail
      if (event.type === 'message.created' && event.message) {
        // A lightweight refresh keeps thread ordering and unread counts authoritative.
        void fetchThreads(new AbortController().signal).catch(() => {})
      }
    }
    window.addEventListener(LIVE_EVENT, receive)
    return () => window.removeEventListener(LIVE_EVENT, receive)
  }, [fetchThreads])
  async function olderThreads() {
    if (!next) return
    try {
      const { data } = await api.get<Page<MessageThread>>('/messages/threads/' + new URL(next, window.location.origin).search, { timeout: 15000 })
      olderLoaded.current = true
      setThreads(current => [...new Map([...current, ...data.results].map(t => [t.peer_id, t])).values()].sort((a, b) => b.last_message_id - a.last_message_id)); setNext(data.next)
    } catch (e) { setError(errorDetail(e, 'More conversations could not be loaded.')) }
  }
  return <div className="flex-1 min-h-0 flex flex-col p-3 md:p-6 gap-4">
    <header className="flex gap-3 items-center"><button aria-label="Open menu" className="md:hidden" onClick={() => setIsMobileMenuOpen(true)}><Menu /></button><MessageSquare className="text-indigo-300" /><h1 className="text-xl font-bold">Messages</h1><span role="status" aria-label="Connection status" className="text-xs text-emerald-300">{realtimeConnected ? 'Live' : 'Updates active'}</span><Link to="/users" className="ml-auto text-sm text-indigo-300">Find a researcher</Link></header>
    {error && <p role="status" className="text-amber-300 text-sm">{error}</p>}
    <div className="flex-1 min-h-0 flex gap-4">
      <aside aria-label="Conversations" className={`${validPeer ? 'hidden md:block' : 'block'} w-full md:w-72 shrink-0 overflow-y-auto space-y-2`}>
        {threads.length === 0 && !error && <p className="text-slate-400 text-sm p-3">Open a researcher profile and choose Message to start a conversation.</p>}
        {threads.map(t => <button key={t.peer_id} onClick={() => setParams({ peer: String(t.peer_id) })} className={`w-full text-left p-3 rounded-xl border ${peer === t.peer_id ? 'border-indigo-400 bg-indigo-500/10' : 'border-white/10 bg-white/5'}`}><span className="font-bold text-sm">{t.full_name}</span>{t.unread_count > 0 && <span className="ml-2 text-xs text-indigo-300">{t.unread_count} unread</span>}<p className="text-xs text-slate-400 line-clamp-2 break-all mt-1">{t.last_message}</p></button>)}
        {next && <button onClick={olderThreads} className="text-sm text-indigo-300 p-3">More conversations</button>}
      </aside>
      {validPeer ? <div className="flex-1 min-w-0 flex flex-col gap-2"><button className="md:hidden text-left text-sm text-indigo-300" onClick={() => setParams({})}>Back to conversations</button><Conversation key={peer} peer={peer} refreshFeed={refreshFeed} realtimeConnected={realtimeConnected} /></div> : <p className="hidden md:grid flex-1 place-content-center text-slate-500">Select a conversation or find a researcher.</p>}
    </div>
  </div>
}
