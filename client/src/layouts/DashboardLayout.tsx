// src/layouts/DashboardLayout.tsx
import { useState } from "react"
import { Outlet, useLocation, Navigate } from "react-router-dom"
import Sidebar from "@/components/ui/Sidebar" // Dashboard içindeki sidebar'ı buraya taşıyacağız

function DashboardShell() {
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false)


  return (
    <div className="h-screen overflow-hidden bg-[#0b1020] text-slate-100 font-sans flex">
      {/* Buraya Dashboard.tsx içindeki <aside> ve mobil menü mantığını koymalısın */}
      <Sidebar isOpen={isMobileMenuOpen} setIsOpen={setIsMobileMenuOpen} />

      <main className="flex-1 min-w-0 flex flex-col overflow-hidden relative">
        {/* Sayfa içerikleri buraya render edilecek */}
        <Outlet context={{ setIsMobileMenuOpen }} />
      </main>
    </div>
  )
}
export default function DashboardLayout() {
  const { pathname } = useLocation();
  if (!localStorage.getItem("accessToken")) return <Navigate to="/login" replace />;
  return <DashboardShell key={pathname} />;
}
