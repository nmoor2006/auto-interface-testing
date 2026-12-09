"""doc2case 第三步：本地一条龙（文档 → 解析 → 生成 → 执行 → 汇总）。

用法：
    python -m doc2case.run doc2case/samples/petstore-mini.json --assert-level status
    python -m doc2case.run openapi.json --base-url https://petstore3.swagger.io --summary result.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from commons.yaml_loader import read_yaml
from core.runner import Runner
from doc2case.auth import add_auth_arguments, build_auth_config
from doc2case.generator import generate_cases, write_cases
from doc2case.openapi_parser import load_openapi, parse_openapi


def run_cases(cases_dir: Path, base_url: str = "", timeout: int = 10) -> list[dict[str, Any]]:
    """逐条执行目录下的 YAML 用例；返回结果列表（不依赖 pytest，一条失败不影响其他）。"""
    results: list[dict[str, Any]] = []
    for path in sorted(cases_dir.glob("*.yaml")):
        case = read_yaml(str(path))
        started = time.perf_counter()
        status = "passed"
        error = ""
        try:
            runner = Runner({"base_url": base_url, "timeout": timeout})
            runner.run(case.get("steps", []), case.get("setup"), case.get("teardown"))
        except AssertionError as exc:
            status = "failed"
            error = f"AssertionError: {exc}"
        except Exception as exc:  # noqa: BLE001 - 单条用例失败要记录下来继续跑
            status = "error"
            error = f"{type(exc).__name__}: {exc}"
        results.append(
            {
                "case": path.name,
                "name": case.get("name", path.stem),
                "status": status,
                "elapsed_ms": int((time.perf_counter() - started) * 1000),
                "error": error,
            }
        )
    return results


def print_results(results: list[dict[str, Any]]) -> None:
    """打印逐条结果与汇总。"""
    marks = {"passed": "✓", "failed": "✗", "error": "!"}
    width = max((len(item["case"]) for item in results), default=20)
    for item in results:
        mark = marks.get(item["status"], "?")
        line = f"{mark} {item['case']:<{width}}  {item['status']:<6} {item['elapsed_ms']:>5}ms"
        if item["error"]:
            line += f"  {item['error']}"
        print(line)

    passed = sum(1 for item in results if item["status"] == "passed")
    failed = sum(1 for item in results if item["status"] == "failed")
    errors = sum(1 for item in results if item["status"] == "error")
    total_ms = sum(item["elapsed_ms"] for item in results)
    print(f"结果：{len(results)} 条，通过 {passed}，失败 {failed}，错误 {errors}，总耗时 {total_ms}ms")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OpenAPI 文档 → YAML 用例 → 执行 → 汇总")
    parser.add_argument("doc", help="OpenAPI 文档（JSON/YAML）")
    parser.add_argument("--out-dir", default=None, help="用例输出目录（默认临时目录，跑完自动清理）")
    parser.add_argument("--assert-level", choices=["status", "fields"], default="fields", help="断言强度")
    parser.add_argument("--base-url", default=None, help="文档 server 是相对地址时，用来拼出完整 URL")
    parser.add_argument("--timeout", type=int, default=10, help="请求超时秒数")
    parser.add_argument("--summary", default=None, help="把结果 JSON 写到该文件")
    parser.add_argument("--keep", action="store_true", help="保留临时工作目录")
    add_auth_arguments(parser)
    args = parser.parse_args(argv)

    started = time.perf_counter()
    doc = load_openapi(args.doc)
    interfaces = parse_openapi(doc)
    print(f"[1/3] 解析：{len(interfaces)} 个接口")

    cases, skipped = generate_cases(
        interfaces,
        {
            "assert_level": args.assert_level,
            "base_url": args.base_url,
            "auth": build_auth_config(args),
        },
    )
    print(f"[2/3] 生成：{len(cases)} 条（跳过 {len(skipped)} 条）")

    work_dir = Path(args.out_dir) if args.out_dir else Path(tempfile.mkdtemp(prefix="doc2case-"))
    written, _ = write_cases(cases, work_dir)
    print(f"[3/3] 执行：{work_dir} 下 {len(written)} 条用例")

    results = run_cases(work_dir, base_url=args.base_url or "", timeout=args.timeout)
    print_results(results)

    if args.summary:
        Path(args.summary).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"结果已写入：{args.summary}")

    if not args.keep and not args.out_dir:
        shutil.rmtree(work_dir, ignore_errors=True)

    print(f"总耗时：{time.perf_counter() - started:.1f}s")
    return 0 if all(item["status"] == "passed" for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
