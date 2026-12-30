#!/usr/bin/env python3
"""Health check HTTP usando apenas a biblioteca padrão do Python.

Exemplos:
    python3 scripts/healthcheck.py
    python3 scripts/healthcheck.py http://127.0.0.1:8501/_stcore/health
    python3 scripts/healthcheck.py --json --timeout 5 https://exemplo.com/health

Código de saída: 0 se todos os alvos responderem HTTP 2xx; 1 se algum falhar.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Callable, Iterable, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEFAULT_URLS = ("http://127.0.0.1:8501/_stcore/health",)


@dataclass
class HealthResult:
    timestamp: str
    url: str
    ok: bool
    http_status: Optional[int]
    elapsed_seconds: float
    error: Optional[str] = None


def check_url(
    url: str,
    timeout: float = 5.0,
    opener: Callable = urlopen,
) -> HealthResult:
    """Testa uma URL e nunca levanta exceção por falha de rede/HTTP."""
    started = time.monotonic()
    timestamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    request = Request(url, headers={"User-Agent": "dimensionador-solar-healthcheck/1.0"})

    try:
        with opener(request, timeout=timeout) as response:
            status = int(response.status)
            # Lê só um pouco para confirmar que a resposta começou a chegar.
            response.read(1024)
        return HealthResult(
            timestamp=timestamp,
            url=url,
            ok=200 <= status < 300,
            http_status=status,
            elapsed_seconds=round(time.monotonic() - started, 3),
        )
    except HTTPError as exc:
        return HealthResult(
            timestamp=timestamp,
            url=url,
            ok=False,
            http_status=int(exc.code),
            elapsed_seconds=round(time.monotonic() - started, 3),
            error=f"HTTP {exc.code}",
        )
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        return HealthResult(
            timestamp=timestamp,
            url=url,
            ok=False,
            http_status=None,
            elapsed_seconds=round(time.monotonic() - started, 3),
            error=str(exc),
        )


def check_urls(urls: Iterable[str], timeout: float = 5.0) -> list[HealthResult]:
    return [check_url(url, timeout=timeout) for url in urls]


def format_result(result: HealthResult) -> str:
    state = "OK  " if result.ok else "FAIL"
    status = result.http_status if result.http_status is not None else "---"
    line = (
        f"{result.timestamp} {state} {result.url} "
        f"HTTP {status} tempo={result.elapsed_seconds:.3f}s"
    )
    if result.error:
        line += f" erro={result.error}"
    return line


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Health check HTTP do Dimensionador Solar")
    parser.add_argument("urls", nargs="*", help="URLs para testar")
    parser.add_argument("--timeout", type=float, default=5.0, help="Timeout por URL, em segundos")
    parser.add_argument("--json", action="store_true", help="Imprime o resultado em JSON")
    args = parser.parse_args(argv)
    if args.timeout <= 0:
        parser.error("--timeout precisa ser maior que zero")
    if not args.urls:
        args.urls = list(DEFAULT_URLS)
    return args


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    results = check_urls(args.urls, timeout=args.timeout)

    if args.json:
        print(json.dumps([asdict(result) for result in results], ensure_ascii=False))
    else:
        for result in results:
            print(format_result(result))

    return 0 if all(result.ok for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
