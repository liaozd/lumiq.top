"""`python -m lumiq_api.worker` 启动 worker；加 --apply-schema 只写入队列的表结构。"""

import asyncio
import sys

from .app import apply_schema, run_forever

asyncio.run(apply_schema() if "--apply-schema" in sys.argv else run_forever())
