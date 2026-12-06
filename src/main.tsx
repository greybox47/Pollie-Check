import { StrictMode, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, HashRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import "./styles.css";
import { HomePage } from "@/pages/HomePage";
import { AboutPage } from "@/pages/AboutPage";
import { ProfilePage } from "@/pages/ProfilePage";
import { VotesPage } from "@/pages/VotesPage";

// Normal site: clean addresses (/p/name). Preview copies use #/p/name so they work from any folder.
const Router = import.meta.env.VITE_HASH_ROUTER === "1"
  ? ({ children }: { children: React.ReactNode }) => <HashRouter>{children}</HashRouter>
  : ({ children }: { children: React.ReactNode }) => <BrowserRouter basename={import.meta.env.BASE_URL}>{children}</BrowserRouter>;

function ScrollTop() {
  const { pathname } = useLocation();
  // Block body on purpose: newer Chrome makes scrollTo return a Promise, and React treats any returned value as a cleanup.
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Router>
      <ScrollTop />
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/votes" element={<VotesPage />} />
        <Route path="/how-we-check" element={<AboutPage />} />
        <Route path="/about" element={<Navigate to="/how-we-check" replace />} />
        <Route path="/p/:slug" element={<ProfilePage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Router>
  </StrictMode>,
);
