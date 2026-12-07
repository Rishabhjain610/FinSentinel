import React, { createContext, useState } from "react";

export const ServerDataContext = createContext();

const STORAGE_KEY = "finsentinel_analyst";

const ServerContext = ({ children }) => {
  const serverUrl =
    import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api/v1";

  const [analyst, setAnalyst] = useState(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  const loginAnalyst = (analystData) => {
    setAnalyst(analystData);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(analystData));
  };

  const logoutAnalyst = () => {
    setAnalyst(null);
    localStorage.removeItem(STORAGE_KEY);
  };

  const value = {
    serverUrl,
    analyst,
    loginAnalyst,
    logoutAnalyst,
  };

  return (
    <ServerDataContext.Provider value={value}>
      {children}
    </ServerDataContext.Provider>
  );
};

export default ServerContext;
