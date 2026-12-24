import { lazy, Suspense } from "react"
// src/App.tsx
import { BrowserRouter as Router, Routes, Route, Navigate } from "react-router-dom"
import { Toaster } from "@/components/ui/sonner"
import DashboardLayout from "./layouts/DashboardLayout" // Yeni eklendi

const LandingPage = lazy(() => import("./pages/LandingPage"))
const Dashboard = lazy(() => import("./pages/Dashboard"))
const Login = lazy(() => import("./pages/Login"))
const Register = lazy(() => import("./pages/Register"))
const Profile = lazy(() => import("./pages/Profile"))
const ResearcherDetail = lazy(() => import("./pages/ResearcherDetail"))
const Projects = lazy(() => import("./pages/Projects"))
const UsersPage = lazy(() => import("./pages/UsersPage"))
const Messages = lazy(() => import("./pages/Messages"))

function App() {
  return (
    <Router>
      <Toaster
          // 🚀 MÜHÜR: Mobil uyumlu pozisyon (Küçük ekranda bottom-center, büyükte top-right)
          position={window.innerWidth < 768 ? "bottom-center" : "top-right"}
          richColors
          theme="dark" // Sistem temasına uygun karanlık mod
          closeButton
      />

      <Suspense fallback={<div role="status" className="p-8 text-slate-400">Loading ResearchOS…</div>}>
      <Routes>
        {/* PUBLIC ROUTES */}
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />

        {/* 🛡️ PROTECTED DASHBOARD ROUTES (Layout Sarmalı) */}
        <Route element={<DashboardLayout />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/projects" element={<Projects />} />
          <Route path="/users" element={<UsersPage />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/messages" element={<Messages />} />
          <Route path="/researcher/:id" element={<ResearcherDetail />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </Suspense>
    </Router>
  )
}

export default App
