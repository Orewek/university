#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Демонстрационный стенд к PoC CVE-2024-4956.

Стенд не содержит кода уязвимого Nexus: он лишь воспроизводит его поведение,
чтобы PoC можно было проверить локально, не отправляя запросы на чужие серверы.

* уязвимый режим (по умолчанию) — URL-кодированный обход каталога (%2e%2e)
  выводит за пределы web-корня, и отдаётся файл из песочницы (имитация 3.67.1);
* режим --patched — путь нормализуется, попытка выйти за пределы web-корня
  отклоняется кодом 404 (имитация 3.68.1).

Все «файлы сервера» создаются во временном каталоге-песочнице, реальная
файловая система машины не читается.
"""

from __future__ import annotations

import argparse
import tempfile
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

WEB_ROOT = ("opt", "sonatype", "nexus", "public")
VULNERABLE_BANNER = "Nexus/3.67.1-01"
PATCHED_BANNER = "Nexus/3.68.1-02"

DEMO_FILES = {
    "etc/passwd": (
        "root:x:0:0:root:/root:/bin/bash\n"
        "daemon:x:1:1:daemon:/usr/sbin:/usr/sbin/nologin\n"
        "nexus:x:999:999:Nexus Repository:/opt/sonatype/nexus:/bin/bash\n"
    ),
    "etc/hostname": "nexus-demo\n",
    "opt/sonatype/nexus/etc/nexus.properties": (
        "# Nexus Repository Manager configuration\n"
        "application-port=8081\n"
        "nexus-context-path=/\n"
    ),
    "opt/sonatype/nexus/public/index.html": (
        "<html><body><h1>Nexus Repository Manager</h1></body></html>\n"
    ),
}


def create_sandbox(root: Path) -> None:
    """Создаёт в песочнице «файловую систему» сервера и его web-корень."""
    for name, content in DEMO_FILES.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def resolve(sandbox: Path, decoded_path: str) -> Path:
    """Повторяет наивную нормализацию пути: ".." обрабатывается без привязки к web-корню."""
    parts = list(WEB_ROOT)
    for part in decoded_path.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if parts:  # на «корне песочницы» обход останавливается
                parts.pop()
            continue
        parts.append(part)
    return sandbox.joinpath(*parts)


class NexusMockHandler(BaseHTTPRequestHandler):
    """Обработчик, который имитирует выдачу статики Nexus Repository."""

    server_version = VULNERABLE_BANNER
    sys_version = ""

    def __init__(self, *args, sandbox: Path, patched: bool, **kwargs):
        self.sandbox = sandbox
        self.patched = patched
        super().__init__(*args, **kwargs)

    def version_string(self) -> str:
        return PATCHED_BANNER if self.patched else VULNERABLE_BANNER

    def do_GET(self) -> None:  # noqa: N802 (имя задано базовым классом)
        raw_path = urlsplit(self.path).path
        if ".." in raw_path:  # фильтр «сырого» обхода, который есть и в уязвимой версии
            self._send_error_page()
            return

        target = resolve(self.sandbox, unquote(raw_path))
        web_root = self.sandbox.joinpath(*WEB_ROOT)
        if self.patched and not target.is_relative_to(web_root):
            self._send_error_page()
            return

        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            self._send_error_page()
            return

        body = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_page(self) -> None:
        body = b"<html><body><h1>404 Not Found</h1></body></html>\n"
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Локальный стенд для PoC CVE-2024-4956")
    parser.add_argument("--host", default="127.0.0.1", help="адрес прослушивания")
    parser.add_argument("--port", type=int, default=8081, help="порт (по умолчанию 8081)")
    parser.add_argument(
        "--patched",
        action="store_true",
        help="имитировать исправленную версию Nexus 3.68.1 (обход не сработает)",
    )
    parser.add_argument(
        "--sandbox",
        default=None,
        help="каталог-песочница (по умолчанию создаётся временный)",
    )
    args = parser.parse_args(argv)

    sandbox = Path(args.sandbox) if args.sandbox else Path(tempfile.mkdtemp(prefix="nexus-demo-"))
    sandbox.mkdir(parents=True, exist_ok=True)
    create_sandbox(sandbox)

    version = PATCHED_BANNER if args.patched else VULNERABLE_BANNER
    state = "исправленная (обход не сработает)" if args.patched else "уязвимая"
    print(f"[стенд] {version} — {state} версия")
    print(f"[стенд] http://{args.host}:{args.port}/")
    print(f"[стенд] Песочница: {sandbox}")
    print("[стенд] Ctrl+C — остановить", flush=True)

    handler = partial(NexusMockHandler, sandbox=sandbox, patched=args.patched)
    server = ThreadingHTTPServer((args.host, args.port), handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[стенд] остановлен")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
