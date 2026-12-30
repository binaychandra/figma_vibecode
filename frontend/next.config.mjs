/** @type {import('next').NextConfig} */
const isStaticExport = process.env.NODE_ENV === "production";

const nextConfig = {
  devIndicators: false,
  ...(isStaticExport
    ? { output: "export", trailingSlash: true }
    : {
        async rewrites() {
          return [
            {
              source: "/api/:path*",
              destination: "http://localhost:8000/api/:path*",
            },
          ];
        },
      }),
};

export default nextConfig;
