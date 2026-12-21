"use client";

import React, { useMemo, useRef, useState } from "react";
import { ChevronDown } from "lucide-react";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

export interface SuggestionOption<T = unknown> {
  id: string;
  label: string;
  sublabel?: string;
  badge?: string;
  raw: T;
}

interface SuggestionInputProps<T> {
  value: string;
  onChange: (value: string) => void;
  options: SuggestionOption<T>[];
  onSelectOption?: (option: SuggestionOption<T>) => void;
  placeholder?: string;
  required?: boolean;
  disabled?: boolean;
  uppercase?: boolean;
  className?: string;
  emptyText?: string;
}

/**
 * Searchable combobox input allowing both picking saved masters (Vehicle / Party)
 * with visible metadata and freely typing a new entry.
 */
export function SuggestionInput<T>({
  value,
  onChange,
  options,
  onSelectOption,
  placeholder,
  required,
  disabled,
  uppercase = false,
  className,
  emptyText = "No matching saved record (new entry will be used)",
}: SuggestionInputProps<T>) {
  const [open, setOpen] = useState(false);
  const blurTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const filtered = useMemo(() => {
    const q = value.trim().toLowerCase();
    if (!q) return options.slice(0, 40);
    return options
      .filter(
        (opt) =>
          opt.label.toLowerCase().includes(q) ||
          (opt.sublabel && opt.sublabel.toLowerCase().includes(q))
      )
      .slice(0, 40);
  }, [options, value]);

  function handleFocus() {
    if (blurTimer.current) clearTimeout(blurTimer.current);
    setOpen(true);
  }

  function handleBlur() {
    blurTimer.current = setTimeout(() => setOpen(false), 160);
  }

  function pick(opt: SuggestionOption<T>) {
    if (blurTimer.current) clearTimeout(blurTimer.current);
    onChange(opt.label);
    onSelectOption?.(opt);
    setOpen(false);
  }

  return (
    <div className={cn("relative", className)}>
      <div className="relative flex items-center">
        <Input
          value={value}
          onChange={(e) => {
            const next = uppercase ? e.target.value.toUpperCase() : e.target.value;
            onChange(next);
            if (!open) setOpen(true);
          }}
          onFocus={handleFocus}
          onBlur={handleBlur}
          placeholder={placeholder}
          required={required}
          disabled={disabled}
          autoComplete="off"
          className="pr-8"
        />
        <button
          type="button"
          tabIndex={-1}
          disabled={disabled}
          onMouseDown={(e) => {
            e.preventDefault();
            if (blurTimer.current) clearTimeout(blurTimer.current);
            setOpen((prev) => !prev);
          }}
          className="absolute right-1.5 flex h-6 w-6 items-center justify-center rounded text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          aria-label="Toggle suggestions"
        >
          <ChevronDown className="h-3.5 w-3.5" />
        </button>
      </div>

      {open && (
        <div className="absolute left-0 right-0 top-full z-50 mt-1 max-h-56 overflow-y-auto rounded-lg border border-slate-200 bg-white py-1 shadow-lg">
          {filtered.length === 0 ? (
            <div className="px-3 py-2 text-xs text-slate-500">{emptyText}</div>
          ) : (
            filtered.map((opt) => (
              <button
                key={opt.id}
                type="button"
                onMouseDown={(e) => {
                  e.preventDefault();
                  pick(opt);
                }}
                className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs hover:bg-blue-50"
              >
                <div className="min-w-0">
                  <div className="truncate font-semibold text-slate-900">
                    {opt.label}
                  </div>
                  {opt.sublabel && (
                    <div className="truncate text-[11px] text-slate-500">
                      {opt.sublabel}
                    </div>
                  )}
                </div>
                {opt.badge && (
                  <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                    {opt.badge}
                  </span>
                )}
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
}
