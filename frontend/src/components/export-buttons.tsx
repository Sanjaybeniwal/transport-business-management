"use client";

import React from "react";
import { FileSpreadsheet, FileText } from "lucide-react";
import { Button } from "@/components/ui/button";

export function FilteredExportButtons({
  onExcel,
  onPdf,
  disabled = false,
}: {
  onExcel: () => void;
  onPdf: () => void;
  disabled?: boolean;
}) {
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <Button
        type="button"
        variant="outline"
        size="sm"
        disabled={disabled}
        onClick={onExcel}
        className="border-emerald-200 bg-emerald-50/70 text-emerald-800 hover:bg-emerald-100"
      >
        <FileSpreadsheet className="mr-1.5 h-3.5 w-3.5" />
        Excel
      </Button>
      <Button
        type="button"
        variant="outline"
        size="sm"
        disabled={disabled}
        onClick={onPdf}
        title="Open PDF in new tab"
      >
        <FileText className="mr-1.5 h-3.5 w-3.5" />
        PDF
      </Button>
    </div>
  );
}
