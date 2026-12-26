import type { NextConfig } from 'next'

const nextConfig: NextConfig = {
  // 完全静态导出：运行时没有 Node 进程，也没有 API 路由和 middleware
  output: 'export',
  // 静态文件服务器只认目录下的 index.html，所以 URL 统一带尾部斜杠
  trailingSlash: true,
  // 静态导出下没有图片优化服务
  images: { unoptimized: true },
  transpilePackages: ['@lumiq/shared'],
}

export default nextConfig
