"use client";

import React, { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

export function FadeSlideReveal({
  children,
  delayMs = 0,
  direction = "up",
  className,
}: {
  children: React.ReactNode;
  delayMs?: number;
  direction?: "up" | "left" | "right";
  className?: string;
}) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [shown, setShown] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      const t = window.setTimeout(() => setShown(true), 0);
      return () => window.clearTimeout(t);
    }

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setShown(true);
          observer.disconnect();
        }
      },
      { threshold: 0.16, rootMargin: "0px 0px -40px 0px" }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const hiddenTransform =
    direction === "left"
      ? "-translate-x-10 opacity-0 blur-[6px]"
      : direction === "right"
        ? "translate-x-10 opacity-0 blur-[6px]"
        : "translate-y-10 opacity-0 blur-[6px]";

  return (
    <div
      ref={ref}
      style={{ transitionDelay: `${delayMs}ms` }}
      className={cn(
        "transition-all duration-700 ease-[cubic-bezier(0.22,1,0.36,1)] will-change-transform",
        shown ? "translate-x-0 translate-y-0 opacity-100 blur-0" : hiddenTransform,
        className
      )}
    >
      {children}
    </div>
  );
}

export function OrbitalMediaStage({
  children,
  variant = "primary",
}: {
  children: React.ReactNode;
  variant?: "primary" | "alt";
  glowColor?: string;
}) {
  const [tilt, setTilt] = useState({ rx: 0, ry: 0 });

  return (
    <div
      onMouseMove={(e) => {
        const rect = e.currentTarget.getBoundingClientRect();
        const nx = (e.clientX - rect.left) / Math.max(1, rect.width) - 0.5;
        const ny = (e.clientY - rect.top) / Math.max(1, rect.height) - 0.5;
        setTilt({ rx: -ny * 14, ry: nx * 16 });
      }}
      onMouseLeave={() => setTilt({ rx: 0, ry: 0 })}
      className="relative flex items-center justify-center py-8"
      style={{ perspective: "900px" }}
    >
      {/* Zero-G Floating + Interactive 3D Tilted Media */}
      <div
        className="relative z-10 transition-transform duration-300 ease-out"
        style={{
          transform: `rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg)`,
        }}
      >
        <div className={variant === "alt" ? "m7-float-alt" : "m7-float-slow"}>
          {children}
        </div>
      </div>
    </div>
  );
}

const SHOOTING_STARS = [
  { top: "14%", left: "78%", dur: "6.5s", delay: "0.4s" },
  { top: "28%", left: "92%", dur: "8.2s", delay: "2.3s" },
  { top: "46%", left: "68%", dur: "7.4s", delay: "4.1s" },
  { top: "64%", left: "88%", dur: "9.1s", delay: "1.5s" },
  { top: "82%", left: "74%", dur: "6.9s", delay: "3.7s" },
] as const;

export function ShootingStarsLayer() {
  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
      {SHOOTING_STARS.map((star, idx) => (
        <span
          key={idx}
          className="m7-shooting-star absolute h-[1.5px] w-28 rounded-full bg-gradient-to-r from-white via-[#7DD3FC] to-transparent opacity-0 shadow-[0_0_10px_#38BDF8]"
          style={
            {
              top: star.top,
              left: star.left,
              "--shoot-dur": star.dur,
              "--shoot-delay": star.delay,
            } as React.CSSProperties
          }
        />
      ))}
    </div>
  );
}
