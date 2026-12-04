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
  title: "M7ARI9 — Orbital Wildfire Intelligence",
  description:
    "Astronomical-grade orbital wildfire intelligence, spread modeling, and UAV reconnaissance command center for Northern Algeria.",
  icons: {
    icon: [{ url: "/images/logo.svg", type: "image/svg+xml" }],
    shortcut: "/images/logo.svg",
  },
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
      <body className="relative min-h-full bg-[#050711] text-white selection:bg-[#38BDF8]/25 selection:text-white">
        <CosmicBackdrop />
        <div className="relative z-10 min-h-screen">{children}</div>
      </body>
    </html>
  );
}
