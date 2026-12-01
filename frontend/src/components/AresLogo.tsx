import React from "react";

interface AresLogoProps {
  size?: "sm" | "md" | "lg";
  showTagline?: boolean;
}

export const AresLogo: React.FC<AresLogoProps> = ({ size = "md", showTagline = false }) => {
  const dim = size === "sm" ? "h-8 w-8" : size === "lg" ? "h-12 w-12" : "h-9 w-9";
  return (
    <div className="flex items-center gap-3">
      <div className={`${dim} relative flex items-center justify-center rounded-xl bg-gradient-to-br from-cyan-500/20 to-blue-600/20 border border-cyan-400/40 shadow-lg shadow-cyan-500/10`}>
        <svg viewBox="0 0 36 36" className="w-6 h-6" aria-hidden="true">
          <circle cx="18" cy="18" r="14" fill="none" stroke="#22d3ee" strokeWidth="1.5" strokeDasharray="4 2" />
          <circle cx="18" cy="18" r="8" fill="none" stroke="#3b82f6" strokeWidth="1.5" />
          <path d="M18 6 L26 26 L18 22 L10 26 Z" fill="#22d3ee" fillOpacity="0.85" />
          <circle cx="18" cy="18" r="2.2" fill="#ef4444" />
        </svg>
      </div>
      <div>
        <div className="flex items-center gap-2">
          <span className="font-bold tracking-wider text-slate-100 text-base">ARES AI</span>
          <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
            OPS v1
          </span>
        </div>
        {showTagline && (
          <p className="text-xs text-slate-400">From Disaster Evidence to Intelligent Rescue</p>
        )}
      </div>
    </div>
  );
};
