import React from "react";

const ShapChart = ({ drivers = [] }) => {
  if (!drivers.length) {
    return (
      <p className="text-xs text-slate-500">No SHAP drivers available.</p>
    );
  }

  const maxAbs = Math.max(...drivers.map((d) => Math.abs(d.impact)), 0.01);

  return (
    <div className="space-y-2.5">
      {drivers.map((driver, idx) => {
        const isPositive = driver.impact >= 0;
        const widthPct = Math.min(100, Math.max(8, (Math.abs(driver.impact) / maxAbs) * 100));

        return (
          <div key={`${driver.feature}-${idx}`} className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <span className="font-mono text-slate-700">{driver.feature}</span>
              <span className="text-slate-500">
                val: <span className="font-mono text-slate-800">{driver.value}</span>{" "}
                | impact:{" "}
                <span
                  className={`font-mono font-semibold ${
                    isPositive ? "text-red-600" : "text-emerald-600"
                  }`}
                >
                  {isPositive ? `+${driver.impact}` : driver.impact}
                </span>
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className={`h-full rounded-full transition-all ${
                  isPositive ? "bg-red-500" : "bg-emerald-500"
                }`}
                style={{ width: `${widthPct}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
};

export default ShapChart;
