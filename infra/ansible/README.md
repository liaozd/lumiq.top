# 用 Ansible 部署

两台 Ubuntu，一条命令。本地那台既运行 ansible，也跑 worker；远程那台跑 web，前面的 nginx 自己配。

```
 本地 Ubuntu（运行 ansible，有源码）         远程 Ubuntu（跑 web，前面的 nginx 自己配）
 +----------------------------------+      +----------------------------------+
 | docker build → lumiq:<提交短哈希>   |      | /opt/lumiq/                      |
 | docker save | gzip ── rsync ───────|────> | docker load                      |
 | worker 容器（只跑定时任务）          |      | compose up：migrate（一次性）+ web |
 |   从公网连数据库 ───────────────────┼────> |   uvicorn --workers 2            |
 +----------------------------------+      |   从内网连数据库                  |
                                           +----------------------------------+
```

镜像只在本机构建一次，远程不装 node、不跑前端构建。重复执行时镜像已存在就跳过构建和传输。

## 两台机器各需要什么

本地 Ubuntu（运行 ansible、构建镜像、跑 worker）：

- Docker 和 compose v2（当前用户要在 `docker` 组里，或者见下面的 `lumiq_worker_become`）
- Ansible：Ubuntu 22.04 / 24.04 上 `pipx install "ansible-core<2.17"`（或 `sudo apt install ansible`）。**必须是 2.17 以下的版本**：远程是 Ubuntu 18.04、Python 3.6，2.17 起不再支持它
- rsync、git（镜像标签取自当前提交）
- 源码在这台机器上（`git clone` 后进入仓库目录）

远程 Ubuntu（跑 web）：

- Docker 和 compose v2、Python 3、rsync（Ansible 在远程执行模块和接收镜像要用）
- 能免密 ssh 登录
- 端口 `8000` 没被占用（web 只绑 `127.0.0.1:8000`，nginx 转到这里）

两台都是 x86_64，镜像在本地构建一次直接能用；架构不一样时见下面的 `lumiq_platform`。

## 第一次准备

```sh
cd infra/ansible
cp inventory.example.ini inventory.ini       # 填远程地址、ssh 端口、用户（默认 root）
cp vars/deploy.example.yml vars/deploy.yml   # 填数据库地址、账号、密码
```

这两个文件已被 git 忽略，远程地址和密码只存在本地这台机器上。`deploy.yml` 里的项：

| 变量 | 说明 |
|---|---|
| `lumiq_web_dir` / `lumiq_worker_dir` | 两台机器上的部署目录，默认都是 `/opt/lumiq` |
| `lumiq_worker_become` | 本机这组任务是否用 sudo，默认 `true`（部署目录在 `/opt` 下）。改了 `lumiq_worker_dir` 到自己有权限的路径就可以设为 `false` |
| `lumiq_port` | web 在远程监听的端口 |
| `lumiq_web_workers` | uvicorn 进程数，每个约 130 MB |
| `lumiq_db_private_host` | web 连数据库用的内网地址 |
| `lumiq_db_public_host` | worker 连数据库用的公网地址 |
| `lumiq_platform` | 本机和远程架构不一样时填 `linux/amd64`，一样留空 |

数据库本身不归这个剧本管：库、角色、迁移的权限要先有（迁移由远程的一次性 `migrate` 服务执行）。

## 部署

```sh
ansible-playbook -i infra/ansible/inventory.ini infra/ansible/deploy.yml
```

顺序是：本机构建 → 传到远程 → 远程 `migrate` + `web` → 本机 `worker`。远程先起，因为迁移和队列的表都在那边写，worker 要等表存在之后才连得上。

镜像标签默认是当前提交的短哈希，`LUMIQ_TAG=xxx ansible-playbook ...` 可以覆盖。剧本结束时会清掉两台机器上不在用的旧 `lumiq` 镜像。

## 之后

- 看日志：远程 `cd /opt/lumiq && docker compose logs -f web`；本机 `docker compose --profile worker logs -f worker`
- 停止：`docker compose down`（本机加 `--profile worker`）
- nginx 的站点配置不在仓库里，指向 `http://127.0.0.1:8000` 即可，见 [infra/nginx/README.md](../nginx/README.md)
