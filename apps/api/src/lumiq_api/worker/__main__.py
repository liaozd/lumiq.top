"""`python -m lumiq_api.worker` 启动 worker；加 --apply-schema 只写入队列的表结构。"""

import asyncio
import logging
import sys

from .app import apply_schema, run_forever

# 进程里没有别的日志配置（uvicorn 不在这里），不配的话任务失败以外的信息都看不到
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

asyncio.run(apply_schema() if "--apply-schema" in sys.argv else run_forever())
