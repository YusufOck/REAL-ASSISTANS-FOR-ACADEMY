// src/layouts/DashboardLayout.tsx
import { useState, useEffect, useCallback, useRef } from "react"
import { api } from '@/lib/api'
import { startPolling } from '@/lib/polling'
import type { NotificationFeed } from '@/lib/communications'
import { Outlet, useLocation, Navigate } from "react-router-dom"
import Sidebar from "@/components/ui/Sidebar" // Dashboard içindeki sidebar'ı buraya taşıyacağız

function DashboardShell() {
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false)
  const [feed, setFeed] = useState<NotificationFeed | null>(null)
  const generation = useRef(0)
  const refreshFeed = useCallback(() => {
    const current = ++generation.current
    void api.get<NotificationFeed>('/notifications/feed/', { timeout: 15000 })
      .then(({ data }) => { if (current === generation.current) setFeed(data) })
      .catch(() => { /* Keep the last known counters during temporary outages. */ })
  }, [])
  useEffect(() => startPolling(async signal => {
    const current = generation.current
    const { data } = await api.get<NotificationFeed>('/notifications/feed/', { signal, timeout: 15000 })
    if (current === generation.current) setFeed(data)
  }), [])


  return (
    <div className="h-screen overflow-hidden bg-[#0b1020] text-slate-100 font-sans flex">
      {/* Buraya Dashboard.tsx içindeki <aside> ve mobil menü mantığını koymalısın */}
      <Sidebar isOpen={isMobileMenuOpen} setIsOpen={setIsMobileMenuOpen} unreadMessages={feed?.message_unread_count || 0} unreadNotifications={feed?.unread_count || 0} />

      <main className="flex-1 min-w-0 flex flex-col overflow-hidden relative">
        {/* Sayfa içerikleri buraya render edilecek */}
        <Outlet context={{ setIsMobileMenuOpen, feed, refreshFeed }} />
      </main>
    </div>
  )
}
export default function DashboardLayout() {
  const { pathname } = useLocation();
  if (!localStorage.getItem("accessToken")) return <Navigate to="/login" replace />;
  return <DashboardShell key={pathname} />;
}
