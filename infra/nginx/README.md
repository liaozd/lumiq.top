# 外部 nginx 配置建议

镜像在仓库内（`apps/api/Dockerfile`），对外只暴露一个端口：一个镜像同时托管静态页面、内容接口、MCP、Agent；定时任务在另一台机器上的 worker 进程里跑，不在 nginx 后面。容器前面那一层反向代理不在本仓库的部署链路里，这里给出它需要的配置，以及这样写的原因。

手动在仓库根目录构建并运行（日常部署用 Ansible，见 [infra/ansible/README.md](../ansible/README.md)）。宿主机端口由 `LUMIQ_PORT` 决定，部署时就是 `deploy.ini` 里的 `lumiq_port`，下面按默认的 8000：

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

## 配置

下面是本项目需要的全部内容，整段放进站点的 `server {}` 里即可，不依赖 `server` 外面的任何东西。证书、HTTP 跳转、日志由面板或现有配置负责，这里不涉及。要按实际情况改的只有 `proxy_pass` 里的端口，一共四处。

```nginx
# 地址里带内容哈希的 JS 和 CSS：发布后地址才变，可以让浏览器长期缓存。
# 必须是顶层的 ^~：面板常见的静态资源规则是匹配 .js/.css 的正则 location，
# 普通 location / 和写在它里面的嵌套 location 都排在正则后面，会被抢先
location ^~ /_next/static/ {
    proxy_pass http://127.0.0.1:7004;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection "";
    add_header Cache-Control "public, max-age=31536000, immutable";
}

# 页面、/content/*.json
location / {
    proxy_pass http://127.0.0.1:7004;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection "";

    # 文件名固定、每次发布内容都会变：让浏览器每次拿 ETag 来校验，
    # 否则缓存的旧页面会去请求新镜像里已经不存在的 JS
    add_header Cache-Control "no-cache";
}

# 内容接口。ETag 和 Cache-Control 由应用自己给，这里不再加
location ^~ /api/ {
    proxy_pass http://127.0.0.1:7004;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection "";

    # 站内问答是流式输出（SSE）：不能缓冲，读超时要长
    location = /api/v1/agent/chat {
        proxy_buffering off;
        proxy_read_timeout 300s;
    }
}

# MCP：响应是流式的
location ^~ /mcp {
    proxy_pass http://127.0.0.1:7004;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection "";
    proxy_buffering off;
    proxy_read_timeout 300s;
}
```

## 为什么这样写

### 上游端口

容器内的端口固定是 8000，宿主机上的端口是 `deploy.ini` 里的 `lumiq_port`（这里是 7004），并且只绑在 `127.0.0.1` 上。换端口分三步：改 `deploy.ini`，重新部署，再把 `proxy_pass` 里的四处一起改掉并 `nginx -s reload`。先改 nginx 会把请求转到一个还没人监听的端口上。

### 客户端地址

按 IP 限流和用量记录都依赖 `X-Forwarded-For`。应用取的是它的**第一个值**（`http/client.py`），所以这里用 `$remote_addr` 整个覆盖，不用常见的 `$proxy_add_x_forwarded_for`：后者会把访客自己带来的头原样留在最前面，任何人都能伪造一个地址绕过限流。

nginx 前面还有 CDN 时 `$remote_addr` 是 CDN 节点的地址，需要在 nginx 全局用 `ngx_http_realip_module` 和 CDN 的网段把真实地址还原回来，本配置不用改。

应用默认不信任转发头，这时它看到的客户端地址是 docker 网桥的网关：全部访客共用一个限流额度。远程 web 的环境变量由 `infra/ansible/templates/env.web.j2` 生成，里面已经设了 `TRUST_PROXY=true`；手动部署时记得自己加上。

### 流式接口

MCP 和站内问答的响应是流式的，代理层必须关掉缓冲并拉长读超时，否则输出会被攒成一坨再吐出来。问答的地址是 `/api/v1/agent/chat`，所以它写在 `/api/` 里面。不要把 `text/event-stream` 加进 `gzip_types`，压缩也会让输出被攒起来。

### 缓存

`add_header` 只在一个 location 自己没有 `add_header` 时才从上一层继承。`/api/` 完全不加 `Cache-Control`，因为应用已经给了，再追加一个会出现两个头。

`/_next/static/` 必须是顶层的 `^~` location，不能嵌套在 `location /` 里。面板常见的静态资源规则是匹配 `.js`/`.css` 的正则 location，nginx 先选最长前缀，再拿正则去比，普通前缀会被正则抢走；嵌套 location 只有所在外层被选中后才参与，所以照样被抢。结果是去面板的站点目录里找文件，返回 404。`^~` 的意思是选中它之后不再比正则。

## 静态文件直出（可选）

镜像里的 `/app/out` 可以挂到宿主机，由外部 nginx 直接返回，只把 `/api/`、`/mcp` 和健康检查转给容器。应用侧不需要任何改动。

```nginx
location / {
    root /srv/lumiq/out;   # 挂载出来的构建产物
    index index.html;
    try_files $uri $uri/ $uri/index.html =404;
    absolute_redirect off;
    port_in_redirect off;
}
location /api/ { proxy_pass http://127.0.0.1:7004; }
location = /mcp { proxy_pass http://127.0.0.1:7004; }
```

## 注意

- 页面地址一律以 `/` 结尾。不带斜杠的请求由应用做一次重定向到带斜杠的地址，重定向是相对地址。
- 不要在 uvicorn 上开 `--proxy-headers`。是否信任 `X-Forwarded-For` 由应用里的 `TRUST_PROXY` 决定，没打开时限流按直连地址计数。
- HTTPS 在这一层终止。容器内是 8000 端口，只绑在 `127.0.0.1` 上，只有 nginx 能连。
- MCP 自带 DNS 重绑定防护，会校验 `Host` 头，所以必须 `proxy_set_header Host $host`。允许的域名在 `MCP_ALLOWED_HOSTS` 里（默认 `www.lumiq.top`），通过别的域名访问会被拒绝。
