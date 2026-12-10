import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactCompiler: true,
  turbopack: {
    resolveAlias: {
      // The browser only needs America/New_York; the default build ships ~1 MB of every zone.
      // shortcut: this build's DST data ends after 2030, swap to a newer moment-timezone build (or Intl) before then.
      "moment-timezone": {
        browser: "moment-timezone/builds/moment-timezone-with-data-10-year-range",
      },
    },
  },
};

export default nextConfig;
