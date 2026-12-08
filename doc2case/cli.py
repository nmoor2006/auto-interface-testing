"""doc2case 命令行入口：解析 OpenAPI 文档并输出接口清单。

用法：
    python -m doc2case.cli doc2case/samples/petstore-mini.json
    python -m doc2case.cli openapi.yaml --out interfaces.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from doc2case.openapi_parser import load_openapi, parse_openapi


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="解析 OpenAPI 3.0 文档，输出接口清单")
    parser.add_argument("doc", help="OpenAPI 文档路径（.json 或 .yaml）")
    parser.add_argument("--out", "-o", help="接口清单输出路径；不传则打印到终端")
    args = parser.parse_args(argv)

    interfaces = parse_openapi(load_openapi(args.doc))
    text = json.dumps(interfaces, ensure_ascii=False, indent=2)

    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"已解析 {len(interfaces)} 个接口 → {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
