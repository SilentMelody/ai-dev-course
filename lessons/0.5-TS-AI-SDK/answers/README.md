# 0.5 参考实现

把答案中的 app/page.tsx 和 app/api/chat/route.ts 覆盖到原课 web 应用副本中的同名文件。其余 TypeScript 类型、CSS 和依赖沿用原课脚手架。

从仓库根目录创建一个副本并检查。

    lesson=lessons/0.5-TS-AI-SDK
    work=$(mktemp -d)
    cp "$lesson"/web/{package.json,package-lock.json,tsconfig.json,next.config.mjs,next-env.d.ts} "$work/"
    cp -R "$lesson/web/app" "$lesson/web/lib" "$work/"
    cp -R "$lesson/answers/app/." "$work/app/"
    cd "$work"
    npm ci
    npm run build

在副本中按原课配置 .env.local 后运行 npm run dev。问“两周一共借了多少本”，检查 borrow_total 的 weeks 数组和 total=27。空数组调用会产生结构化 tool_error，前端显示错误态。连续发两轮消息，对照轮次和 step 分组，展开参数与观察结果。生成过程中点击停止，检查已生成的文字保留，并尝试重新发送。
