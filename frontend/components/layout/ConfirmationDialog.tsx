"use client";

import React from "react";
import { AlertTriangle, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { useCommandStore } from "@/store/useCommandStore";

export function ConfirmationDialog() {
  const { pendingConfirmation, clearConfirmation } = useCommandStore();

  if (!pendingConfirmation) return null;

  const isCritical = pendingConfirmation.severity === "critical";

  return (
    <div
      role="dialog"
      aria-modal="true"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#080D14]/80 p-4 backdrop-blur-xs"
    >
      <div className="w-full max-w-md rounded-lg border border-[#253347] bg-[#101925] shadow-2xl">
        <div className="flex items-start justify-between border-b border-[#253347] px-4 py-3">
          <div className="flex items-center gap-2.5">
            <div
              className={cn(
                "flex h-8 w-8 items-center justify-center rounded-md border",
                isCritical
                  ? "border-[#EF4444]/40 bg-[#EF4444]/15 text-[#EF4444]"
                  : "border-[#F59E0B]/40 bg-[#F59E0B]/15 text-[#F59E0B]"
              )}
            >
              <AlertTriangle className="h-4 w-4" />
            </div>
            <div>
              <h3 className="text-[14px] font-semibold text-[#F1F5F9]">
                {pendingConfirmation.title}
              </h3>
              <p className="text-[11px] text-[#94A3B8]">
                Operator action confirmation required
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={clearConfirmation}
            aria-label="Close dialog"
            className="rounded p-1 text-[#64748B] hover:bg-[#141F2D] hover:text-[#F1F5F9]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="px-4 py-3.5">
          <p className="text-[13px] leading-relaxed text-[#CBD5E1]">
            {pendingConfirmation.description}
          </p>
        </div>

        <div className="flex items-center justify-end gap-2 border-t border-[#253347] bg-[#0B111B]/60 px-4 py-3">
          <button
            type="button"
            onClick={clearConfirmation}
            className="rounded-md border border-[#253347] bg-[#141F2D] px-3 py-1.5 text-[12px] font-medium text-[#94A3B8] hover:text-[#F1F5F9]"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={() => {
              pendingConfirmation.onConfirm();
              clearConfirmation();
            }}
            className={cn(
              "rounded-md px-3.5 py-1.5 text-[12px] font-semibold text-white transition-colors",
              isCritical
                ? "bg-[#EF4444] hover:bg-[#DC2626]"
                : "bg-[#22C55E] text-[#080D14] hover:bg-[#16A34A]"
            )}
          >
            {pendingConfirmation.confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
