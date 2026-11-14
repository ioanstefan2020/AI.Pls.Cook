export type ThemeMode = "dark" | "light";

export interface ThemeStyles {
  background: string;
  headerBg: string;
  cardBg: string;
  border: string;
  textPrimary: string;
  textSecondary: string;
}

export const THEMES: Record<ThemeMode, ThemeStyles> = {
  dark: {
    background: "bg-slate-900",
    headerBg: "bg-slate-800/90",
    cardBg: "bg-slate-950/80",
    border: "border-slate-700/60",
    textPrimary: "text-slate-100",
    textSecondary: "text-slate-400",
  },
  light: {
    background: "bg-slate-100",
    headerBg: "bg-white/95",
    cardBg: "bg-white",
    border: "border-slate-300",
    textPrimary: "text-slate-900",
    textSecondary: "text-slate-600",
  },
};
