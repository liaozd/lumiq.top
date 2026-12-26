# 外部 nginx 配置建议

站点容器的镜像在仓库内（`apps/web/Dockerfile`），对外只暴露一个端口，内部是 `nginx:alpine` 托管的静态文件。容器前面那一层反向代理不在本仓库的部署链路里，这里只给出必须配置的三项。

在仓库根目录构建并运行：

```sh
docker build -f apps/web/Dockerfile -t lumiq-site .
docker run -d --name lumiq-site -p 127.0.0.1:8080:80 lumiq-site
curl -i http://127.0.0.1:8080/healthz
```

## 1. 转发客户端 IP 与协议头

按 IP 限流和生成正确的地址都依赖这两行。

```nginx
location / {
    proxy_pass http://127.0.0.1:8080;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

## 2. 流式接口（第三阶段接入 `apps/api` 时再加）

MCP 和 Agent 的响应是流式的，代理层必须关掉缓冲并拉长读超时，否则输出会被攒成一坨再吐出来。

```nginx
location /mcp {
    proxy_pass http://127.0.0.1:8081;
    proxy_http_version 1.1;
    proxy_set_header Connection '';
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 300s;
}

location /agent {
    proxy_pass http://127.0.0.1:8081;
    proxy_http_version 1.1;
    proxy_set_header Connection '';
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 300s;
}
```

## 3. 静态文件直出（可选）

镜像里的 `out/` 可以挂到宿主机，由外部 nginx 直接返回，只把 `/content/*.json` 以外的动态路径转给容器。应用侧不需要任何改动。

```nginx
location / {
    root /srv/lumiq/out;   # 挂载出来的构建产物
    index index.html;
    try_files $uri $uri/ $uri/index.html =404;
    absolute_redirect off;
    port_in_redirect off;
}
```

## 注意

- 页面地址一律以 `/` 结尾。不带斜杠的请求由静态服务器做一次 301 到带斜杠的地址，容器内已关闭 `absolute_redirect` 和 `port_in_redirect`，重定向会是相对地址。
- HTTPS 在这一层终止，容器内只有 80 端口。
