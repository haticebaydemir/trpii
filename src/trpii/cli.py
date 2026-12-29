"""Command line: ``trpii mask``, ``trpii demo`` and ``trpii serve``."""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
from pathlib import Path

from trpii import Session, __version__


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="trpii", description="Türkçe metinde kişisel veriyi maskeler.")
    p.add_argument("--version", action="version", version=f"trpii {__version__}")
    model = argparse.ArgumentParser(add_help=False)
    model.add_argument(
        "--model",
        default=os.environ.get("TRPII_MODEL"),
        help="model klasörü ya da Hugging Face adı (yoksa TRPII_MODEL; o da yoksa modelsiz)",
    )
    model.add_argument(
        "--speech", action="store_true", help="metin konuşma dökümü (ör. Whisper çıktısı)"
    )
    sub = p.add_subparsers(dest="command", required=True)

    mask = sub.add_parser("mask", parents=[model], help="metni maskele")
    mask.add_argument("text", nargs="?", help="metin (verilmezse standart girdi okunur)")
    mask.add_argument("-f", "--file", type=Path, help="metni UTF-8 dosyadan oku")
    mask.add_argument(
        "--term", action="append", default=[], help="maskelenecek özel terim (tekrarlanabilir)"
    )
    mask.add_argument("--json", action="store_true", help="bulunan değerleri de JSON olarak yaz")

    demo = sub.add_parser("demo", parents=[model], help="tarayıcıda yerel demo aç")
    demo.add_argument("--port", type=int, default=8000)
    demo.add_argument("--no-browser", action="store_true", help="tarayıcıyı açma")

    serve = sub.add_parser("serve", parents=[model], help="HTTP servisini başlat")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8080)
    return p


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdin, sys.stdout):
        if isinstance(stream, io.TextIOWrapper) and not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    parser = _parser()
    args = parser.parse_args(argv)
    on_hub = re.fullmatch(r"[\w.-]+/[\w.-]+", args.model or "")
    if args.model and not on_hub and not Path(args.model).is_dir():
        parser.error(f"model klasörü bulunamadı: {args.model}")
    if not args.model:
        print("not: model verilmedi; kişi adları ve adresler bulunmaz (--model)", file=sys.stderr)

    try:
        return _run(parser, args)
    except (OSError, ImportError) as e:  # wrong name, no network, or the extra is not installed
        parser.error(f'çalıştırılamadı: {e}\ngerekli olabilir: pip install "trpii[model,server]"')


def _run(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    if args.command == "demo":
        from trpii.server.demo import serve

        serve(args.model, args.port, speech=args.speech, open_browser=not args.no_browser)
        return 0

    if args.command == "serve":
        api_key = os.environ.get("TRPII_API_KEY")
        if args.host not in ("127.0.0.1", "localhost", "::1") and not api_key:
            parser.error("dışarıya açık servis için TRPII_API_KEY ortam değişkenini ayarla")
        from trpii.server.api import serve as serve_api

        serve_api(args.model, args.host, args.port, speech=args.speech, api_key=api_key)
        return 0

    if args.text is not None and args.file:
        parser.error("metin ve --file birlikte verilemez")
    if args.file:
        text = args.file.read_text(encoding="utf-8")
    else:
        text = args.text if args.text is not None else sys.stdin.read()
    session = Session(args.model, terms=args.term, speech=args.speech)
    masked = session.mask(text)
    if args.json:
        print(json.dumps({"masked": masked, "vault": session.vault}, ensure_ascii=False, indent=2))
    else:
        print(masked)
    return 0


if __name__ == "__main__":
    sys.exit(main())
