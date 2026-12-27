#!/bin/sh
# 本地一键跑通：构建镜像（里面会构建前端）→ 迁移 → 起 web（定时任务在 web 进程内）。
# 默认用 SQLite，本机不需要 PostgreSQL。生产仍是 PostgreSQL，见 compose.yaml 的注释。
#
#   scripts/dev.sh              构建并启动，等就绪后打印健康检查
#   LUMIQ_PORT=9000 scripts/dev.sh   指定宿主机端口（默认 8000，被占用时自动往后找）
#
# 停止：docker compose down      连 SQLite 文件一起删：docker compose down -v
set -eu

cd "$(dirname "$0")/.."

# 配置分两份，都已被 git 忽略：
#   .env        真实数据库，compose 默认读它（生产或联调）
#   .env.local  本地的 SQLite，只有这个脚本用，通过 LUMIQ_ENV_FILE 交给 compose
ENV_FILE=.env.local
export LUMIQ_ENV_FILE="$ENV_FILE"

# 第一次运行时生成 .env.local：库文件在 compose 的 named volume 里，没有任何真实的密钥。
# 端口也记在这里，重复运行时不会往后漂。
SAVED_PORT="$(grep '^LUMIQ_PORT=' "$ENV_FILE" 2>/dev/null | cut -d= -f2)"
if [ -n "${LUMIQ_PORT:-}" ]; then
  : # 命令行指定的优先
elif [ -n "$SAVED_PORT" ]; then
  LUMIQ_PORT="$SAVED_PORT"
else
  LUMIQ_PORT=8000
  while lsof -nP -iTCP:"$LUMIQ_PORT" -sTCP:LISTEN >/dev/null 2>&1; do
    echo "端口 $LUMIQ_PORT 已被占用，换下一个"
    LUMIQ_PORT=$((LUMIQ_PORT + 1))
    [ "$LUMIQ_PORT" -le 8010 ] || { echo "8000 到 8010 都被占用了，用 LUMIQ_PORT 指定一个端口"; exit 1; }
  done
fi
PORT="$LUMIQ_PORT"
export LUMIQ_PORT="$PORT"

if [ ! -f "$ENV_FILE" ]; then
  cat >"$ENV_FILE" <<EOF
# scripts/dev.sh 生成的本地配置，不要提交。只在本机用，生产配置在 .env。
DATABASE_URL=sqlite+aiosqlite:////data/lumiq.db
# 本地只起一个容器：定时任务放在 web 进程里（生产是分开部署的，所以默认是关的）
EMBEDDED_WORKER=true
LUMIQ_PORT=$PORT
EOF
  chmod 600 "$ENV_FILE"
  echo "已生成本地配置 $ENV_FILE"
else
  # 早期生成的 .env.local 没有这两项：补上
  grep -q '^EMBEDDED_WORKER=' "$ENV_FILE" || printf '\nEMBEDDED_WORKER=true\n' >>"$ENV_FILE"
  [ -n "$SAVED_PORT" ] || printf 'LUMIQ_PORT=%s\n' "$PORT" >>"$ENV_FILE"
fi

echo "==> 构建镜像（第一次会比较久）"
docker compose build

echo "==> 迁移并启动"
# 定时任务在 web 进程里。旧布局留下的独立 worker 容器要先清掉，否则定时任务会跑两遍
docker compose --profile worker rm -sf worker >/dev/null 2>&1 || true
docker compose up -d
docker compose logs --no-log-prefix migrate

echo "==> 等待就绪"
i=1
while [ "$i" -le 60 ]; do
  if curl -fsS "http://127.0.0.1:$PORT/readyz" >/dev/null 2>&1; then break; fi
  sleep 1
  i=$((i + 1))
done

echo "healthz: $(curl -sS "http://127.0.0.1:$PORT/healthz")"
echo "readyz:  $(curl -sS -w ' [HTTP %{http_code}]' "http://127.0.0.1:$PORT/readyz")"
echo "站点:    http://127.0.0.1:$PORT/"
echo "日志:    docker compose logs -f"
