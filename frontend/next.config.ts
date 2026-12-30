
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  basePath: process.env.PAGES_BUILD === "1" ? "/AI-Document-QA-Assistant" : "",
  trailingSlash: process.env.PAGES_BUILD === "1",
  output: process.env.PAGES_BUILD === "1" ? "export" : process.env.BUILD_STANDALONE === "1" ? "standalone" : undefined,
  env: { NEXT_PUBLIC_SAMPLE_MODE: process.env.PAGES_BUILD === "1" ? "true" : "false" },
  turbopack: {
    root: process.cwd(),
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
