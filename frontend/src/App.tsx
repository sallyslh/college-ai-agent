import { useEffect, useState } from "react";
import { AnimatePresence } from "framer-motion";
import { BrowserRouter, Route, Routes, useLocation } from "react-router-dom";
import Header from "./components/Header";
import PageMotion from "./components/PageMotion";
import RequireAuth from "./components/RequireAuth";
import RequireAdminAuth from "./components/RequireAdminAuth";
import { AuthProvider } from "./context/AuthContext";
import { AdminAuthProvider } from "./context/AdminAuthContext";
import Home from "./pages/Home";
import Chat from "./pages/Chat";
import Explore from "./pages/Explore";
import Branches from "./pages/Branches";
import Quiz from "./pages/Quiz";
import CourseDetail from "./pages/CourseDetail";
import Register from "./pages/Register";
import Login from "./pages/Login";
import Signup from "./pages/Signup";
import Account from "./pages/Account";
import AdminLogin from "./pages/AdminLogin";
import AdminConversations from "./pages/AdminConversations";
import AdminConversationView from "./pages/AdminConversationView";
import { startNewSession } from "./utils/session";

type Theme = "light" | "dark";

const THEME_KEY = "cis-college-theme";

function getInitialTheme(): Theme {
  const stored = localStorage.getItem(THEME_KEY);
  if (stored === "light" || stored === "dark") return stored;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function AnimatedRoutes({ chatInstanceKey }: { chatInstanceKey: number }) {
  const location = useLocation();
  return (
    <AnimatePresence mode="wait">
      <Routes location={location} key={location.pathname}>
        <Route path="/" element={<PageMotion><Home /></PageMotion>} />
        <Route
          path="/chat"
          element={
            <PageMotion fill>
              <Chat key={chatInstanceKey} />
            </PageMotion>
          }
        />
        <Route path="/explore" element={<PageMotion><Explore /></PageMotion>} />
        <Route path="/branches" element={<PageMotion><Branches /></PageMotion>} />
        <Route path="/quiz" element={<PageMotion><Quiz /></PageMotion>} />
        <Route path="/courses/:courseId" element={<PageMotion><CourseDetail /></PageMotion>} />
        <Route
          path="/register"
          element={
            <PageMotion>
              <RequireAuth>
                <Register />
              </RequireAuth>
            </PageMotion>
          }
        />
        <Route path="/login" element={<PageMotion><Login /></PageMotion>} />
        <Route path="/signup" element={<PageMotion><Signup /></PageMotion>} />
        <Route
          path="/account"
          element={
            <PageMotion>
              <RequireAuth>
                <Account />
              </RequireAuth>
            </PageMotion>
          }
        />
        <Route path="/admin/login" element={<PageMotion><AdminLogin /></PageMotion>} />
        <Route
          path="/admin/conversations"
          element={
            <PageMotion>
              <RequireAdminAuth>
                <AdminConversations />
              </RequireAdminAuth>
            </PageMotion>
          }
        />
        <Route
          path="/admin/conversations/:sessionId"
          element={
            <PageMotion>
              <RequireAdminAuth>
                <AdminConversationView />
              </RequireAdminAuth>
            </PageMotion>
          }
        />
      </Routes>
    </AnimatePresence>
  );
}

export default function App() {
  const [theme, setTheme] = useState<Theme>(getInitialTheme);
  // Bumping this forces the /chat page to fully remount -- a clean,
  // guaranteed reset of its message list, rather than trying to
  // individually clear state.
  const [chatInstanceKey, setChatInstanceKey] = useState(0);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  const handleNewChat = () => {
    startNewSession();
    setChatInstanceKey((k) => k + 1);
  };

  return (
    <AuthProvider>
      <AdminAuthProvider>
        <BrowserRouter>
          <div className="app">
            <Header
              theme={theme}
              onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
              onNewChat={handleNewChat}
            />
            <main className="app-main">
              <AnimatedRoutes chatInstanceKey={chatInstanceKey} />
            </main>
          </div>
        </BrowserRouter>
      </AdminAuthProvider>
    </AuthProvider>
  );
}
