"""doc2case 第二步 CLI：把接口清单生成 YAML 用例。

用法：
    python -m doc2case.generate interfaces.json --out-dir datas/gen
    python -m doc2case.generate interfaces.json --out-dir datas/gen --dry-run
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from doc2case.auth import add_auth_arguments, build_auth_config
from doc2case.generator import generate_cases, write_cases


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="接口清单 → YAML 用例")
    parser.add_argument("interfaces", help="第一步产出的接口清单 JSON 文件")
    parser.add_argument("--out-dir", "-o", default="datas/gen", help="生成目录（默认 datas/gen）")
    parser.add_argument("--assert-level", choices=["status", "fields"], default="fields", help="断言强度")
    parser.add_argument("--base-url", default=None, help="文档 server 是相对地址时，用来拼出完整 URL")
    parser.add_argument("--dry-run", action="store_true", help="只打印将要生成的文件，不落盘")
    parser.add_argument("--force", action="store_true", help="覆盖已存在的文件")
    add_auth_arguments(parser)
    args = parser.parse_args(argv)

    interfaces = json.loads(Path(args.interfaces).read_text(encoding="utf-8"))
    cases, skipped = generate_cases(
        interfaces,
        {
            "assert_level": args.assert_level,
            "base_url": args.base_url,
            "auth": build_auth_config(args),
        },
    )

    out_dir = Path(args.out_dir)
    written, skipped_existing = write_cases(cases, out_dir, force=args.force, dry_run=args.dry_run)
    for target in written:
        print(f"[dry-run] 将写入 {target}" if args.dry_run else f"已生成：{target}")
    for target in skipped_existing:
        print(f"跳过已存在（加 --force 覆盖）：{target}")

    print(f"完成：生成 {len(written)} 条，跳过 {len(skipped)} 条")
    for source, reason in skipped:
        print(f"  - {source}：{reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
