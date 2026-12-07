import React, { useContext } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { Activity, FileText, LogOut, ShieldAlert } from "lucide-react";
import { ServerDataContext } from "../context/ServerDataContext.jsx";

const linkClass = ({ isActive }) =>
  `flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
    isActive
      ? "bg-slate-100 text-slate-900"
      : "text-slate-600 hover:text-slate-900 hover:bg-slate-50"
  }`;

const Navbar = () => {
  const { analyst, logoutAnalyst } = useContext(ServerDataContext);
  const navigate = useNavigate();

  const handleLogout = () => {
    logoutAnalyst();
    navigate("/login");
  };

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <NavLink to="/" className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-white">
            <ShieldAlert className="h-4 w-4" />
          </div>
          <div>
            <span className="text-sm font-bold tracking-tight text-slate-900">
              FinSentinel
            </span>
            <p className="text-[11px] text-slate-500 leading-none">
              AML Compliance Desk
            </p>
          </div>
        </NavLink>

        <nav className="flex items-center gap-1">
          <NavLink to="/" end className={linkClass}>
            <Activity className="h-4 w-4" />
            <span>Transactions &amp; Compliance</span>
          </NavLink>
          <NavLink to="/reports" className={linkClass}>
            <FileText className="h-4 w-4" />
            <span>SAR Reports</span>
          </NavLink>
        </nav>

        {analyst && (
          <div className="flex items-center gap-3">
            <div className="hidden sm:block text-right">
              <p className="text-xs font-semibold text-slate-800 leading-tight">
                {analyst.name}
              </p>
              <p className="text-[11px] text-slate-500 leading-tight">
                {analyst.role}
              </p>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 transition cursor-pointer"
              title="Sign Out"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Logout</span>
            </button>
          </div>
        )}
      </div>
    </header>
  );
};

export default Navbar;
