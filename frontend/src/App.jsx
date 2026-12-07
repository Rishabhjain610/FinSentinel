import React, { useContext } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import Navbar from "./components/Navbar.jsx";
import AlertContext from "./context/AlertDataContext.jsx";
import ServerContext, { ServerDataContext } from "./context/ServerDataContext.jsx";
import Home from "./pages/Home.jsx";
import Investigate from "./pages/Investigate.jsx";
import Login from "./pages/Login.jsx";
import Reports from "./pages/Reports.jsx";

const AppRoutes = () => {
  const { analyst } = useContext(ServerDataContext);

  if (!analyst) {
    return (
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  return (
    <AlertContext>
      <div className="min-h-screen bg-slate-50 text-slate-900">
        <Navbar />
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="/investigate/:alertId" element={<Investigate />} />
            <Route path="/login" element={<Navigate to="/" replace />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </AlertContext>
  );
};

const App = () => {
  return (
    <ServerContext>
      <AppRoutes />
    </ServerContext>
  );
};

export default App;
