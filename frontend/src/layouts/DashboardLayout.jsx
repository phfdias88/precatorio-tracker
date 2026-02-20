import { useState } from "react";
import { Outlet, useLocation } from "react-router";
import Sidebar from "../components/Sidebar";
import Topbar from "../components/Topbar";
import { useAuth } from "../hooks/useAuth";
import { useTheme } from "../hooks/useTheme";

const titles = {
  "/": "Precatorios",
};

export default function DashboardLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();

  const basePath = "/" + (location.pathname.split("/")[1] || "");
  const title = titles[basePath] || "Precatório Manager";

  return (
    <div className="min-h-screen">
      <Sidebar
        user={user}
        theme={theme}
        onToggleTheme={toggleTheme}
        onLogout={logout}
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <div className="lg:ml-64">
        <Topbar title={title} onMenuClick={() => setSidebarOpen(true)} />
        <main className="p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
