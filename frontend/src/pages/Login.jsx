import React, { useContext, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Lock, Mail, ShieldAlert } from "lucide-react";
import { ServerDataContext } from "../context/ServerDataContext.jsx";

const Login = () => {
  const { loginAnalyst } = useContext(ServerDataContext);
  const navigate = useNavigate();

  const [email, setEmail] = useState("analyst@finsentinel.in");
  const [password, setPassword] = useState("sentinel@2026");
  const [error, setError] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();
    setError("");
    if (!email.trim() || !password.trim()) {
      setError("Please enter both analyst email and password.");
      return;
    }
    const displayName = email.split("@")[0].replace(/[._-]/g, " ");
    loginAnalyst({
      email: email.trim(),
      name: displayName.charAt(0).toUpperCase() + displayName.slice(1),
      role: "AML Compliance Officer",
    });
    navigate("/");
  };

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
        <div className="flex items-center gap-3 mb-6">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-900 text-white">
            <ShieldAlert className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-slate-900">FinSentinel</h1>
            <p className="text-xs text-slate-500">
              AML Compliance &amp; SAR Workstation
            </p>
          </div>
        </div>

        <div className="mb-6">
          <h2 className="text-base font-semibold text-slate-900">
            Sign in to continue
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Review flagged transactions, RBI policy rules, and SAR drafts.
          </p>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1.5">
              Analyst Email
            </label>
            <div className="relative">
              <Mail className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="analyst@finsentinel.in"
                className="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1.5">
              Password
            </label>
            <div className="relative">
              <Lock className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter password"
                className="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none"
              />
            </div>
          </div>

          <button
            type="submit"
            className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 transition cursor-pointer"
          >
            Sign In
          </button>
        </form>

        <p className="mt-6 border-t border-slate-100 pt-4 text-center text-[11px] text-slate-500">
          PMLA &amp; RBI KYC Compliance Portal
        </p>
      </div>
    </div>
  );
};

export default Login;
