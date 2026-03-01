import type { NextConfig } from "next";

const BUILD_MODE = process.env.BUILD_MODE || 'standalone';
const API_BACKEND = process.env.API_BACKEND_URL || 'http://127.0.0.1:8000';

const nextConfig: NextConfig = BUILD_MODE === 'export'
  ? {
      // 정적 빌드: pip 패키지용 (FastAPI가 직접 서빙)
      output: 'export',
      trailingSlash: true,
      images: { unoptimized: true },
    }
  : {
      // 서버 빌드: Docker용 (Next.js가 API를 프록시)
      output: 'standalone',
      async rewrites() {
        return [
          {
            source: '/api/:path*',
            destination: `${API_BACKEND}/api/:path*`,
          },
          {
            source: '/ws',
            destination: `${API_BACKEND}/ws`,
          },
        ];
      },
    };

export default nextConfig;
