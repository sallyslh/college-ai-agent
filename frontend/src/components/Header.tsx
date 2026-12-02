import { Link, NavLink } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import logoImage from "../assets/cis-college-logo.png";

interface HeaderProps {
  theme: "light" | "dark";
  onToggleTheme: () => void;
  onNewChat: () => void;
}

const NAV_LINKS = [
  { to: "/", label: "Home", end: true },
  { to: "/explore", label: "Explore" },
  { to: "/branches", label: "Branches" },
  { to: "/quiz", label: "Find Your Course" },
  { to: "/chat", label: "AI Advisor" },
];

export default function Header({ theme, onToggleTheme, onNewChat }: HeaderProps) {
  const { student, logout } = useAuth();

  return (
    <header className="header">
      <Link to="/" className="header-brand">
        <span className="logo-mark-wrap">
          <img src={logoImage} alt="CIS College" className="logo-mark-img" />
        </span>
        <span className="header-subtitle header-subtitle-standalone">Course &amp; Admissions Assistant</span>
      </Link>

      <nav className="header-nav">
        {NAV_LINKS.map((link) => (
          <NavLink
            key={link.to}
            to={link.to}
            end={link.end}
            className={({ isActive }) => `header-nav-link ${isActive ? "active" : ""}`}
          >
            {link.label}
          </NavLink>
        ))}
      </nav>

      <div className="header-actions">
        {student ? (
          <>
            <Link to="/account" className="header-account-pill">
              <span className="header-account-avatar" aria-hidden="true">
                {student.full_name.charAt(0).toUpperCase()}
              </span>
              {student.full_name.split(" ")[0]}
            </Link>
            <button type="button" className="icon-button" onClick={logout} aria-label="Log out">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </button>
          </>
        ) : (
          <>
            <Link to="/login" className="header-nav-link header-login-link">
              Log in
            </Link>
            <Link to="/register" className="header-register-btn">
              Register
            </Link>
          </>
        )}

        <button type="button" className="new-chat-button" onClick={onNewChat}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path d="M12 5v14M5 12h14" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
          New chat
        </button>

        <button
          type="button"
          className="icon-button"
          onClick={onToggleTheme}
          aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
        >
          {theme === "dark" ? (
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <circle cx="12" cy="12" r="4.5" stroke="currentColor" strokeWidth="1.8" />
              <path
                d="M12 2v2.2M12 19.8V22M4.2 4.2l1.6 1.6M18.2 18.2l1.6 1.6M2 12h2.2M19.8 12H22M4.2 19.8l1.6-1.6M18.2 5.8l1.6-1.6"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
              />
            </svg>
          ) : (
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M20 14.5A8.5 8.5 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5Z"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinejoin="round"
              />
            </svg>
          )}
        </button>
      </div>
    </header>
  );
}
