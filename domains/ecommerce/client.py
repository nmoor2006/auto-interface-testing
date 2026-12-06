"""电商领域客户端。

在通用请求引擎（commons/requestor.py 的 send_request）之上，封装电商常用接口，
把「发请求 + 解析业务码」收拢成语义化方法，让测试代码直接面向业务写断言。

设计原则：
    1. 领域层要薄：只做「语义化调用 + 结果解析」，不复制引擎的请求/断言能力；
    2. 引擎保持通用：本客户端复用 send_request（日志、Session、超时统一由引擎负责）；
    3. 面向真实接口：构造参数（base_url/service_path/service_param）可按真实系统调整。
"""

from __future__ import annotations

from typing import Any

import requests

from commons.requestor import send_request


class EcommerceError(Exception):
    """业务错误：HTTP 正常，但业务码 code != 0。

    属性：
        code:    业务码（如 -4 密码错误、-3 账号不存在、-1 参数有误）
        msg:     业务提示语
        service: 出错的服务名
    """

    def __init__(self, code: int, msg: str, service: str) -> None:
        self.code = code
        self.msg = msg
        self.service = service
        super().__init__(f"业务错误[{service}] code={code}: {msg}")


class EcommerceResult:
    """一次接口调用的解析结果。

    属性：
        status_code: HTTP 状态码
        code:        业务码（约定 0 为成功）
        msg:         业务提示语
        data:        业务数据（dict / list / 空字符串等）
        raw:         完整响应 JSON（需要取未包装字段时用）
    """

    def __init__(self, status_code: int, code: int, msg: str, data: Any, raw: dict[str, Any]) -> None:
        self.status_code = status_code
        self.code = code
        self.msg = msg
        self.data = data
        self.raw = raw

    @property
    def ok(self) -> bool:
        """业务码是否为 0（成功）。"""
        return self.code == 0

    def __repr__(self) -> str:
        shape = list(self.data) if isinstance(self.data, dict) else type(self.data).__name__
        return f"EcommerceResult(code={self.code}, msg={self.msg!r}, data={shape})"


class EcommerceClient:
    """电商领域客户端。

    构造参数：
        base_url:       服务根地址（不含接口路径），如 "http://116.62.63.211"
        timeout:        默认超时秒数，默认 10
        session:        可复用的 requests.Session，缺省自建（用完调 close()）
        headers:        统一请求头，如 {"Authorization": "Bearer xxx"}
        service_param:  服务名所在参数名，默认 "s"（ThinkPHP 风格，真实系统可改）
        service_path:   接口路径前缀，默认 "/shop/api.php"

    使用示例：
        client = EcommerceClient("http://116.62.63.211")
        r = client.categories()
        assert r.ok and r.data["category"][0]["name"] == "数码办公"
        client.close()
    """

    def __init__(
        self,
        base_url: str,
        timeout: int = 10,
        session: requests.Session | None = None,
        headers: dict[str, str] | None = None,
        service_param: str = "s",
        service_path: str = "/shop/api.php",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = session or requests.Session()
        self.headers = dict(headers or {})
        self.service_param = service_param
        self.service_path = service_path

    def _call(
        self,
        service: str,
        method: str = "GET",
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        check_code: bool = True,
    ) -> EcommerceResult:
        """调用一个电商服务，解析并返回结果。

        参数：
            service:     服务名，如 "goods/category"、"user/login"
            method:      HTTP 方法，默认 GET
            params:      查询参数（自动合并 service_param=service，值为 None 的会被忽略）
            json:        JSON 请求体（POST 时用）
            check_code:  True 时业务码 != 0 抛 EcommerceError；False 时原样返回
        """
        url = f"{self.base_url}{self.service_path}"

        query: dict[str, Any] = {self.service_param: service}
        for k, v in (params or {}).items():
            if v is not None:
                query[k] = v

        request_kwargs: dict[str, Any] = {
            "params": query,
            "headers": self.headers,
            "timeout": self.timeout,
        }
        if json is not None:
            request_kwargs["json"] = json

        resp = send_request(method, url, session=self.session, **request_kwargs)
        resp.raise_for_status()

        body: dict[str, Any] = resp.json()  # 电商接口约定返回 JSON：{code, msg, data}
        code = body.get("code", 0)
        msg = body.get("msg", "")
        data = body.get("data")

        if check_code and code != 0:
            raise EcommerceError(code, msg, service)

        return EcommerceResult(resp.status_code, code, msg, data, body)

    # ---------- 电商业务方法 ----------

    def login(self, account: str, pwd: str, login_type: str = "username") -> EcommerceResult:
        """登录。

        参数：
            account:    账号
            pwd:        密码
            login_type: 登录方式（默认 username，按真实接口可传 phone/email 等）
        返回：成功时 data 为登录结果（本演示商城 data.body_html 为空字符串）。
        """
        return self._call(
            "user/login",
            method="POST",
            json={"accounts": account, "pwd": pwd, "type": login_type},
        )

    def home(self) -> EcommerceResult:
        """商城首页。data.navigation 为导航，data.banner_list 为轮播图。"""
        return self._call("index/index")

    def categories(self) -> EcommerceResult:
        """商品分类。data.category 为 [{id, pid, name, vice_name, ...}]。"""
        return self._call("goods/category")

    def search(
        self,
        keyword: str | None = None,
        category_id: int | None = None,
        brand_id: int | None = None,
        page: int | None = None,
    ) -> EcommerceResult:
        """商品搜索 / 筛选。

        参数：
            keyword:     关键词（对应接口 wd 参数）
            category_id: 分类 ID
            brand_id:    品牌 ID
            page:        页码
        返回：data 含 search_map_info（命中分类/品牌）、brand_list、category_list、
              screening_price_list（价格区间）、goods_spec_list（规格）等筛选信息。
        """
        return self._call(
            "search/index",
            params={"wd": keyword, "category_id": category_id, "brand_id": brand_id, "page": page},
        )

    def regions(self) -> EcommerceResult:
        """地区数据（省/市/区）。"""
        return self._call("region/index")

    def article(self, article_id: int) -> EcommerceResult:
        """文章详情。

        参数：
            article_id: 文章 ID
        返回：data.data 为文章内容，data.last_next 为上一篇/下一篇。
        """
        return self._call("article/detail", params={"id": article_id})

    def close(self) -> None:
        """关闭 Session，释放连接池。"""
        self.session.close()
