import React, { useState } from "react";
import { Layout, type AppRoute } from "./components/Layout";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AnalysisWorkspacePage } from "./pages/AnalysisWorkspacePage";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { ReportEditorPage } from "./pages/ReportEditorPage";
import { SearchPage } from "./pages/SearchPage";
import { SettingsPage } from "./pages/SettingsPage";
import { UploadPage } from "./pages/UploadPage";

const AppShell: React.FC = () => {
  const { user, loading } = useAuth();
  const [route, setRoute] = useState<AppRoute>({ name: "dashboard" });

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-600">
        Initializing VOICEBRIDGE...
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  return (
    <Layout route={route} onNavigate={setRoute}>
      {route.name === "dashboard" && <DashboardPage onNavigate={setRoute} />}
      {route.name === "upload" && <UploadPage onNavigate={setRoute} />}
      {route.name === "analysis" && (
        <AnalysisWorkspacePage
          recordingId={route.recordingId}
          initialSeek={route.initialSeek}
          onNavigate={setRoute}
        />
      )}
      {route.name === "search" && <SearchPage onNavigate={setRoute} />}
      {route.name === "reports" && (
        <ReportEditorPage initialRecordingId={route.recordingId} />
      )}
      {route.name === "settings" && <SettingsPage />}
    </Layout>
  );
};

export function App() {
  return (
    <AuthProvider>
      <AppShell />
    </AuthProvider>
  );
}

export default App;
