import { NavLink, Outlet } from "react-router-dom";
import { ChartLineUp, Faders, ListChecks, PencilSimpleLine } from "@phosphor-icons/react";
import s from "./Layout.module.css";

const LINKS = [
  { to: "/", label: "Triage Queue", Icon: ListChecks },
  { to: "/score", label: "Score a Question", Icon: PencilSimpleLine },
  { to: "/threshold", label: "Threshold Lab", Icon: Faders },
  { to: "/report", label: "Model Report", Icon: ChartLineUp },
];

export default function Layout() {
  return (
    <div className={s.shell}>
      <div className={`${s.blob} ${s.blobA}`} aria-hidden />
      <div className={`${s.blob} ${s.blobB}`} aria-hidden />
      <div className={`${s.blob} ${s.blobC}`} aria-hidden />

      <header className={s.bar}>
        <NavLink to="/" className={s.wordmark} aria-label="LeftOpen home">
          Left<span>Open</span>
        </NavLink>
        <nav className={s.nav} aria-label="Main">
          {LINKS.map(({ to, label, Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) => `${s.link} ${isActive ? s.active : ""}`}
            >
              <Icon size={18} aria-hidden />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </header>

      <main className={s.main}>
        <Outlet />
      </main>
      <footer className={s.footer}>
        Data: Database Administrators Stack Exchange dump, CC BY-SA 4.0. Questions shown are real
        posts from the held-out test period.
      </footer>
    </div>
  );
}
