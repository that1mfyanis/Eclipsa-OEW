import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight, Crosshair, Radio, Satellite } from "lucide-react";
import Prism from "@/components/cosmic/Prism";
import SideRays from "@/components/cosmic/SideRays";
import {
  FadeSlideReveal,
  OrbitalMediaStage,
  ShootingStarsLayer,
} from "@/components/landing/MotionShowcase";

const actionClass =
  "group inline-flex items-center gap-2.5 rounded-full border border-[#ff8a00]/80 bg-[#ff8a00] px-7 py-3.5 text-sm font-bold text-[#071016] shadow-[0_0_32px_rgba(255,138,0,0.35)] transition hover:bg-[#ff9e2d] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#ff9e2d]";
const heroActionClass =
  "group inline-flex items-center gap-2.5 rounded-full border border-[#38BDF8]/80 bg-[#38BDF8] px-7 py-3.5 text-sm font-bold text-[#020617] shadow-[0_0_32px_rgba(56,189,248,0.38)] transition hover:bg-[#7DD3FC] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#7DD3FC]";

export default function LandingPage() {
  return (
    <main className="relative overflow-x-clip bg-[#02070b] text-white">
      <section className="relative isolate flex min-h-dvh flex-col items-center justify-center overflow-hidden px-6 text-center">
        <div className="pointer-events-none absolute inset-0 z-0" aria-hidden="true">
          <Prism
            animationType="3drotate"
            timeScale={0.35}
            height={3.5}
            baseWidth={5.5}
            scale={3.6}
            hueShift={0}
            colorFrequency={1}
            colors={["#0EA5E9", "#38BDF8", "#7DD3FC", "#E0F2FE"]}
            saturation={1.3}
            glow={0.95}
            noise={0.04}
            interactive
            className="opacity-80"
          />
          <div className="absolute inset-0">
            <SideRays
              rayColor1="#38BDF8"
              rayColor2="#E0F2FE"
              blend={0.58}
              origin="top-right"
              speed={1.35}
              intensity={1.55}
              spread={2.6}
              density={5}
              sharpness={0.55}
              falloff={1.8}
              glow={0.7}
              saturation={1.08}
              dust={0.1}
              followMouse
              mouseInfluence={0.35}
              intro
              opacity={0.72}
              maxDevicePixelRatio={1.5}
            />
          </div>
          <div
            className="absolute inset-0"
            style={{
              background:
                "radial-gradient(circle at 50% 48%, rgba(2, 7, 11, 0.16) 0%, rgba(2, 7, 11, 0.62) 60%, rgba(2, 7, 11, 0.92) 100%)",
            }}
          />
        </div>

        <div className="relative z-10 flex max-w-4xl flex-col items-center">
          <h1 className="font-display text-[clamp(4.2rem,14vw,10.5rem)] font-bold leading-[0.86] tracking-[-0.06em] text-white drop-shadow-[0_12px_32px_rgba(0,0,0,0.6)]">
            M<span className="text-[#38BDF8]">7</span>ARI9
          </h1>
          <h2 className="mt-5 text-[clamp(1.2rem,3vw,2.25rem)] font-medium tracking-[-0.025em] text-white">
            Wildfire Intelligence &amp; Response
          </h2>
          <p className="mt-3 max-w-2xl text-sm font-light leading-relaxed text-white sm:text-base">
            Satellite wildfire radar and simulated drone reconnaissance for{" "}
            <span className="font-semibold text-[#7DD3FC]">Algeria</span>
          </p>
          <div className="mt-9 flex flex-wrap items-center justify-center gap-3.5">
            <Link href="/cockpit" className={heroActionClass}>
              <span>Entrer au cockpit</span>
              <ArrowUpRight className="h-4 w-4 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
            </Link>
            <Link
              href="/intelligence"
              className="inline-flex items-center gap-2 rounded-full border border-white/25 bg-white/5 px-6 py-3.5 text-sm font-semibold text-white backdrop-blur transition hover:border-[#38BDF8]/60 hover:bg-[#38BDF8]/15"
            >
              <span>Lifecycle Intelligence</span>
              <ArrowUpRight className="h-4 w-4 text-[#7DD3FC]" />
            </Link>
          </div>
        </div>

        <div aria-hidden="true" className="absolute bottom-7 left-1/2 z-10 flex -translate-x-1/2 flex-col items-center gap-2 text-[9px] uppercase tracking-[.3em] text-white/55">
          Explorer
          <span className="h-9 w-px bg-gradient-to-b from-[#38BDF8] to-transparent" />
        </div>
      </section>

      <div className="relative isolate overflow-hidden border-t border-[#38BDF8]/15 bg-[#030812]">
        <ShootingStarsLayer />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 -z-10 opacity-70"
          style={{
            background:
              "radial-gradient(circle at 12% 18%, rgba(56,189,248,.12), transparent 28%), radial-gradient(circle at 88% 52%, rgba(255,138,0,.09), transparent 31%), linear-gradient(180deg, #030812 0%, #050914 52%, #02070b 100%)",
          }}
        />

        <section id="world" className="mx-auto grid min-h-[72vh] max-w-7xl scroll-mt-8 items-center gap-10 px-6 py-20 lg:grid-cols-2 lg:gap-16 lg:px-12 lg:py-28">
          <FadeSlideReveal direction="left" className="order-2 lg:order-1">
            <div className="max-w-xl">
              <p className="font-mono text-[10px] font-medium uppercase tracking-[.3em] text-[#7DD3FC]">01 · Vue planétaire</p>
              <h2 className="mt-4 font-display text-[clamp(2.2rem,5vw,4.5rem)] font-bold leading-[.96] tracking-[-.045em] text-white">Du territoire à la zone critique</h2>
              <p className="mt-6 text-sm leading-relaxed text-white/72 sm:text-base">
                M7ARI9 transforme les observations à l&apos;échelle de l&apos;Algérie en une lecture opérationnelle du risque, du contexte régional jusqu&apos;au foyer actif.
              </p>
              <div className="mt-7 flex flex-wrap gap-x-7 gap-y-3 font-mono text-[11px] uppercase tracking-[.12em] text-white/55">
                <span>Couverture nationale</span><span>Zones protégées</span><span className="text-[#7DD3FC]">Contexte météo</span>
              </div>
            </div>
          </FadeSlideReveal>

          <FadeSlideReveal direction="right" delayMs={100} className="order-1 lg:order-2">
            <OrbitalMediaStage>
              <div className="relative">
                <div aria-hidden="true" className="m7-spin-slow absolute inset-[7%] rounded-full border border-[#38BDF8]/25" />
                <div aria-hidden="true" className="m7-spin-reverse absolute inset-[14%] rounded-full border border-dashed border-white/15" />
                <Image
                  src="/images/landing/planet.png"
                  alt="Vue orbitale de la Terre centrée sur l’Algérie"
                  width={480}
                  height={270}
                  className="relative h-auto w-[min(88vw,600px)] drop-shadow-[0_28px_75px_rgba(56,189,248,.22)]"
                />
              </div>
            </OrbitalMediaStage>
          </FadeSlideReveal>
        </section>

        <section id="drone" className="relative scroll-mt-8 border-y border-white/8">
          <div aria-hidden="true" className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_25%_50%,rgba(56,189,248,.09),transparent_34%)]" />
          <div className="relative mx-auto grid min-h-[72vh] max-w-7xl items-center gap-10 px-6 py-20 lg:grid-cols-2 lg:gap-16 lg:px-12 lg:py-28">
            <FadeSlideReveal direction="left" delayMs={80}>
              <OrbitalMediaStage variant="alt">
                <Image
                  src="/images/landing/drone.png"
                  alt="Drone de reconnaissance Atlas-Recon-X1"
                  width={1200}
                  height={896}
                  className="h-auto w-[min(90vw,620px)] drop-shadow-[0_32px_75px_rgba(0,0,0,.9)]"
                />
              </OrbitalMediaStage>
            </FadeSlideReveal>

            <FadeSlideReveal direction="right">
              <div className="max-w-xl lg:justify-self-end">
                <p className="font-mono text-[10px] font-medium uppercase tracking-[.3em] text-[#7DD3FC]">02 · Reconnaissance aérienne</p>
                <h2 className="mt-4 font-display text-[clamp(2.2rem,5vw,4.5rem)] font-bold leading-[.96] tracking-[-.045em] text-white">Confirmer le feu depuis le terrain</h2>
                <p className="mt-6 text-sm leading-relaxed text-white/72 sm:text-base">
                  Atlas-Recon-X1 cartographie le foyer, transmet le flux caméra et adapte sa route au vent, à l&apos;autonomie et aux zones prioritaires.
                </p>
                <div className="mt-7 flex flex-wrap gap-x-7 gap-y-3 font-mono text-[11px] uppercase tracking-[.12em] text-white/55">
                  <span>Optique + IR</span><span>Flux WebRTC</span><span className="text-[#7DD3FC]">Route adaptative</span>
                </div>
              </div>
            </FadeSlideReveal>
          </div>
        </section>

        <section id="satellite" className="mx-auto grid min-h-[72vh] max-w-7xl scroll-mt-8 items-center gap-10 px-6 py-20 lg:grid-cols-2 lg:gap-16 lg:px-12 lg:py-28">
          <FadeSlideReveal direction="left" className="order-2 lg:order-1">
            <div className="max-w-xl">
              <p className="font-mono text-[10px] font-medium uppercase tracking-[.3em] text-[#ffad42]">03 · Détection orbitale</p>
              <h2 className="mt-4 font-display text-[clamp(2.2rem,5vw,4.5rem)] font-bold leading-[.96] tracking-[-.045em] text-white">Repérer les premiers signaux depuis l&apos;espace</h2>
              <p className="mt-6 text-sm leading-relaxed text-white/72 sm:text-base">
                Les passages orbitaux repèrent les anomalies thermiques, mesurent la puissance radiative et déclenchent la validation terrain avant l&apos;escalade.
              </p>
              <div className="mt-7 flex flex-wrap gap-x-7 gap-y-3 font-mono text-[11px] uppercase tracking-[.12em] text-white/55">
                <span>VIIRS / MODIS</span><span>FRP (MW)</span><span className="text-[#ffad42]">Alerting P2/P3</span>
              </div>
              <Link href="/cockpit" className={`${actionClass} mt-9`}>
                <Radio className="h-4 w-4" />Ouvrir le cockpit
                <ArrowUpRight className="h-4 w-4 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
              </Link>
            </div>
          </FadeSlideReveal>

          <FadeSlideReveal direction="right" delayMs={100} className="order-1 lg:order-2">
            <OrbitalMediaStage>
              <div className="relative">
                <div aria-hidden="true" className="absolute left-1/2 top-1/2 h-52 w-52 -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#ff8a00]/10 blur-3xl" />
                <Image
                  src="/images/landing/satellite.png"
                  alt="Satellite de surveillance thermique Earth-Watch"
                  width={638}
                  height={481}
                  className="relative h-auto w-[min(88vw,560px)] drop-shadow-[0_30px_75px_rgba(0,0,0,.95)]"
                />
              </div>
            </OrbitalMediaStage>
          </FadeSlideReveal>
        </section>

        <footer className="relative border-t border-[#ff8a00]/20 px-6 py-8 text-center font-mono text-[10px] uppercase tracking-[.18em] text-white/45">
          <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-3 sm:flex-row">
            <span>M7ARI9 · Orbital Earth Watch</span>
            <span className="inline-flex items-center gap-2 text-white/60">
              <Crosshair className="h-3.5 w-3.5 text-[#ff8a00]" />Wildfire intelligence for Algeria<Satellite className="h-3.5 w-3.5 text-[#7DD3FC]" />
            </span>
          </div>
        </footer>
      </div>
    </main>
  );
}
