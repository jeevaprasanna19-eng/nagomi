import { Navigate, Outlet } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import { useAuth } from '@/context/AuthContext'

export function ProtectedRoute() {
  const { user, loading } = useAuth()

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F5EBDD] text-[#30251F]">
        <div className="flex items-center gap-3 rounded-xl bg-[#FFFCF7] px-5 py-3 shadow-soft">
          <Loader2 className="h-5 w-5 animate-spin text-[#722F37]" />
          <span className="text-sm font-medium">Restoring your NAGOMI session...</span>
        </div>
      </div>
    )
  }

  if (!user) {
    return <Navigate to="/login" replace />
  }

  return <Outlet />
}
