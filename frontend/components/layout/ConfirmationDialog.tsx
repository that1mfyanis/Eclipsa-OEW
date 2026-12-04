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
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#050711]/75 p-4 backdrop-blur-md"
    >
      <div className="cosmic-glass-elevated w-full max-w-md rounded-2xl">
        <div className="flex items-start justify-between border-b border-[#94A3B8]/13 px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            <div
              className={cn(
                "flex h-8 w-8 items-center justify-center rounded-lg border",
                isCritical
                  ? "border-[#EF4444]/40 bg-[#EF4444]/15 text-[#FCA5A5]"
                  : "border-[#7DD3FC]/30 bg-[#38BDF8]/12 text-[#38BDF8]"
              )}
            >
              <AlertTriangle className="h-4 w-4" />
            </div>
            <div>
              <h3 className="font-display text-[14px] font-medium text-[#E2E8F0]">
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
            className="rounded-lg p-1 text-[#64748B] hover:bg-[#1E2D4B]/45 hover:text-[#E2E8F0]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="px-5 py-4">
          <p className="text-[13px] leading-relaxed text-[#CBD5E1]">
            {pendingConfirmation.description}
          </p>
        </div>

        <div className="flex items-center justify-end gap-2 border-t border-[#94A3B8]/13 px-5 py-3">
          <button
            type="button"
            onClick={clearConfirmation}
            className="cosmic-well rounded-lg px-3.5 py-1.5 text-[12px] font-medium text-[#94A3B8] hover:text-[#E2E8F0]"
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
              "rounded-lg px-4 py-1.5 text-[12px] font-semibold transition-colors",
              isCritical
                ? "bg-[#EF4444] text-white hover:bg-[#DC2626]"
                : "cosmic-btn-primary"
            )}
          >
            {pendingConfirmation.confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
