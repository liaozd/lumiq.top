"""切分规则，必须与 apps/web/src/lib/search.ts 的 tokenize 完全一致。"""

import re

_CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_WORD = re.compile(r"[a-z0-9_]")


def tokenize(text: str) -> list[str]:
    """连续的 CJK 字符按二元切分，英文和数字按小写单词。单个 CJK 字符自己成一个词。"""
    out: list[str] = []
    run = ""
    kind: str | None = None

    def flush() -> None:
        nonlocal run
        if not run:
            return
        if kind == "word" or len(run) == 1:
            out.append(run)
        else:
            out.extend(run[i : i + 2] for i in range(len(run) - 1))
        run = ""

    for ch in text.lower():
        nxt = "cjk" if _CJK.match(ch) else "word" if _WORD.match(ch) else None
        if nxt != kind:
            flush()
            kind = nxt
        if nxt:
            run += ch
    flush()
    return out
