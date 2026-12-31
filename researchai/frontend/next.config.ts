import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Silence monorepo root detection warning
  turbopack: {
    root: __dirname,
  },
  // Allow HMR from WSL virtual switch IP (172.29.x.x range)
  allowedDevOrigins: ["172.29.128.1"],
};

export default nextConfig;
