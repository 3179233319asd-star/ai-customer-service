# 前端

基于 Vue 3 + TypeScript 的中文客服对话工作台，覆盖登录、路由守卫、会话历史、POST SSE 流式问答、引用展示、反馈提交和停止/重试流程。

## 运行

```bash
cd frontend
npm install
npm run dev
```

设置 `VITE_API_BASE_URL` 指向后端 API，例如 `http://localhost:8000/api/v1`。未设置时，前端会使用同源 API 路径，适合 Docker nginx 代理场景。

## 验证

```bash
npm run lint
npm run test:unit
npm run build
npm run test:e2e
```

## 说明

- `src/api/` 放置 typed REST 与 SSE 客户端。
- `src/components/` 放置聊天工作台组件。
- `src/router/` 处理受保护路由和仅访客可访问路由。
- `src/stores/` 管理认证状态和会话状态。
- `tests/` 覆盖单元测试、组件测试和 Playwright E2E 流程。

流式客户端使用 `POST` SSE，而不是浏览器原生 `EventSource`，因此可以携带 JSON 请求体、支持 `AbortController` 取消，并保留后端 `event: error` 载荷。反馈控件只在助手回答完成并持久化后启用；引用级反馈只有在助手消息已经暴露对应引用时才允许提交。
