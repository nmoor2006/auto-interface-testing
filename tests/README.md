# 框架自身单测

本目录是接口自动化测试框架的**自身单元测试**：只测框架代码（`commons/`、`core/`、`doc2case/`），
不联网、不依赖演示商城，全部离线运行（毫秒级）。

## 运行方式

在项目根目录执行：

```powershell
# 只跑框架单测
python -m pytest tests -v

# 跑单测时不生成 Allure 结果（推荐）
python -m pytest tests -o addopts="" -v

# 单文件 / 单函数
python -m pytest tests/test_runner_request.py -v
python -m pytest tests/test_runner_extract.py::test_extract_multiple_variables -v
```

> `pytest.ini` 的 `addopts` 默认带 `--alluredir`，跑单测时用 `-o addopts=""`
> 覆盖掉它，避免覆盖接口用例的 Allure 结果。

## 覆盖范围

| 文件 | 被测模块 | 内容 |
|---|---|---|
| `test_extractor.py` | `commons/extractor.py` | jsonpath / regex 提取 |
| `test_validator.py` | `commons/validator.py` | JSON 子集断言与异常信息 |
| `test_runner_variables.py` | `core/runner.py` | `${变量}` 递归替换 |
| `test_runner_extract.py` | `core/runner.py` | `_do_extract`（伪造响应，不联网） |
| `test_runner_lifecycle.py` | `core/runner.py` | `run()` 生命周期与 Session（setup/teardown、close、session 传递） |
| `test_runner_request.py` | `core/runner.py` | `_do_request`（monkeypatch 拦截 `send_request`，测 URL 拼接与参数传递） |
| `test_runner_dispatch.py` | `core/runner.py` | `_execute_step` 关键字分发 |
| `test_doc2case_parser.py` | `doc2case/openapi_parser.py` | OpenAPI 解析：参数 / 请求体 / 响应 / `$ref` / security |
| `test_doc2case_generator.py` | `doc2case/generator.py` | YAML 生成规则与断言级别 |
| `test_doc2case_auth.py` | `doc2case/auth.py` | 鉴权链路（security → 登录 → token → Authorization） |
| `test_doc2case_run.py` | `doc2case/run.py` | 一条龙执行与结果汇总 |

共 92 条用例，与 `testcases/` 下依赖网络的接口用例完全解耦。

## 编写约定

- 文件名 `test_*.py`，测试函数名 `test_*`；
- 公共夹具放 `tests/conftest.py`（目前提供 `runner` fixture，每条测试新建独立 Runner）；
- 一个测试只测一件事，正常路径与异常路径分开写；
- 不访问真实网络：需要响应对象时用 `FakeResponse` 伪造；
- 提交前先跑 `python -m pytest tests -o addopts=""`，全绿再提交。

## CI

GitHub Actions 中已拆成两个独立 job：

- **框架单测**：`pytest tests`（本目录，秒级，无需 Java）
- **接口用例**：`pytest testcases`（真实接口调用 + Allure 报告）

任何一个 job 失败，在 Actions 页面能一眼区分：是框架代码坏了，还是接口/环境问题。
