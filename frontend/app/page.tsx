import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import Prism from "@/components/cosmic/Prism";

export default function LandingPage() {
  return (
    <main className="relative isolate flex min-h-dvh flex-col items-center justify-center overflow-hidden bg-[#02070b] px-6 text-center text-white">
      <div className="pointer-events-none absolute inset-0 z-0" aria-hidden="true">
        <Prism
          animationType="3drotate"
          timeScale={0.35}
          height={3.5}
          baseWidth={5.5}
          scale={3.6}
          hueShift={0}
          colorFrequency={1}
          colors={["#ff8a00", "#ef3e2f", "#f6d583", "#38bdf8"]}
          saturation={1.3}
          glow={0.95}
          noise={0.04}
          interactive
          className="opacity-80"
        />
        <div
          className="absolute inset-0"
          style={{
            background:
              "radial-gradient(circle at 50% 48%, rgba(2, 7, 11, 0.16) 0%, rgba(2, 7, 11, 0.62) 60%, rgba(2, 7, 11, 0.92) 100%)",
          }}
        />
      </div>

      <section className="relative z-10 flex max-w-4xl flex-col items-center">
        <h1 className="font-display text-[clamp(4.2rem,14vw,10.5rem)] font-bold leading-[0.86] tracking-[-0.06em] text-white drop-shadow-[0_12px_32px_rgba(0,0,0,0.6)]">
          M<span className="text-[#ff8a00]">7</span>ARI9
        </h1>

        <h2 className="mt-5 text-[clamp(1.2rem,3vw,2.25rem)] font-medium tracking-[-0.025em] text-white">
          Wildfire Intelligence &amp; Response
        </h2>

        <p className="mt-3 max-w-2xl text-sm font-light leading-relaxed text-white sm:text-base">
          Satellite wildfire radar and simulated drone reconnaissance for{" "}
          <span className="font-semibold text-[#ff9611]">Algeria</span>
        </p>

        <div className="mt-9">
          <Link
            href="/cockpit"
            className="group inline-flex items-center gap-2.5 rounded-full border border-[#ff8a00]/80 bg-[#ff8a00] px-7 py-3.5 text-sm font-bold text-[#071016] shadow-[0_0_32px_rgba(255,138,0,0.35)] transition hover:bg-[#ff9e2d] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#ff9e2d]"
          >
            <span>Entrer au cockpit</span>
            <ArrowUpRight className="h-4 w-4 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
          </Link>
        </div>
      </section>
    </main>
  );
}
