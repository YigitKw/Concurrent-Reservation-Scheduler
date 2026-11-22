from __future__ import annotations

import json
from typing import Any, BinaryIO, Iterable


def satir(nesne: Any) -> str:
    return json.dumps(nesne, ensure_ascii=False, separators=(",", ":"))


def jsonl(nesneler: Iterable[Any]) -> str:
    return "".join(satir(nesne) + "\n" for nesne in nesneler)


def yaz(akis: BinaryIO, nesneler: Iterable[Any]) -> None:
    akis.write(jsonl(nesneler).encode("utf-8"))
    akis.flush()
