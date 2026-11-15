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

/** Enter opens a result only when it is unambiguous: an exact id/label match, or the only result. */
export function pickResult(
  results: SearchResultItem[],
  query: string
): SearchResultItem | undefined {
  const q = query.trim().toLowerCase();
  const exact = results.find(
    (r) => r.id.toLowerCase() === q || r.label.toLowerCase() === q
  );
  if (exact) return exact;
  return results.length === 1 ? results[0] : undefined;
}

export const SearchBar: React.FC<SearchBarProps> = ({
  onSelectResult,
  placeholder = "Caută stradă sau cod (ex: Str. Florilor, E-0451)",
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
      const chosen = pickResult(results, trimmed);
      if (!chosen) {
        // Several matches and none is exact: let the user pick from the list.
        setIsOpen(true);
        return;
      }
      onSelectResult(chosen);
      setIsOpen(false);
      setQuery(chosen.label);
      return;
    }

    setIsLoading(true);
    try {
      const res = await searchAssets(trimmed);
      const matched = pickResult(res.results, trimmed);
      if (!matched && res.results.length > 1) {
        setResults(res.results);
        setIsOpen(true);
        return;
      }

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
    <div ref={containerRef} className="relative w-full max-w-2xl text-[#1D1D1F]">
      <form
        onSubmit={handleSubmit}
        className="relative flex items-center bg-white text-[#1D1D1F] border border-[#D2D2D7] rounded-2xl shadow-[0_6px_24px_rgba(0,0,0,0.05)] focus-within:border-[#0071E3] focus-within:ring-4 focus-within:ring-[#0071E3]/15 transition-all"
      >
        <span className="pl-4 pr-2 text-[#86868B] flex items-center pointer-events-none">
          <svg
            className="w-5 h-5"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
          </svg>
        </span>
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => results.length > 0 && setIsOpen(true)}
          placeholder={placeholder}
          className="w-full bg-transparent text-base py-3.5 md:py-4 pl-2 pr-28 truncate focus:outline-none text-[#1D1D1F] placeholder-[#86868B]"
        />
        {query && (
          <button
            type="button"
            onClick={() => {
              setQuery("");
              setResults([]);
              setIsOpen(false);
            }}
            className="absolute right-24 w-6 h-6 rounded-full bg-[#E5E5EA] hover:bg-[#D2D2D7] text-[#6E6E73] flex items-center justify-center text-sm transition-colors"
            aria-label="Șterge căutarea"
          >
            &times;
          </button>
        )}
        <button
          type="submit"
          className="absolute right-2.5 px-4 py-2 rounded-xl bg-[#1D1D1F] hover:bg-[#333336] text-white text-sm font-medium transition-colors flex items-center gap-1.5"
        >
          <span>Caută</span>
          <span className="text-[#86868B] text-xs">↵</span>
        </button>
      </form>

      {/* DROPDOWN RESULTS */}
      {isOpen && (
        <div className="absolute top-16 left-0 right-0 bg-white/95 backdrop-blur-xl border border-[#E5E5EA] rounded-2xl shadow-[0_16px_40px_rgba(0,0,0,0.08)] overflow-hidden z-50 max-h-72 overflow-y-auto">
          {isLoading ? (
            <div className="p-5 text-center text-sm text-[#6E6E73]">Se caută...</div>
          ) : results.length === 0 ? (
            <div
              onClick={() => handleSubmit()}
              className="p-5 text-center text-sm text-[#1D1D1F] hover:bg-[#F5F5F7] cursor-pointer transition-colors"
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
                className="px-5 py-3.5 hover:bg-[#F5F5F7] cursor-pointer border-b border-[#E5E5EA]/70 last:border-none flex items-center justify-between text-sm transition-colors"
              >
                <span className="font-medium text-[#1D1D1F] truncate pr-3">{item.label}</span>
                <span className="text-xs px-3 py-1 rounded-full bg-[#F5F5F7] border border-[#E5E5EA] text-[#6E6E73] shrink-0">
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
