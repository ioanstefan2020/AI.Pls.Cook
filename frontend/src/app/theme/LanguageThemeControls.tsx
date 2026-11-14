import React from "react";
import type { Language } from "./i18n";
import type { ThemeMode } from "./theme";

interface LanguageThemeControlsProps {
  language: Language;
  onToggleLanguage: () => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
}

export const LanguageThemeControls: React.FC<LanguageThemeControlsProps> = ({
  language,
  onToggleLanguage,
  theme,
  onToggleTheme,
}) => {
  return (
    <div className="flex items-center gap-1.5 bg-slate-950/80 p-0.5 rounded-lg border border-slate-700 text-xs">
      {/* RO / EN LANGUAGE TOGGLE */}
      <button
        onClick={onToggleLanguage}
        className="px-2 py-0.5 rounded font-mono font-bold text-[11px] text-slate-300 hover:text-white hover:bg-slate-800 transition-colors"
        title="Schimbă limba (RO / EN)"
      >
        {language === "ro" ? "🇷🇴 RO" : "🇬🇧 EN"}
      </button>

      <span className="text-slate-600">|</span>

      {/* THEME TOGGLE */}
      <button
        onClick={onToggleTheme}
        className="px-1.5 py-0.5 rounded text-xs text-slate-300 hover:text-white hover:bg-slate-800 transition-colors"
        title="Schimbă tema (Dark / Light)"
      >
        {theme === "dark" ? "🌙" : "☀️"}
      </button>
    </div>
  );
};
