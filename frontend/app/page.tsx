import Link from "next/link";
import { ArrowUpRight, Flame, MapPin, Satellite } from "lucide-react";

function OrbitMark() {
  return (
    <svg viewBox="0 0 64 44" className="h-8 w-12" aria-hidden="true">
      <ellipse cx="31" cy="22" rx="25" ry="10" fill="none" stroke="currentColor" strokeWidth="1.8" transform="rotate(-22 31 22)" />
      <ellipse cx="31" cy="22" rx="10" ry="19" fill="none" stroke="currentColor" strokeWidth="1.3" transform="rotate(48 31 22)" opacity=".7" />
      <circle cx="31" cy="22" r="3.5" fill="currentColor" />
    </svg>
  );
}

function AlgeriaSignal() {
  return (
    <div className="m7-side-visual absolute left-[4%] top-[34%] hidden w-[18%] max-w-[210px] lg:block" aria-hidden="true">
      <svg viewBox="0 0 190 190" className="w-full overflow-visible">
        <path d="M34 44 82 30l39 11 11 19-7 16 17 16-11 22 17 18-31 19-15 17-28-10-24-18-31-20 2-33 18-9-9-20Z" fill="rgba(12,20,27,.62)" stroke="#ff8a00" strokeWidth="1.3" />
        <circle cx="86" cy="82" r="5" fill="#ff9b22" className="m7-pulse" />
        <circle cx="86" cy="82" r="11" fill="none" stroke="#ff8a00" opacity=".25" />
        <path d="M86 87v14" stroke="#ff8a00" strokeWidth="3" strokeLinecap="round" />
      </svg>
    </div>
  );
}

function OrbitalSatellite() {
  return (
    <div className="m7-side-visual absolute right-[4%] top-[13%] hidden w-[21%] max-w-[240px] rotate-[19deg] lg:block" aria-hidden="true">
      <svg viewBox="0 0 250 150" className="w-full">
        <g fill="none" stroke="#e9edf0" strokeWidth="1.2" opacity=".92">
          <path d="m92 54 55 42m-47-55 55 42" />
          <rect x="105" y="49" width="39" height="51" rx="12" fill="rgba(14,24,31,.9)" />
          <path d="M116 42h18v13h-18zm-7 63h33m-17-6v23" />
          <path d="m91 57-65-22 14-33 67 36Zm62 30 67 34 17-32-72-27Z" />
          <path d="M37 10 95 31M31 20l61 21M47 5 35 35M63 10 51 40M79 15 67 45M219 92l-56-21m63 32-61-23m52 3-15 34m-3-41-15 33m-3-41-15 32" opacity=".55" />
        </g>
        <path d="m125 123-43 82h92Z" fill="url(#beam)" opacity=".35" />
        <defs><linearGradient id="beam" x1="125" y1="123" x2="125" y2="205" gradientUnits="userSpaceOnUse"><stop stopColor="#ff8a00" stopOpacity=".75" /><stop offset="1" stopColor="#ff8a00" stopOpacity="0" /></linearGradient></defs>
      </svg>
    </div>
  );
}

function FireRadar() {
  return (
    <div className="m7-side-visual absolute bottom-[20%] right-[2.5%] hidden aspect-square w-[19%] max-w-[220px] items-center justify-center lg:flex" aria-hidden="true">
      <div className="absolute inset-0 rounded-full border border-[#ff8a00]/45" />
      <div className="absolute inset-[18%] rounded-full border border-[#ff8a00]/35" />
      <div className="absolute inset-[36%] rounded-full border border-[#ff8a00]/25" />
      <div className="absolute left-1/2 top-0 h-full w-px bg-[#ff8a00]/35" />
      <div className="absolute left-0 top-1/2 h-px w-full bg-[#ff8a00]/35" />
      <div className="m7-radar-sweep absolute inset-0 rounded-full" />
      <Flame className="relative h-[27%] w-[27%] fill-[#ef3e2f] text-[#ff634d] drop-shadow-[0_0_14px_rgba(239,62,47,.72)]" />
      <span className="m7-pulse absolute bottom-[34%] right-[22%] h-3 w-3 rounded-full border-2 border-[#ff5b42] bg-[#d82722] shadow-[0_0_12px_#ff3b30]" />
    </div>
  );
}

export default function LandingPage() {
  return (
    <main className="m7-landing relative isolate min-h-dvh overflow-hidden bg-[#02070b] text-white">
      <div className="m7-stars absolute inset-0" aria-hidden="true" />
      <div className="m7-earth absolute left-1/2 top-[76%] -z-0 aspect-square w-[124vw] -translate-x-1/2 rounded-full" aria-hidden="true" />

      <header className="relative z-20 flex h-[76px] items-center justify-between border-b border-[#ff8a00]/75 px-5 sm:px-8 lg:px-12">
        <div className="absolute bottom-[-1px] left-0 h-[2px] w-[46%] bg-[#ff8a00] after:absolute after:-right-10 after:-top-3 after:h-6 after:w-12 after:skew-x-[-42deg] after:border-r-2 after:border-t-2 after:border-[#ff8a00]" />
        <div className="flex min-w-0 items-center gap-4">
          <span className="shrink-0 text-[#ff980f]"><OrbitMark /></span>
          <span className="h-8 w-px bg-[#ff8a00]" />
          <p className="truncate text-[11px] font-medium tracking-tight text-[#dce3e8] sm:text-sm">Eclipsa Hackathon <span className="text-[#ff9a11]">— Track 02:</span> Orbital Earth-Watch</p>
        </div>
        <p className="hidden items-center gap-3 text-xs italic text-[#d6d9dc] md:flex">Presented by <span className="h-6 w-px bg-white/60" /><span className="text-base font-bold not-italic text-[#ff9411]">AstroTech</span></p>
      </header>

      <AlgeriaSignal />
      <OrbitalSatellite />
      <FireRadar />

      <section className="relative z-10 mx-auto flex min-h-[calc(100dvh-148px)] max-w-5xl flex-col items-center justify-center px-5 pb-28 pt-16 text-center sm:pb-36">
        <div className="m7-orbit relative mb-2">
          <div className="absolute left-[7%] top-[35%] z-10 flex h-[clamp(2.8rem,7vw,5.6rem)] w-[clamp(2.8rem,7vw,5.6rem)] items-center justify-center rounded-full bg-[#081118] shadow-[inset_0_0_20px_rgba(0,0,0,.9)]">
            <Satellite className="h-1/2 w-1/2 rotate-[-32deg] text-white" />
          </div>
          <h1 className="relative z-10 font-display text-[clamp(4.3rem,15vw,11.5rem)] font-bold leading-[.82] tracking-[-.075em] text-[#f6f7f8] drop-shadow-[0_8px_18px_rgba(0,0,0,.55)]">
            M<span className="text-[#ff8a00]">7</span>ARI9
          </h1>
        </div>

        <div className="flex w-full max-w-[690px] items-center gap-4 sm:gap-6">
          <span className="h-px flex-1 bg-gradient-to-r from-transparent to-white" />
          <Flame className="h-8 w-8 fill-[#ef3e2f] text-[#ff5940]" />
          <span className="h-px flex-1 bg-gradient-to-l from-transparent to-white" />
        </div>

        <h2 className="mt-3 text-[clamp(1.15rem,3.1vw,2.45rem)] font-medium tracking-[-.035em] text-[#f4f5f6]">Wildfire Intelligence &amp; Response</h2>
        <p className="mt-4 max-w-3xl text-sm italic leading-relaxed text-[#d6d9dc] sm:text-lg">Satellite wildfire radar and simulated drone reconnaissance for <strong className="font-bold text-[#ff9611]">Algeria</strong></p>

        <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
          <Link href="/cockpit" className="group inline-flex items-center gap-3 border border-[#ff8a00] bg-[#ff8a00] px-6 py-3 text-sm font-bold text-[#071016] shadow-[0_0_28px_rgba(255,138,0,.2)] transition hover:bg-[#ff9e2d] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#ff9e2d]">
            <MapPin className="h-4 w-4" />Entrer au cockpit<ArrowUpRight className="h-4 w-4 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
          </Link>
          <Link href="/workspace" className="inline-flex items-center gap-2 border border-white/35 bg-black/25 px-5 py-3 text-sm font-medium text-[#e8edf0] backdrop-blur-sm transition hover:border-[#ff8a00]/75 hover:text-[#ffad42] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#ff9e2d]">Centre d’analyse</Link>
        </div>
      </section>

      <footer className="absolute inset-x-0 bottom-0 z-20 flex h-[72px] items-center justify-between border-t border-[#ff8a00]/80 bg-[#02070b]/80 px-5 text-[10px] text-[#d7dce0] backdrop-blur-sm sm:px-8 sm:text-xs lg:px-12">
        <div className="absolute left-0 top-0 h-[2px] w-[29%] bg-[#ff8a00] after:absolute after:-right-9 after:-top-3 after:h-6 after:w-11 after:skew-x-[42deg] after:border-r-2 after:border-t-2 after:border-[#ff8a00]" />
        <p>UI Design File v1.0 <span className="mx-3 text-white/50">|</span> <strong className="text-[#ff970f]">M7ARI9</strong></p>
        <p className="hidden text-right text-white/55 sm:block">EARTH WATCH / FIRE INTELLIGENCE / UAV RECON</p>
        <div className="absolute bottom-0 right-0 flex h-6 gap-1 overflow-hidden">
          <span className="h-8 w-10 -skew-x-[42deg] bg-[#ff9b18]" /><span className="h-8 w-10 -skew-x-[42deg] bg-[#ff5e32]" /><span className="h-8 w-10 -skew-x-[42deg] bg-[#d52f2f]" />
        </div>
      </footer>
    </main>
  );
}
