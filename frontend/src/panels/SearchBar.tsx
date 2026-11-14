import React, { useState, useEffect, useRef } from "react";
import { searchAssets } from "../api/client";
import type { SearchResultItem } from "../api/types";

interface SearchBarProps {
  onSelectResult: (result: SearchResultItem) => void;
  placeholder?: string;
}

export const SearchBar: React.FC<SearchBarProps> = ({
  onSelectResult,
  placeholder = "Căutare după ID, POD, PT, adresă...",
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

  return (
    <div ref={containerRef} className="relative w-72 md:w-96 text-slate-100">
      <div className="relative flex items-center">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => results.length > 0 && setIsOpen(true)}
          placeholder={placeholder}
          className="w-full bg-slate-950/80 border border-slate-700/80 text-sm rounded-lg pl-3 pr-8 py-1.5 focus:outline-none focus:border-indigo-500 text-slate-200 placeholder-slate-400 shadow-inner"
        />
        {query && (
          <button
            onClick={() => {
              setQuery("");
              setResults([]);
              setIsOpen(false);
            }}
            className="absolute right-2 text-slate-400 hover:text-white text-xs px-1"
          >
            &times;
          </button>
        )}
      </div>

      {/* DROPDOWN RESULTS */}
      {isOpen && (
        <div className="absolute top-10 left-0 right-0 bg-slate-900 border border-slate-700/90 rounded-lg shadow-2xl overflow-hidden z-50 max-h-64 overflow-y-auto">
          {isLoading ? (
            <div className="p-3 text-center text-xs text-slate-400">Căutare în rețea...</div>
          ) : results.length === 0 ? (
            <div className="p-3 text-center text-xs text-slate-400">Niciun rezultat găsit.</div>
          ) : (
            results.map((item) => (
              <div
                key={item.id}
                onClick={() => {
                  onSelectResult(item);
                  setIsOpen(false);
                  setQuery(item.label);
                }}
                className="px-3 py-2 hover:bg-slate-800 cursor-pointer border-b border-slate-800/80 last:border-none flex items-center justify-between text-xs"
              >
                <div className="flex flex-col">
                  <span className="font-medium text-slate-200">{item.label}</span>
                  <span className="text-[10px] text-slate-400 font-mono">ID: {item.id}</span>
                </div>
                <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-950 text-indigo-300 border border-slate-800">
                  {item.kind}
                </span>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
};
