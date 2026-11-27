import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "0.5 · TypeScript AI SDK 实验室",
  description:
    "用 Next.js App Router + Vercel AI SDK 复刻 Python 版 Agent 循环：流式输出、工具调用、轨迹面板。",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
