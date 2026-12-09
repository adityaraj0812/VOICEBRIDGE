import React, { useState } from "react";
import {
  AlertCircle,
  CheckCircle,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  Search,
  Settings,
  Upload,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

export type AppRoute =
  | { name: "dashboard" }
  | { name: "upload" }
  | { name: "analysis"; recordingId: string; initialSeek?: number }
  | { name: "search" }
  | { name: "reports"; recordingId?: string }
  | { name: "settings" };

interface LayoutProps {
  route: AppRoute;
  onNavigate: (r: AppRoute) => void;
  children: React.ReactNode;
}

export const Layout: React.FC<LayoutProps> = ({ route, onNavigate, children }) => {
  const { user, logout, systemStatus } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const navItems: { id: AppRoute["name"]; label: string; icon: React.ReactNode; target: AppRoute }[] = [
    {
      id: "dashboard",
      label: "Dashboard",
      icon: <LayoutDashboard className="h-4 w-4" aria-hidden="true" />,
      target: { name: "dashboard" },
    },
    {
      id: "upload",
      label: "Upload Audio",
      icon: <Upload className="h-4 w-4" aria-hidden="true" />,
      target: { name: "upload" },
    },
    {
      id: "search",
      label: "Intelligent Search",
      icon: <Search className="h-4 w-4" aria-hidden="true" />,
      target: { name: "search" },
    },
    {
      id: "reports",
      label: "Report Editor & PDF",
      icon: <FileText className="h-4 w-4" aria-hidden="true" />,
      target: { name: "reports" },
    },
    {
      id: "settings",
      label: "Governance & Settings",
      icon: <Settings className="h-4 w-4" aria-hidden="true" />,
      target: { name: "settings" },
    },
  ];

  const sidebarBody = (
    <div className="flex h-full flex-col bg-[#0F1E36] text-white">
      <div className="border-b border-white/10 px-5 py-5">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-base font-bold tracking-wide text-white">VOICEBRIDGE</p>
            <p className="text-xs text-slate-300">From Conversations to Clarity</p>
          </div>
          <button
            type="button"
            className="rounded p-1.5 text-slate-300 hover:bg-white/10 lg:hidden"
            onClick={() => setMobileMenuOpen(false)}
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
      </div>

      <nav aria-label="Primary" className="flex-1 space-y-1 px-3 py-4">
        {navItems.map((item) => {
          const isActive = route.name === item.id;
          return (
            <button
              key={item.id}
              type="button"
              aria-current={isActive ? "page" : undefined}
              onClick={() => {
                onNavigate(item.target);
                setMobileMenuOpen(false);
              }}
              className={`flex w-full items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium transition ${
                isActive
                  ? "bg-[#1D4ED8] text-white"
                  : "text-slate-300 hover:bg-white/10 hover:text-white"
              }`}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="border-t border-white/10 p-4">
        <div className="mb-3">
          <p className="truncate text-sm font-medium text-white">{user?.full_name}</p>
          <p className="truncate text-xs text-slate-300">
            {user?.role.toUpperCase()} • {user?.department}
          </p>
        </div>
        <button
          type="button"
          onClick={logout}
          className="flex w-full items-center justify-center gap-2 rounded-md border border-white/20 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-white/10"
        >
          <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
          Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      <a
        href="#main-heading"
        className="visually-hidden fixed top-2 left-2 z-50 rounded bg-[#0F1E36] px-4 py-2 text-sm font-medium text-white shadow-lg"
      >
        Skip to main content
      </a>

      <aside className="hidden w-64 shrink-0 lg:block">{sidebarBody}</aside>

      {mobileMenuOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div className="w-64 shrink-0 shadow-xl">{sidebarBody}</div>
          <div
            className="flex-1 bg-slate-900/40"
            onClick={() => setMobileMenuOpen(false)}
            aria-hidden="true"
          />
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(true)}
                className="rounded border border-slate-200 p-2 text-slate-700 hover:bg-slate-100 lg:hidden"
                aria-label="Open navigation menu"
              >
                <Menu className="h-5 w-5" aria-hidden="true" />
              </button>
              <div className="flex items-center gap-2 text-sm">
                <span className="font-semibold text-[#0F1E36]">
                  Private Audio Workspace
                </span>
                <span className="hidden text-slate-400 sm:inline">|</span>
                <span className="hidden text-xs text-slate-500 sm:inline">
                  English Analysis • Source-Timestamped
                </span>
              </div>
            </div>

            <div className="flex items-center gap-3">
              {systemStatus && (
                <button
                  type="button"
                  onClick={() => onNavigate({ name: "settings" })}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${
                    systemStatus.gemini_configured
                      ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                      : "border-amber-300 bg-amber-50 text-amber-900"
                  }`}
                >
                  {systemStatus.gemini_configured ? (
                    <>
                      <CheckCircle className="h-3.5 w-3.5" aria-hidden="true" />
                      Gemini API Connected ({systemStatus.gemini_model})
                    </>
                  ) : (
                    <>
                      <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
                      Gemini API Key Not Set (Click for Setup)
                    </>
                  )}
                </button>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
};
