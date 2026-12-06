import { Suspense, lazy } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import AppLayout from './components/layout/AppLayout'
import { FullPageLoader, GuestOnly, RequireAuth } from './components/layout/RouteGuards'
import { AuthProvider } from './context/AuthContext'

// Route-level code splitting: each page (and heavy deps like recharts) loads on demand.
const SignIn = lazy(() => import('./pages/auth/SignIn'))
const SignUp = lazy(() => import('./pages/auth/SignUp'))
const ForgotPassword = lazy(() => import('./pages/auth/ForgotPassword'))
const ResetPassword = lazy(() => import('./pages/auth/ResetPassword'))
const VerifyEmail = lazy(() => import('./pages/auth/VerifyEmail'))
const Dashboard = lazy(() => import('./pages/Dashboard'))
const FaceAnalysis = lazy(() => import('./pages/FaceAnalysis'))
const VoiceAnalysis = lazy(() => import('./pages/VoiceAnalysis'))
const MultimodalAnalysis = lazy(() => import('./pages/MultimodalAnalysis'))
const History = lazy(() => import('./pages/History'))
const Settings = lazy(() => import('./pages/Settings'))
const NotFound = lazy(() => import('./pages/NotFound'))

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Suspense fallback={<FullPageLoader />}>
          <Routes>
            <Route element={<GuestOnly />}>
              <Route path="/signin" element={<SignIn />} />
              <Route path="/signup" element={<SignUp />} />
              <Route path="/forgot-password" element={<ForgotPassword />} />
            </Route>
            {/* Reachable whether or not you're signed in (links come from email) */}
            <Route path="/reset-password" element={<ResetPassword />} />
            <Route path="/verify-email" element={<VerifyEmail />} />

            <Route element={<RequireAuth />}>
              <Route element={<AppLayout />}>
                <Route index element={<Dashboard />} />
                <Route path="face-analysis" element={<FaceAnalysis />} />
                <Route path="voice-analysis" element={<VoiceAnalysis />} />
                <Route path="multimodal-analysis" element={<MultimodalAnalysis />} />
                <Route path="history" element={<History />} />
                <Route path="settings" element={<Settings />} />
              </Route>
            </Route>
            <Route path="*" element={<NotFound />} />
          </Routes>
        </Suspense>
      </AuthProvider>
    </BrowserRouter>
  )
}
