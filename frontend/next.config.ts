import type { NextConfig } from 'next';

const BACKEND = process.env.BACKEND_URL || 'http://127.0.0.1:8000';

const securityHeaders = [
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'Referrer-Policy', value: 'no-referrer' },
  { key: 'X-Frame-Options', value: 'DENY' },
  // microphone only for this origin; camera/geolocation never used
  { key: 'Permissions-Policy', value: 'microphone=(self), camera=(), geolocation=(), payment=()' },
];

// Production only: the dev server needs eval for hot reload. Inline scripts are Next's bootstrap;
// blob: covers recorded audio and downloads; no third-party origin is ever contacted.
const CSP = [
  "default-src 'self'",
  // wasm-unsafe-eval permits WebAssembly compilation only (drei's meshopt glTF decoder), not JS eval
  "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "media-src 'self' blob:",
  "font-src 'self'",
  "connect-src 'self'",
  "worker-src 'self' blob:",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join('; ');
if (process.env.NODE_ENV === 'production') securityHeaders.push({ key: 'Content-Security-Policy', value: CSP });

const config: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  output: 'standalone',
  // a separate build dir lets the e2e stack run next to the dev server
  distDir: process.env.NEXT_DIST_DIR || '.next',
  transpilePackages: ['three'],
  // the browser only ever talks to this origin; /api is proxied to FastAPI so the session cookie stays first-party
  async rewrites() {
    return [{ source: '/api/:path*', destination: `${BACKEND}/api/:path*` }];
  },
  async headers() {
    return [
      { source: '/:path*', headers: securityHeaders },
      { source: '/avatars/:path*', headers: [{ key: 'Cache-Control', value: 'public, max-age=604800, immutable' }] },
    ];
  },
};

export default config;
