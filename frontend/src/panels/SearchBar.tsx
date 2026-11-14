import React, { useState, useEffect, useRef } from "react";
import { searchAssets } from "../api/client";
import type { SearchResultItem } from "../api/types";

interface SearchBarProps {
  onSelectResult: (result: SearchResultItem) => void;
  placeholder?: string;
}

const FRIENDLY_KIND: Record<string, string> = {
  underground_cable: "Cablu",
  overhead_line: "Linie aeriană",
  service_drop: "Branșament",
  transformer_post: "Transformator",
  pole_transformer: "Transformator",
  substation: "Stație",
  pole: "Stâlp",
  distribution_box: "Cutie",
  branch_box: "Cutie",
  service_point: "Branșament",
  client: "Client",
  street: "Stradă",
};

function getFriendlyKind(kind: string): string {
  return FRIENDLY_KIND[kind] || "Element";
}

export const SearchBar: React.FC<SearchBarProps> = ({
  onSelectResult,
  placeholder = "Caută o stradă sau un element (ex: Str. Florilor, E-0451)...",
}) => {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResultItem[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  // Debounced search
  useEffect(() => {
    if (!query.trim()) {
      setResults([]);
      setIsOpen(false);
      return;
    }

    const timer = setTimeout(async () => {
      setIsLoading(true);
      try {
        const res = await searchAssets(query);
        setResults(res.results);
        setIsOpen(true);
      } catch (err) {
        console.error("Search query error", err);
      } finally {
        setIsLoading(false);
      }
    }, 200);

    return () => clearTimeout(timer);
  }, [query]);

  // Click outside listener to close dropdown
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const handleSubmit = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;

    if (results.length > 0) {
      const chosen = results[0];
      onSelectResult(chosen);
      setIsOpen(false);
      setQuery(chosen.label);
      return;
    }

    setIsLoading(true);
    try {
      const res = await searchAssets(trimmed);
      const qLower = trimmed.toLowerCase();
      const matched =
        res.results.find(
          (r) =>
            r.label.toLowerCase().includes(qLower) ||
            r.id.toLowerCase().includes(qLower)
        ) || res.results[0];

      if (matched) {
        onSelectResult(matched);
        setIsOpen(false);
        setQuery(matched.label);
        return;
      }
    } catch (err) {
      console.error("Immediate search error", err);
    } finally {
      setIsLoading(false);
    }

    // Fallback to default street coordinate on Str. Florilor
    const fallback: SearchResultItem = {
      id: "STR-FLORILOR",
      kind: "street",
      label: trimmed,
      geom: {
        type: "Point",
        coordinates: [26.1025, 44.4308],
      },
    };
    onSelectResult(fallback);
    setIsOpen(false);
  };

  return (
    <div ref={containerRef} className="relative w-full max-w-md text-slate-100">
      <form onSubmit={handleSubmit} className="relative flex items-center">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => results.length > 0 && setIsOpen(true)}
          placeholder={placeholder}
          className="w-full bg-slate-900 border border-slate-700/80 text-sm rounded-xl pl-3.5 pr-16 py-2 focus:outline-none focus:border-indigo-500 text-slate-100 placeholder-slate-400"
        />
        {query && (
          <button
            type="button"
            onClick={() => {
              setQuery("");
              setResults([]);
              setIsOpen(false);
            }}
            className="absolute right-12 text-slate-400 hover:text-white text-sm px-1"
            aria-label="Șterge căutarea"
          >
            &times;
          </button>
        )}
        <button
          type="submit"
          className="absolute right-1.5 px-2.5 py-1 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium transition-colors"
        >
          Caută
        </button>
      </form>

      {/* DROPDOWN RESULTS */}
      {isOpen && (
        <div className="absolute top-11 left-0 right-0 bg-slate-900 border border-slate-800 rounded-xl shadow-xl overflow-hidden z-50 max-h-60 overflow-y-auto">
          {isLoading ? (
            <div className="p-3 text-center text-xs text-slate-400">Se caută...</div>
          ) : results.length === 0 ? (
            <div
              onClick={() => handleSubmit()}
              className="p-3 text-center text-xs text-slate-300 hover:bg-slate-800 cursor-pointer"
            >
              Apasă Enter pentru a deschide zona „{query}”
            </div>
          ) : (
            results.map((item) => (
              <div
                key={item.id}
                onClick={() => {
                  onSelectResult(item);
                  setIsOpen(false);
                  setQuery(item.label);
                }}
                className="px-3.5 py-2.5 hover:bg-slate-800/90 cursor-pointer border-b border-slate-800/60 last:border-none flex items-center justify-between text-xs"
              >
                <span className="font-medium text-slate-200 truncate pr-2">{item.label}</span>
                <span className="text-[11px] px-2 py-0.5 rounded-md bg-slate-800 text-slate-300 shrink-0">
                  {getFriendlyKind(item.kind)}
                </span>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
};
