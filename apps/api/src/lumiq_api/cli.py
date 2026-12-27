"""站长的命令行：看留言、看用量、同步内容。没有后台界面，这里就是后台。"""

import asyncio
from datetime import date
from typing import Annotated

import typer

from .budget import limiter
from .inquiries import service as inquiries

app = typer.Typer(no_args_is_help=True, help="lumiq 平台服务的运维命令")
inquiries_app = typer.Typer(no_args_is_help=True, help="联系留言")
app.add_typer(inquiries_app, name="inquiries")


def _require_db() -> None:
    from .db import database_url

    if not database_url():
        raise typer.Exit(code=1)


def _echo_inquiry(row) -> None:
    typer.echo(f"#{row.id}  [{row.status}]  {row.created_at:%Y-%m-%d %H:%M}")
    typer.echo(f"  {row.name} <{row.email}>  来自 {row.client_ip or '未知地址'}")
    typer.echo("  " + row.body.replace("\n", "\n  "))
    typer.echo("")


@inquiries_app.command("list")
def list_inquiries(
    status: Annotated[str, typer.Option(help="new / read / archived，省略为全部")] = "",
    limit: Annotated[int, typer.Option()] = 50,
    unread: Annotated[bool, typer.Option("--unread", help="只看未读")] = False,
) -> None:
    _require_db()
    rows = asyncio.run(inquiries.list_inquiries("new" if unread else status or None, limit))
    if not rows:
        typer.echo("没有留言。")
    for row in rows:
        _echo_inquiry(row)


@inquiries_app.command("show")
def show_inquiry(inquiry_id: int) -> None:
    _require_db()
    row = asyncio.run(inquiries.get_inquiry(inquiry_id))
    if row is None:
        typer.echo(f"没有 #{inquiry_id}")
        raise typer.Exit(code=1)
    _echo_inquiry(row)


def _set_status(inquiry_id: int, status: str) -> None:
    _require_db()
    if not asyncio.run(inquiries.set_status(inquiry_id, status)):
        typer.echo(f"没有 #{inquiry_id}")
        raise typer.Exit(code=1)
    typer.echo(f"#{inquiry_id} -> {status}")


@inquiries_app.command("read")
def read_inquiry(inquiry_id: int) -> None:
    _set_status(inquiry_id, "read")


@inquiries_app.command("archive")
def archive_inquiry(inquiry_id: int) -> None:
    _set_status(inquiry_id, "archived")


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
