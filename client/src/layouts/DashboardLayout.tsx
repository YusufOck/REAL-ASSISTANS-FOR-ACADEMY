// src/layouts/DashboardLayout.tsx
import { useState, useEffect, useCallback, useRef } from "react"
import { api } from '@/lib/api'
import { startPolling } from '@/lib/polling'
import type { NotificationFeed } from '@/lib/communications'
import { LIVE_EVENT, startRealtime, websocketURL } from '@/lib/realtime'
import { Outlet, Navigate } from "react-router-dom"
import Sidebar from "@/components/ui/Sidebar" // Dashboard içindeki sidebar'ı buraya taşıyacağız

function DashboardShell() {
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false)
  const [feed, setFeed] = useState<NotificationFeed | null>(null)
  const generation = useRef(0)
  const [realtimeConnected, setRealtimeConnected] = useState(false)
  const refreshFeed = useCallback(() => {
    const current = ++generation.current
    void api.get<NotificationFeed>('/notifications/feed/', { timeout: 15000 })
      .then(({ data }) => { if (current === generation.current) setFeed(data) })
      .catch(() => { /* Keep the last known counters during temporary outages. */ })
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    let stop: (() => void) | undefined
    let debounce: ReturnType<typeof setTimeout>
    void api.get<{ enabled: boolean }>('/realtime/', { signal: controller.signal, timeout: 10000 })
      .then(({ data }) => {
        if (!data.enabled || controller.signal.aborted) return
        stop = startRealtime({
          url: websocketURL(api.defaults.baseURL || '/backend/api', window.location.origin),
          token: () => localStorage.getItem('accessToken'),
          refreshAuth: async () => { await api.get('/researchers/me/', { timeout: 15000 }) },
          onState: setRealtimeConnected,
          onEvent: event => {
            window.dispatchEvent(new CustomEvent(LIVE_EVENT, { detail: event }))
            clearTimeout(debounce); debounce = setTimeout(refreshFeed, 100)
          },
        })
      }).catch(() => { /* Keep polling when realtime is unavailable. */ })
    return () => { controller.abort(); stop?.(); clearTimeout(debounce) }
  }, [refreshFeed])
  useEffect(() => startPolling(async signal => {
    const current = generation.current
    const { data } = await api.get<NotificationFeed>('/notifications/feed/', { signal, timeout: 15000 })
    if (current === generation.current) setFeed(data)
  }, realtimeConnected ? 60000 : 8000), [realtimeConnected])


  return (
    <div className="h-screen overflow-hidden bg-[#0b1020] text-slate-100 font-sans flex">
      {/* Buraya Dashboard.tsx içindeki <aside> ve mobil menü mantığını koymalısın */}
      <Sidebar isOpen={isMobileMenuOpen} setIsOpen={setIsMobileMenuOpen} unreadMessages={feed?.message_unread_count || 0} unreadNotifications={feed?.unread_count || 0} />

      <main className="flex-1 min-w-0 flex flex-col overflow-hidden relative">
        {/* Sayfa içerikleri buraya render edilecek */}
        <Outlet context={{ setIsMobileMenuOpen, feed, refreshFeed, realtimeConnected }} />
      </main>
    </div>
  )
}
export default function DashboardLayout() {
  if (!localStorage.getItem("accessToken")) return <Navigate to="/login" replace />;
  return <DashboardShell />;
}
