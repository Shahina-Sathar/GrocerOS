import { Suspense, lazy } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "react-hot-toast";
import { AuthProvider } from "./contexts/AuthContext";
import { ProtectedRoute } from "./components/auth/ProtectedRoute";
import { ErrorBoundary } from "./components/error/ErrorBoundary";
import { AppLayout } from "./components/layout/AppLayout";
import { OfflineIndicator } from "./components/ui/OfflineIndicator";
import { useInstallPrompt } from "./hooks/useInstallPrompt";

// ─── Lazy-loaded pages (code splitting) ─────────────────────────────────────
// Pages use named exports, so we wrap with .then() to provide a default
const LoginPage = lazy(() => import("./pages/LoginPage").then(m => ({ default: m.LoginPage })));
const DashboardPage = lazy(() => import("./pages/DashboardPage").then(m => ({ default: m.DashboardPage })));
const ProductsPage = lazy(() => import("./pages/ProductsPage").then(m => ({ default: m.ProductsPage })));
const SuppliersPage = lazy(() => import("./pages/SuppliersPage").then(m => ({ default: m.SuppliersPage })));
const PurchasesPage = lazy(() => import("./pages/PurchasesPage").then(m => ({ default: m.PurchasesPage })));
const BillingPage = lazy(() => import("./pages/BillingPage").then(m => ({ default: m.BillingPage })));
const MoneyPage = lazy(() => import("./pages/MoneyPage").then(m => ({ default: m.MoneyPage })));
const UserManagementPage = lazy(() => import("./pages/UserManagementPage").then(m => ({ default: m.UserManagementPage })));
const StoreSettingsPage = lazy(() => import("./pages/StoreSettingsPage").then(m => ({ default: m.StoreSettingsPage })));
const WhatsAppSetupPage = lazy(() => import("./pages/WhatsAppSetupPage").then(m => ({ default: m.WhatsAppSetupPage })));

// ─── Loading fallback ────────────────────────────────────────────────────────
function PageLoader() {
  return (
    <div className="flex items-center justify-center py-20">
      <div className="flex flex-col items-center gap-3">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-teal-700 border-t-transparent" />
        <p className="text-sm text-slate-500">Loading...</p>
      </div>
    </div>
  );
}

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 5 * 60 * 1000,
      refetchOnWindowFocus: false,
    },
    mutations: {
      retry: 0,
    },
  },
});

function AppContent() {
  const { canInstall, promptInstall } = useInstallPrompt();

  return (
    <>
      <OfflineIndicator />
      {canInstall && (
        <button
          onClick={promptInstall}
          className="fixed right-3 top-3 z-50 hidden items-center gap-1.5 rounded-full bg-teal-700 px-3 py-1.5 text-xs font-medium text-white shadow-lg hover:bg-teal-800 sm:inline-flex"
          type="button"
        >
          <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 4v12m0 0l-4-4m4 4l4-4m-6 8h12" />
          </svg>
          Install App
        </button>
      )}
      <Suspense fallback={<PageLoader />}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<ProtectedRoute />}>
            <Route
              path="/"
              element={
                <AppLayout>
                  <DashboardPage />
                </AppLayout>
              }
            />
            <Route
              path="/products"
              element={
                <AppLayout>
                  <ProductsPage />
                </AppLayout>
              }
            />
            <Route
              path="/suppliers"
              element={
                <AppLayout>
                  <SuppliersPage />
                </AppLayout>
              }
            />
            <Route
              path="/purchases"
              element={
                <AppLayout>
                  <PurchasesPage />
                </AppLayout>
              }
            />
            <Route
              path="/billing"
              element={
                <AppLayout>
                  <BillingPage />
                </AppLayout>
              }
            />
            <Route
              path="/money"
              element={
                <AppLayout>
                  <MoneyPage />
                </AppLayout>
              }
            />
            <Route
              path="/staff"
              element={
                <AppLayout>
                  <UserManagementPage />
                </AppLayout>
              }
            />
            <Route
              path="/settings"
              element={
                <AppLayout>
                  <StoreSettingsPage />
                </AppLayout>
              }
            />
            <Route
              path="/whatsapp-setup"
              element={
                <AppLayout>
                  <WhatsAppSetupPage />
                </AppLayout>
              }
            />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </>
  );
}

function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <BrowserRouter>
            <Toaster
              position="top-right"
              toastOptions={{
                duration: 4000,
                style: {
                  fontSize: "14px",
                  borderRadius: "8px",
                },
              }}
            />
            <AppContent />
          </BrowserRouter>
        </AuthProvider>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}

export default App;
