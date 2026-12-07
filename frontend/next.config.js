/** @type {import('next').NextConfig} */
const backendUrl = process.env.BACKEND_URL || 'http://localhost:8000';
const withNextIntl = require('next-intl/plugin')('./i18n/request.ts');

const nextConfig = {
  reactStrictMode: true,
  output: 'standalone',
  turbopack: false,
  skipProxyUrlNormalize: true,
  trailingSlash: true,
  
  images: {
    remotePatterns: [{ protocol: 'http', hostname: 'localhost' }],
  },
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: `${backendUrl}/api/:path*`,
      },
      // Chart/astrology routers are mounted at /charts, /dasha, etc.
      {
        source: '/charts/:path*',
        destination: `${backendUrl}/charts/:path*`,
      },
      {
        source: '/dasha/:path*',
        destination: `${backendUrl}/dasha/:path*`,
      },
      {
        source: '/transit/:path*',
        destination: `${backendUrl}/transit/:path*`,
      },
      {
        source: '/yoga/:path*',
        destination: `${backendUrl}/yoga/:path*`,
      },
      {
        source: '/astrology/:path*',
        destination: `${backendUrl}/astrology/:path*`,
      },
    ];
  },
};

module.exports = withNextIntl(nextConfig);
