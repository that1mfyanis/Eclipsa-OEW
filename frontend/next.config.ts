import type { NextConfig } from "next";
import { networkInterfaces } from "node:os";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";
const DRONE_BACKEND_URL =
  process.env.DRONE_BACKEND_URL ?? "http://127.0.0.1:8001";

const detectedLanOrigins = Object.values(networkInterfaces())
  .flatMap((entries) => entries ?? [])
  .filter((entry) => entry.family === "IPv4" && !entry.internal)
  .map((entry) => entry.address);
const configuredDevOrigins = (process.env.NEXT_ALLOWED_DEV_ORIGINS ?? "")
  .split(",")
  .map((origin) => origin.trim())
  .filter(Boolean);

const nextConfig: NextConfig = {
  /* config options here */
  allowedDevOrigins: ["127.0.0.1", ...detectedLanOrigins, ...configuredDevOrigins],
  cacheComponents: true,
  partialPrefetching: true,
  async rewrites() {
    return [
      {
        source: "/backend/:path*",
        destination: `${BACKEND_URL}/:path*`,
      },
      {
        source: "/drone-api/:path*",
        destination: `${DRONE_BACKEND_URL}/:path*`,
      },
    ];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
