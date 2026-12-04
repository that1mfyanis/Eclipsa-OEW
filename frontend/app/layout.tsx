import type { Metadata } from "next";
import localFont from "next/font/local";
import { CosmicBackdrop } from "@/components/cosmic/CosmicBackdrop";
import "./globals.css";

const gotham = localFont({
  src: [
    { path: "./fonts/Gotham-Light.otf", weight: "300", style: "normal" },
    { path: "./fonts/Gotham-Book.otf", weight: "400", style: "normal" },
    { path: "./fonts/Gotham-BookItalic.otf", weight: "400", style: "italic" },
    { path: "./fonts/Gotham-Medium.otf", weight: "500", style: "normal" },
    { path: "./fonts/Gotham-Bold.otf", weight: "700", style: "normal" },
  ],
  variable: "--font-gotham",
  display: "swap",
});

export const metadata: Metadata = {
  title: "OEW — Orbital Early Warning | Deep Space Observatory & Wildfire Command",
  description:
    "Astronomical-grade orbital wildfire intelligence, spread modeling, and UAV reconnaissance command center for Northern Algeria.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="fr"
      className={`${gotham.variable} dark h-full antialiased`}
    >
      <body className="relative min-h-full bg-[#050711] text-[#E2E8F0] selection:bg-[#38BDF8]/25 selection:text-[#E2E8F0]">
        <CosmicBackdrop />
        <div className="relative z-10 min-h-screen">{children}</div>
      </body>
    </html>
  );
}
