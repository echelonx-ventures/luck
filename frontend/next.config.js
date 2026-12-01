/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  images: {
    domains: ['localhost'],
  },
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: 'http://localhost:8000/api/v1/:path*',
      },
      // Chart/astrology routers are mounted at /charts, /dasha, etc.
      {
        source: '/charts/:path*',
        destination: 'http://localhost:8000/charts/:path*',
      },
      {
        source: '/dasha/:path*',
        destination: 'http://localhost:8000/dasha/:path*',
      },
      {
        source: '/transit/:path*',
        destination: 'http://localhost:8000/transit/:path*',
      },
      {
        source: '/yoga/:path*',
        destination: 'http://localhost:8000/yoga/:path*',
      },
      {
        source: '/astrology/:path*',
        destination: 'http://localhost:8000/astrology/:path*',
      },
    ];
  },
};

module.exports = nextConfig;
