import { Suspense, lazy, type ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Route, Switch, useLocation, Router as WouterRouter } from 'wouter';
import { ErrorBoundary } from '@/components/error-boundary';
import { Toaster } from '@/components/ui/toaster';
import { TooltipProvider } from '@/components/ui/tooltip';
import { AppShell } from '@/components/app-shell';
import { AdminAuthProvider } from '@/lib/admin-auth';
import { PrefsProvider } from '@/lib/prefs';
import ChatPage from '@/pages/chat';

const LibraryPage = lazy(() => import('@/pages/library'));
const InsightsPage = lazy(() => import('@/pages/insights'));
const DocumentsPage = lazy(() => import('@/pages/documents'));
const SettingsPage = lazy(() => import('@/pages/settings'));
const NotFound = lazy(() => import('@/pages/not-found'));

const queryClient = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false, staleTime: 15_000 } },
});

function RouteLoader() {
  return (
    <div className="flex-1 flex items-center justify-center p-8 text-sm text-muted-foreground" role="status">
      Đang tải giao diện…
    </div>
  );
}

function Routes() {
  return (
    <RoutedErrorBoundary>
      <Suspense fallback={<RouteLoader />}>
        <Switch>
          <Route path="/" component={ChatPage} />
          <Route path="/library" component={LibraryPage} />
          <Route path="/insights" component={InsightsPage} />
          <Route path="/documents" component={DocumentsPage} />
          <Route path="/documents.html" component={DocumentsPage} />
          <Route path="/settings" component={SettingsPage} />
          <Route component={NotFound} />
        </Switch>
      </Suspense>
    </RoutedErrorBoundary>
  );
}

function RoutedErrorBoundary({ children }: { children: ReactNode }) {
  const [location] = useLocation();
  return <ErrorBoundary resetKey={location}>{children}</ErrorBoundary>;
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <PrefsProvider>
        <AdminAuthProvider>
          <TooltipProvider>
            <WouterRouter base={import.meta.env.BASE_URL.replace(/\/$/, '')}>
              <AppShell>
                <Routes />
              </AppShell>
            </WouterRouter>
            <Toaster />
          </TooltipProvider>
        </AdminAuthProvider>
      </PrefsProvider>
    </QueryClientProvider>
  );
}

export default App;
