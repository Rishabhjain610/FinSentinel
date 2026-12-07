import React, { createContext, useContext, useEffect, useState } from "react";
import axios from "axios";
import { ServerDataContext } from "./ServerDataContext.jsx";

export const AlertDataContext = createContext();

const AlertContext = ({ children }) => {
  const { serverUrl } = useContext(ServerDataContext);
  const [alerts, setAlerts] = useState([]);
  const [loadingAlerts, setLoadingAlerts] = useState(true);

  const getAlerts = async () => {
    setLoadingAlerts(true);
    try {
      const res = await axios.get(`${serverUrl}/transactions/alerts`);
      setAlerts(Array.isArray(res.data) ? res.data : []);
    } catch (err) {
      console.error("Failed to fetch alerts:", err);
    } finally {
      setLoadingAlerts(false);
    }
  };

  useEffect(() => {
    getAlerts();
  }, [serverUrl]);

  const value = {
    alerts,
    setAlerts,
    loadingAlerts,
    getAlerts,
  };

  return (
    <AlertDataContext.Provider value={value}>
      {children}
    </AlertDataContext.Provider>
  );
};

export default AlertContext;
