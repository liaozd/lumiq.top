# 外部 nginx 配置建议

镜像在仓库内（`apps/api/Dockerfile`），对外只暴露一个端口：一个 Python 进程同时托管静态页面、内容接口、MCP 和 Agent，另有一个 worker 进程跑定时任务。容器前面那一层反向代理不在本仓库的部署链路里，这里只给出必须配置的三项。

在仓库根目录构建并运行：

```sh
cp apps/api/.env.example .env   # 填入真实值，.env 不进仓库
docker compose build
# 迁移独立执行，不放在容器启动脚本里，避免多副本重复迁移
docker compose run --rm web uv run alembic upgrade head
docker compose run --rm web uv run python -m lumiq_api.worker --apply-schema
docker compose up -d
curl -i http://127.0.0.1:8000/healthz
curl -i http://127.0.0.1:8000/readyz
```

## 1. 转发客户端 IP 与协议头

按 IP 限流和生成正确的地址都依赖这两行。

```nginx
location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

## 2. 流式接口（打开 `ENABLE_MCP` 与 `ENABLE_AGENT` 后必须配）

MCP 和 Agent 的响应是流式的，代理层必须关掉缓冲并拉长读超时，否则输出会被攒成一坨再吐出来。

```nginx
location /mcp {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Connection '';
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 300s;
}

location /agent {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Connection '';
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 300s;
}
```

## 3. 静态文件直出（可选）

镜像里的 `/app/out` 可以挂到宿主机，由外部 nginx 直接返回，只把 `/api/`、`/mcp` 和健康检查转给容器。应用侧不需要任何改动。

```nginx
location / {
    root /srv/lumiq/out;   # 挂载出来的构建产物
    index index.html;
    try_files $uri $uri/ $uri/index.html =404;
    absolute_redirect off;
    port_in_redirect off;
}
location /api/ { proxy_pass http://127.0.0.1:8000; }
location = /mcp { proxy_pass http://127.0.0.1:8000; }
```

## 注意

- 页面地址一律以 `/` 结尾。不带斜杠的请求由应用做一次重定向到带斜杠的地址，重定向是相对地址。
- 不要在 uvicorn 上开 `--proxy-headers`。是否信任 `X-Forwarded-For` 由应用里的 `TRUST_PROXY` 决定，没打开时限流按直连地址计数。
- HTTPS 在这一层终止，容器内只有 80 端口。
