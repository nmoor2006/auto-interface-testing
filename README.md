# 接口自动化测试框架（pytest + YAML + Allure）

一个**数据驱动 + 关键字驱动**的接口自动化测试框架：测试用例用 YAML 描述（请求、断言、变量提取、生命周期），
pytest 自动收集 `datas/` 下的 YAML 文件并参数化执行，Allure 生成可视化报告，GitHub Actions 提供双 job CI
（框架单测 + 接口用例，含 ruff / mypy 静态门禁）。新增接口用例只需写 YAML，不用改代码。

---

## 一、特性

- **YAML 用例**：请求、断言、变量提取全部用 YAML 描述，零代码加用例
- **自动收集**：`datas/*.yaml` 自动参数化成 pytest 用例，一个文件即一条用例
- **关键字驱动**：`request` / `response` / `extract` 三个关键字覆盖"发请求 → 校验响应 → 提取变量"
- **多环境**：`config/env.yaml` 中按环境区分 `base_url`、`timeout`，用 `TEST_ENV` 环境变量切换
- **多域名**：`url` 也可直接写完整 `http(s)` 地址，同一套件内可混合测试多个域名或第三方公开 API
- **三种断言**：HTTP 状态码、JSON 子集递归断言、响应文本通配符断言
- **变量链路**：jsonpath / 正则提取响应数据为变量，通过 `${变量名}` 在后续请求参数、请求体、请求头、断言期望值中复用
- **日志完善**：控制台实时日志 + 文件日志（`logs/pytest.log`），均在 `pytest.ini` 统一配置
- **Allure 报告**：每条用例自动生成 Allure 结果，失败时附带完整请求/响应日志
- **用例级 Session 复用**：同一条用例内的多个请求共享 Cookie 与连接池，登录态自动延续
- **用例生命周期**：YAML 支持 `setup`（前置）/ `steps`（主流程）/ `teardown`（清理，无论成败都执行）
- **静态门禁 + CI**：`ruff` 风格检查 + `mypy` 类型检查，GitHub Actions 双 job 自动执行

---

## 二、目录结构

```
pytest project1/
├── commons/                     # 通用能力层
│   ├── extractor.py             # 数据提取：jsonpath、正则
│   ├── requestor.py             # requests 封装：统一日志与异常
│   ├── validator.py             # 响应断言：状态码 / JSON 子集 / 文本
│   └── yaml_loader.py           # YAML 读取、环境配置加载
├── config/
│   ├── env.yaml                 # 多环境配置（base_url、timeout）
│   └── settings.py              # 项目路径与环境变量（DATA_DIR/LOG_DIR/ENV）
├── core/
│   └── runner.py                # 用例执行引擎：关键字分发、变量替换、上下文管理
├── domains/                     # 领域适配层（薄封装，语义化客户端）
│   └── ecommerce/
│       ├── client.py            # 电商客户端：登录/首页/分类/搜索/地区/文章
│       └── example.py           # 真实调用示例（python -m domains.ecommerce.example）
├── datas/                       # ★ YAML 测试用例（自动收集执行）
│   ├── article_detail.yaml
│   ├── home_index.yaml
│   ├── JSONPlaceholder.yaml
│   ├── dummyjson.yaml
│   ├── login.yaml
│   ├── login_wrong_pwd.yaml
│   ├── search_by_category.yaml
│   └── session_demo.yaml
├── testcases/
│   └── test_api.py              # pytest 入口：参数化 datas/*.yaml
├── tests/                       # ★ 框架单元测试（纯本地，不依赖网络）
│   ├── conftest.py              # 公共 fixture（runner）
│   ├── test_extractor.py        # 数据提取（jsonpath / 正则）
│   ├── test_runner_dispatch.py  # 关键字分发
│   ├── test_runner_extract.py   # extract 步骤（伪造响应）
│   ├── test_runner_lifecycle.py # 用例生命周期与 Session（setup/teardown、close）
│   ├── test_runner_request.py   # 请求构造与 URL 拼接（monkeypatch）
│   ├── test_runner_variables.py # ${变量} 替换
│   └── test_validator.py        # JSON 子集断言
├── doc2case/                    # 文档驱动用例生成工具（开发中）
│   ├── openapi_parser.py        # OpenAPI 3.0 文档 → 接口清单
│   ├── generator.py             # 接口清单 → YAML 用例（纯函数）
│   ├── generate.py              # 命令行入口（python -m doc2case.generate）
│   ├── run.py                   # 一条龙入口（python -m doc2case.run）
│   ├── cli.py                   # 命令行入口（python -m doc2case.cli）
│   ├── auth.py                  # 鉴权配置：登录步骤、token 注入
│   └── samples/
│       ├── petstore-mini.json   # 解析示例（最小 OpenAPI 文档）
│       └── dummyjson-auth.json  # 鉴权示例（DummyJSON /auth/me）
├── logs/                        # 运行日志（已 gitignore）
├── report/                      # Allure 结果（已 gitignore）
├── .github/
│   └── workflows/
│       └── api-tests.yml        # CI：双 job（框架单测 + 接口用例，含 ruff/mypy）
├── conftest.py                  # 日志初始化
├── pytest.ini                   # pytest 配置（Allure、日志格式）
├── pyproject.toml               # ruff / mypy 静态检查配置
├── requirements.txt             # 运行时依赖
├── requirements-dev.txt         # 开发依赖（ruff、mypy，版本锁定）
└── README.md
```

---

## 三、环境要求与安装

- Python 3.10+（当前在 3.13.7 上验证通过）
- 查看 Allure 报告需要本机安装 [Allure 命令行](https://allurereport.org/docs/install/)（可选）

```bash
pip install -r requirements.txt
```

依赖：`pytest`、`requests`、`PyYAML`、`jsonpath`、`allure-pytest`。

### 开发依赖与静态检查（可选，改框架代码时需要）

如果想改框架代码（`commons/`、`core/`、`tests/` 等），先安装开发依赖：

```bash
pip install -r requirements-dev.txt
```

在本地执行与 CI 相同的检查（建议提交前跑一遍）：

```bash
ruff check .                  # 代码风格检查（规则见 pyproject.toml）
ruff format . --check         # 格式检查（去掉 --check 可自动格式化）
mypy core commons config domains doc2case   # 类型检查
pytest tests -o addopts=""    # 框架单元测试（39 条，纯本地不发网络请求）
```

- 以上检查与 GitHub Actions 的“框架单测”job 一一对应，**任何一项失败 CI 都会变红**；
- `-o addopts=""` 用于临时去掉 `pytest.ini` 里的 Allure 参数，避免单测结果混入 `report/allure-results`；
- 版本锁定在 `requirements-dev.txt`（`ruff`、`mypy`），规则配置在 `pyproject.toml`；
- 接口用例（`datas/*.yaml`）仍用 `pytest` / `pytest testcases -v` 运行，由第二个 job 执行。

---

## 四、快速开始

### 1. 配置被测环境

`config/env.yaml`：

```yaml
test:
  base_url: http://116.62.63.211   # 只写协议+域名，接口路径写在用例的 url 里
  timeout: 10
prod:
  base_url: https://api.example.com
  timeout: 20
```

### 2. 运行用例

```bash
pytest                              # 运行全部用例
pytest testcases/test_api.py -v     # 查看每条用例名
```

### 3. 只运行某一条用例

用 `-k` 按用例名/文件名做关键词过滤：

```bash
pytest -k JSONPlaceholder -v            # 只跑 JSONPlaceholder.yaml
pytest -k "login or home_index" -v      # 同时跑多个文件
pytest -k "not login" -v                # 排除登录相关用例
pytest --collect-only -q                # 先看有哪些用例（以及完整 id）
```

### 4. 切换环境

```bash
set TEST_ENV=prod && pytest         # Windows CMD
$env:TEST_ENV="prod"; pytest        # PowerShell
```

### 5. 查看 Allure 报告

```bash
pytest                                        # 结果写入 report/allure-results
allure serve report/allure-results            # 启动本地报告服务
```

---

## 五、用例编写说明

### 5.1 文件结构

```yaml
name: 用例名称
description: 用例说明
setup:                     # 可选：前置步骤（登录、造数据）
  - request: { ... }
  - response: { ... }
steps:                     # 必填：主流程
  - request: { ... }       # 发请求
  - response: { ... }      # 校验上一个请求的响应
  - extract: { ... }       # 从上个响应提取变量
teardown:                  # 可选：清理步骤（登出、删数据），无论成败都执行
  - request: { ... }
```

### 5.2 request（请求）

| 字段 | 说明 |
| --- | --- |
| `method` | 请求方法，默认 `GET` |
| `url` | 以 `/` 开头的接口路径，与 `base_url` 拼接；也可直接写完整 `http` 地址 |
| `params` | URL 查询参数 |
| `json` | JSON 请求体 |
| `headers` | 请求头 |
| `timeout` | 超时时间，默认取环境配置 |

> 除 `method`、`url` 外的字段会原样透传给 `requests.request()`，因此 `data`、`cookies`、`files` 等同样可用。

### 5.3 response（断言）

| 字段 | 说明 |
| --- | --- |
| `status_code` | 期望 HTTP 状态码 |
| `json` | 期望的 JSON **子集**：递归比对，响应中多出来的字段会被忽略 |
| `text` | 期望响应文本，`fnmatch` 通配符匹配，如 `*"code":0*` |

### 5.4 extract（变量提取）

```yaml
- extract:
    token:
      type: jsonpath        # jsonpath（默认）或 regex
      expr: $.data.token
```

提取结果写入执行上下文，后续用 `${token}` 引用；一个 `extract` 步骤可同时提取多个变量。
**注意**：`request` 步骤之后必须紧跟 `response` 或 `extract`，它们读取的是"当前响应"。

### 5.5 完整示例：变量链路

```yaml
name: 商品分类-按分类搜索商品
steps:
  - request:
      method: GET
      url: /shop/api.php
      params: { s: goods/category }
  - response:
      status_code: 200
      json: { code: 0, msg: success }
  - extract:
      cate_id:   { type: jsonpath, expr: $.data.category[0].id }
      cate_name: { type: jsonpath, expr: $.data.category[0].name }
  - request:
      method: GET
      url: /shop/api.php
      params:
        s: search/index
        category_id: ${cate_id}          # 提取的变量作为请求参数
  - response:
      text: '*${cate_name}*'              # 提取的变量作为文本断言
      json:
        data:
          search_map_info:
            category:
              name: ${cate_name}          # 提取的变量作为 JSON 断言期望值
```

### 5.6 测试第三方公开接口

`url` 以 `http` 开头时会**直接使用、不再拼接 `base_url`**，因此可以直接测试公网 API（如 JSONPlaceholder、httpbin 等）：

```yaml
name: JSONPlaceholder-文章查询与创建
steps:
  - request:
      method: GET
      url: https://jsonplaceholder.typicode.com/posts/1
      timeout: 15
  - response:
      status_code: 200
      json: { id: 1, userId: 1 }
  - extract:
      post_title: { type: jsonpath, expr: $.title }
  - request:
      method: POST
      url: https://jsonplaceholder.typicode.com/posts
      json:
        title: ${post_title}
        body: 来自自动化测试
        userId: 1
  - response:
      status_code: 201
      json: { id: 101, userId: 1 }
```

注意事项：

- **随机/动态字段**（随机图片 URL、随机名言、时间戳等）不要断言具体值，只断言固定结构（如 `status: success`）或改用 `text` 通配符；
- 接口返回**非空数组**且长度不固定时，不要整体断言（数组断言是"长度 + 逐项"全量比较）；
- 公网服务可能限流或波动，建议设置合理的 `timeout`，避免高频运行。

### 5.7 Session 复用与用例生命周期

**Session 复用**：每一条用例对应一个 `Runner`，`Runner` 内置一个 `requests.Session`；
同一条用例内的多个 `request` 自动复用同一个 Session，因此：

- Cookie 自动保存/回传（登录后无需手动拼 `Cookie` / `token`）；
- 复用 TCP/TLS 连接，多请求用例更快；
- 想统一加 `headers`、超时、代理、重试，改这一个 Session 即可。

**用例生命周期**：`setup` → `steps` → `teardown` 依次执行，`teardown` 放在 `finally` 中，
**即使 `steps` 断言失败也会执行**，最后自动 `session.close()` 释放连接。

```yaml
name: Session 复用演示
setup:
  - request: { method: GET, url: https://httpbin.org/get }
steps:
  - request: { method: GET, url: https://httpbin.org/cookies/set?session_id=abc123 }
  - request: { method: GET, url: https://httpbin.org/cookies }
  - response: { status_code: 200, json: { cookies: { session_id: abc123 } } }
teardown:
  - request: { method: GET, url: https://httpbin.org/cookies/delete?session_id }
```

> 注意：`run()` 结束后 Session 已关闭，`Runner` 不可复用；`test_api.py` 每条用例都新建 Runner，因此无需手动管理。

### 5.8 电商领域层：用 Python 客户端测真实电商接口

除了 YAML 用例，框架还提供**电商领域层**（`domains/ecommerce/`），把「发请求 + 解析业务码」
封装成语义化方法，测试代码可以直接面向业务写断言：

```python
from domains.ecommerce.client import EcommerceClient, EcommerceError

client = EcommerceClient("http://116.62.63.211", timeout=10)
r = client.categories()
assert r.ok and r.data["category"][0]["name"] == "数码办公"
client.close()
```

| 方法 | 参数 | 说明 |
| --- | --- | --- |
| `login(account, pwd, login_type)` | 账号 / 密码 / 登录方式 | 登录，业务失败抛 `EcommerceError` |
| `home()` | 无 | 首页导航、轮播图 |
| `categories()` | 无 | 商品分类列表 |
| `search(keyword, category_id, brand_id, page)` | 关键词 / 分类 / 品牌 / 页码 | 搜索与筛选，返回品牌、分类、价格区间、规格 |
| `regions()` | 无 | 地区数据 |
| `article(article_id)` | 文章 ID | 文章详情与上下篇 |
| `close()` | 无 | 关闭 Session |

- 每个方法返回 `EcommerceResult`：`.status_code`（HTTP 码）、`.code`（业务码）、`.msg`、`.data`、`.raw`，`.ok` 判断业务成功；
- 业务码非 0 时抛 `EcommerceError`（`.code` / `.msg` / `.service`），与 HTTP 错误（`raise_for_status`）区分；
- 接入真实系统时改 `base_url` / `service_path` / `service_param` 三个构造参数即可；
- 运行示例：`python -m domains.ecommerce.example`（真实调用演示商城）；离线单测在 `tests/test_ecommerce_client.py`。

---

## 六、执行流程

```
pytest
  └── testcases/test_api.py            # 参数化 datas/*.yaml
        └── yaml_loader.read_yaml()    # 读取用例
              └── Runner.run(steps, setup, teardown)   # setup → steps → teardown（finally 保证清理）
                    ├── Runner 持有 requests.Session（同用例共享 cookie / 连接池）
                    ├── request  → 变量替换 → 拼接 base_url → send_request(session=...) → 响应存入 context
                    ├── response → 取出 context['response'] → validator.validate_response()
                    ├── extract  → extractor 提取 → 写入 context，供后续 ${变量} 使用
                    └── finally  → 执行 teardown → session.close()
```

- `core/runner.py` 负责关键字分发与 `${变量}` 递归替换（支持 dict / list / str 嵌套结构）
- `commons/validator.py` 的 JSON 断言是**子集比较**，只校验用例中写到的字段
- 日志：控制台按 `pytest.ini` 的 `log_cli` 实时输出，同时写入 `logs/pytest.log`

---

## 七、内置用例清单

| 用例文件 | 覆盖场景 | 演示的框架能力 |
| --- | --- | --- |
| `home_index.yaml` | 商城首页、地区数据公开接口冒烟 | 状态码 / JSON 子集（空数组）/ text 通配符三种断言 |
| `search_by_category.yaml` | 商品分类 → 按分类搜索商品 | jsonpath 多变量提取 + `${变量}` 用于请求与断言 |
| `article_detail.yaml` | 文章详情 + 上/下一篇联动 | 多步骤串联、提取值跨请求校验 |
| `login.yaml` | 登录成功 + 未鉴权访问受限接口 | POST JSON 请求体、多步骤串联 |
| `login_wrong_pwd.yaml` | 密码错误、密码格式不合法 | 负向用例、错误码断言 |
| `JSONPlaceholder.yaml` | JSONPlaceholder 公开接口：GET 详情 → 提取标题 → POST 创建 | 完整 URL、jsonpath 提取、POST 请求体、201 状态码断言 |
| `dummyjson.yaml` | DummyJSON：登录拿 JWT → 商品列表/详情 → 带 Authorization 头访问 /auth/me | 完整 URL、jsonpath 提取 accessToken、headers 带变量、变量用于 JSON 断言 |
| `session_demo.yaml` | httpbin：Set-Cookie → 复用 Session 读回 Cookie → teardown 删除 | setup/steps/teardown 生命周期、用例级 Session 复用 |

> 其中前 5 条用例针对演示环境 `http://116.62.63.211/shop/api.php`（公开学习用商城接口）；
> `JSONPlaceholder.yaml` 访问 [JSONPlaceholder](https://jsonplaceholder.typicode.com)，`session_demo.yaml` 访问 [httpbin](https://httpbin.org)，`dummyjson.yaml` 访问 [DummyJSON](https://dummyjson.com)，均通过完整 URL 演示第三方公开接口与鉴权链路。

---

## 八、已知限制与注意事项

1. **变量替换统一转字符串**：`${var}` 替换后是字符串。若提取到的是数字，用它断言数字字段会因 `3` 与 `'3'` 类型不同而失败——数字字段建议直接写字面量。
2. **数组断言是全量比较**：JSON 断言对数组按"长度 + 逐项"比较，因此长度会变化的非空数组不适合整体断言；可改用 `text` 通配符，或先用 jsonpath 提取再断言。
3. **断言是子集比较**：`json` 只校验用例写明的字段，响应多出的字段不影响结果；这可以避免接口新增字段导致用例大面积失败。
4. **演示环境接口契约**：该商城登录接口成功时只返回 `code:0/msg:登录成功`，不返回 `token`/`username`，且未登录访问 `user/index` 等一律返回 `code:-1000 非法访问`，所以内置用例只覆盖公开接口与失败分支。换成真实项目接口后，可按 5.5 的写法补充 token 提取与鉴权链路。
5. **演示账号**：用例中的账号密码是演示环境的公开测试账号，仅用于学习。
6. **公网接口的稳定性**：JSONPlaceholder 等第三方公开接口存在限流与波动，建议设置合理的 `timeout` 并在 CI 中控制运行频率；遇到 5xx/超时先确认服务端状态。

---

## 九、后续可扩展方向

- 新增关键字：`db`（数据库校验）、`script`（自定义脚本）、`sleep`（等待）
- 用例内数据驱动：一份 YAML 支持多组参数
- 用例间依赖与跨用例共享登录态（会话级夹具）
- 断言增强：正则匹配、JSON Schema 校验、数组"包含"断言
- Mock 能力（responses 拦截）、请求/响应信息写入 Allure、日志脱敏
- 与接口文档（Swagger/YApi）打通，自动生成 YAML 用例模板

---

## 十、文档驱动用例生成（doc2case，开发中）

`doc2case/` 是「文档驱动用例生成」工具：**第一步把 OpenAPI 3.0 文档解析成接口清单，第二步把接口清单生成 YAML 用例，第三步一条龙自动执行并汇总结果，第四步按 `security` 声明生成登录前置并注入 token**，后续阶段会对外提供 Web 界面。

```bash
# 一条龙（推荐）：解析 → 生成 → 执行 → 汇总
python -m doc2case.run doc2case/samples/petstore-mini.json --assert-level status
python -m doc2case.run openapi.json --base-url https://petstore3.swagger.io --summary result.json

# 第一步：解析文档 → 接口清单
python -m doc2case.cli doc2case/samples/petstore-mini.json     # 打印接口清单
python -m doc2case.cli openapi.yaml --out interfaces.json      # 写入文件

# 第二步：接口清单 → YAML 用例（默认写入 datas/gen/）
python -m doc2case.generate interfaces.json --out-dir datas/gen

# 第四步：带鉴权的一条龙（登录 → 提取 token → Authorization: Bearer ${token}）
python -m doc2case.run openapi.json --login-url https://dummyjson.com/auth/login \
  --login-json '{"username":"emilys","password":"emilyspass"}' --token-path $.accessToken
```

一条龙参数：`--out-dir` 用例落盘目录（默认临时目录、跑完自动清理）、`--assert-level status|fields`、
`--base-url`、`--timeout`、`--summary` 把逐条结果写成 JSON、`--keep` 保留临时目录。全部用例通过退出码为 0，否则为 1。

鉴权参数（受保护接口才会用到）：`--login-url` 登录接口；`--login-method`（默认 POST）；`--login-params` /
`--login-json` / `--login-headers` 登录请求；`--login-status` 登录成功状态码（默认 200）；
`--token-path` 从登录响应提取 token 的 jsonpath（默认 `$.token`）。未提供 `--login-url` 时，
受保护用例会注明「需要鉴权」但不会携带 token。

生成参数：

- `--assert-level status|fields`：只断状态码 / 状态码 + 关键字段（默认 fields）；
- `--dry-run` 只打印不落盘；`--force` 覆盖已存在文件。

生成规则（简版）：

- 参数值优先级：`example` > `enum[0]` > 按类型默认值（integer=1、string="test"、boolean=true、array=[值]）；
- query/header：required 必带；可选参数带 `example` 的才带；
- 请求体：取 `application/json` schema 生成；path 参数 `{name}` 替换为示例值；
- 断言：取第一个 2xx 状态码；`fields` 级别再断言响应 schema 的 `required` 字段（缺省取前 3 个）；
  数组响应只断言状态码（避免「长度 + 逐项」全量比较的误报）；
- 鉴权：接口声明 `security`（或继承全局 security）时优先取第一个 header/query 型 scheme；
  提供登录参数则生成 `setup`（登录 → 提取 token），并给请求加 `Authorization: Bearer ${token}`（或 apiKey `header`/`query`）；
  未提供登录参数则只加说明；`security: []` 视为公开接口；
- 无法生成的接口（OPTIONS/HEAD、非 JSON 请求体、无 2xx）跳过并打印原因。

生成的用例是**草稿**：schema 缺 `example` 时用类型默认值，真实字段通常需要人工微调；
`datas/gen/` 不参与 `datas/*.yaml` 自动收集，避免生成物污染手写用例与 CI；鉴权链路已支持（见上面的登录参数），示意如下：

```yaml
name: getCurrentUser-当前登录用户
setup:                          # 登录 → 提取 token，由 --login-* 参数生成
  - request:
      method: POST
      url: https://dummyjson.com/auth/login
      json: { username: emilys, password: emilyspass }
  - response: { status_code: 200 }
  - extract:
      token: { type: jsonpath, expr: $.accessToken }
steps:
  - request:
      method: GET
      url: https://dummyjson.com/auth/me
      headers: { Authorization: Bearer ${token} }   # 受保护接口自动注入
  - response: { status_code: 200 }
```

每个接口包含以下字段：

| 字段 | 说明 |
| --- | --- |
| `method` / `path` | 请求方法与路径 |
| `server_url` | 文档 `servers[0].url`（生成用例时作为 base_url 前缀） |
| `operationId` / `summary` / `tags` | 文档中的标识、说明、分组 |
| `parameters` | 合并 path 级与 operation 级参数，解析 `$ref`，含 `in`、`required`、`type`、`example` |
| `request_body` | 请求体（按媒体类型拆分，解析 `$ref`） |
| `responses` | 响应（状态码 → 描述 + 媒体类型 + schema） |

要求与限制：只支持本地 `$ref`（`#/components/...`）；暂不支持回调、Webhook，以及 `oneOf/anyOf/allOf` 的展开合并。

---

## 十一、说明

本仓库为开源学习项目，代码与用例仅供个人学习与交流使用，欢迎参考、交流与指正。
用例中的账号密码均为演示环境的公开测试账号，不涉及任何真实用户数据。
