"""站长的命令行：看用量、同步内容、检查配置。没有后台界面，这里就是后台。"""

import asyncio
from datetime import date
from typing import Annotated

import typer

from .budget import limiter

app = typer.Typer(no_args_is_help=True, help="lumiq 平台服务的运维命令")


def _require_db() -> None:
    from .db import database_url

    if not database_url():
        raise typer.Exit(code=1)


@app.command()
def usage(
    day: Annotated[str | None, typer.Option(help="YYYY-MM-DD，省略为今天")] = None,
) -> None:
    """当日的调用次数、token 和请求数。不含任何提问或回答的文本。"""
    _require_db()
    target = date.fromisoformat(day) if day else None
    summary = asyncio.run(limiter.usage_summary(target))
    if not summary:
        typer.echo("今天还没有调用。")
    for kind, numbers in summary.items():
        typer.echo(f"{kind}: {numbers['requests']} 次, {numbers['tokens']} token")


@app.command()
def check_config() -> None:
    """启动前检查：缺少的环境变量和互相矛盾的配置。

    镜像启动 uvicorn 之前先跑它，配置有问题就直接退出：不然 uvicorn 的多进程主进程
    会不停地重拉失败的工作进程，容器看着活着其实不服务。
    """
    from .settings import get_settings

    s = get_settings()
    missing, conflicts = s.startup_problems(), s.conflicts()
    if missing:
        typer.echo("缺少必需的环境变量：")
        for name in sorted(set(missing)):
            typer.echo(f"  {name}")
    for problem in conflicts:
        typer.echo(f"配置矛盾：{problem}")
    if missing or conflicts:
        raise typer.Exit(code=1)
    typer.echo("配置完整。")


if __name__ == "__main__":
    app()
