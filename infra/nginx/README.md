# 外部 nginx 配置建议

镜像在仓库内（`apps/api/Dockerfile`），对外只暴露一个端口：一个镜像同时托管静态页面、内容接口、MCP、Agent；定时任务在另一台机器上的 worker 进程里跑，不在 nginx 后面。容器前面那一层反向代理不在本仓库的部署链路里，这里只给出必须配置的三项。

手动在仓库根目录构建并运行（日常部署用 Ansible，见 [infra/ansible/README.md](../ansible/README.md)）：

```sh
cp .env.example .env   # 填入真实值，.env 不进仓库
docker compose build
docker compose up -d            # 一次性服务 migrate 先跑迁移和队列的表，跑完 web 才起
docker compose logs migrate     # 确认迁移成功
curl -i http://127.0.0.1:8000/healthz
curl -i http://127.0.0.1:8000/readyz
```

迁移不在 web 的启动脚本里：它是独立的一次性容器，只跑一次，多副本时也不会重复迁移。要单独重跑用 `docker compose run --rm migrate`。

`DATABASE_URL` 用数据库的内网地址。数据库和 web 在同一台机器时不要绕公网 IP；数据库容器的端口也不要对公网开放。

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
- HTTPS 在这一层终止。容器内是 8000 端口，只绑在 `127.0.0.1` 上，只有 nginx 能连。
