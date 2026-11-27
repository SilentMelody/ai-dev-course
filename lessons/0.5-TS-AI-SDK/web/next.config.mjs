/** @type {import('next').NextConfig} */
const nextConfig = {
  // 本课只需要最朴素的 App Router，不引入任何构建期魔法。
  reactStrictMode: true,
  // 仓库根目录另有一个 package-lock.json（Python 课程留下的），
  // Next 会误以为 workspace root 在仓库根。这里显式锁定到本目录，
  // 避免 build trace 把整个仓库扫进来。
  outputFileTracingRoot: process.cwd(),
};

export default nextConfig;
