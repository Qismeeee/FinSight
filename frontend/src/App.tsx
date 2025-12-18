import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "./components/providers/AuthProvider";

// Layouts
import { PublicLayout } from "./layouts/PublicLayout";
import { AuthLayout } from "./layouts/AuthLayout";
import { AppLayout } from "./layouts/AppLayout";

// Public Pages
import Landing from "./pages/Landing";

// Auth Pages
import Login from "./pages/auth/Login";
import Register from "./pages/auth/Register";
import VerifyOTP from "./pages/auth/VerifyOTP";
import Onboarding from "./pages/auth/Onboarding";

// App Pages
import Dashboard from "./pages/app/Dashboard";
import Transactions from "./pages/app/Transactions";
import Budget from "./pages/app/Budget";
import Goals from "./pages/app/Goals";
import SavingsGoals from "./pages/app/SavingsGoals";
import Recurring from "./pages/app/Recurring";
import Assistant from "./pages/app/Assistant";
import Analytics from "./pages/app/Analytics";
import Family from "./pages/app/Family";
import Settings from "./pages/app/Settings";
import Help from "./pages/app/Help";
import AdminDocuments from "./pages/app/AdminDocuments";
import Admin from "./pages/app/Admin";
import AdminTransactions from "./pages/app/AdminTransactions";
import { AdminRoute } from "@/components/routing/AdminRoute";

import NotFound from "./pages/NotFound";

const queryClient = new QueryClient();

const App = () => {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <TooltipProvider>
          <Toaster />
          <Sonner />
          <BrowserRouter
            future={{
              v7_startTransition: true,
              v7_relativeSplatPath: true,
            }}
          >
        <Routes>
          {/* Public Routes */}
          <Route element={<PublicLayout />}>
            <Route path="/" element={<Landing />} />
          </Route>

          {/* Auth Routes */}
          <Route path="/auth" element={<AuthLayout />}>
            <Route path="login" element={<Login />} />
            <Route path="register" element={<Register />} />
            <Route path="verify-otp" element={<VerifyOTP />} />
            <Route path="onboarding" element={<Onboarding />} />
          </Route>

          {/* App Routes */}
          <Route path="/app" element={<AppLayout />}>
            <Route index element={<Navigate to="/app/dashboard" replace />} />
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="transactions" element={<Transactions />} />
            <Route path="budget" element={<Budget />} />
            <Route path="goals" element={<Goals />} />
            <Route path="savings-goals" element={<SavingsGoals />} />
            <Route path="recurring" element={<Recurring />} />
            <Route path="assistant" element={<Assistant />} />
            <Route path="analytics" element={<Analytics />} />
            <Route path="family" element={<Family />} />
            <Route path="settings" element={<Settings />} />
            <Route path="help" element={<Help />} />
            <Route
              path="admin"
              element={
                <AdminRoute>
                  <Admin />
                </AdminRoute>
              }
            />
            <Route
              path="admin/documents"
              element={
                <AdminRoute>
                  <AdminDocuments />
                </AdminRoute>
              }
            />
            <Route
              path="admin/transactions"
              element={
                <AdminRoute>
                  <AdminTransactions />
                </AdminRoute>
              }
            />
          </Route>

          {/* 404 */}
          <Route path="*" element={<NotFound />} />
        </Routes>
      </BrowserRouter>
    </TooltipProvider>
      </AuthProvider>
  </QueryClientProvider>
  );
};

export default App;
