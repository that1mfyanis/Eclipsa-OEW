import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "FORESTGUARD — Wildfire Intelligence Command Center | Algeria",
  description:
    "Geospatial wildfire monitoring, satellite thermal detection, fire spread forecasting, and threat assessment command center for Northern Algeria.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} dark h-full antialiased`}
    >
      <body className="min-h-full bg-[#080D14] text-[#F1F5F9] selection:bg-[#22C55E]/25 selection:text-[#F1F5F9]">
        {children}
      </body>
    </html>
  );
}
