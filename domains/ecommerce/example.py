"""电商领域层示例：真实调用演示商城，验证各方法。

运行方式（在项目根目录）：
    python -m domains.ecommerce.example
"""

from domains.ecommerce.client import EcommerceClient, EcommerceError

BASE_URL = "http://116.62.63.211"


def main() -> None:
    client = EcommerceClient(BASE_URL, timeout=10)
    try:
        print("== 首页 ==")
        print("  ", client.home())

        print("== 商品分类 ==")
        r = client.categories()
        print("  首个分类:", r.data["category"][0]["name"], "|", r.data["category"][0]["vice_name"])

        print("== 关键词搜索（手机）==")
        r = client.search(keyword="手机")
        print("  命中品牌数:", len(r.data.get("brand_list") or []))

        print("== 分类筛选搜索（category_id=1 数码办公）==")
        r = client.search(category_id=1)
        print("  命中分类:", r.data["search_map_info"]["category"]["name"])

        print("== 登录（正确密码）==")
        print("  ", client.login("beifan_1105", "beifan_1105"))

        print("== 登录（错误密码，应抛业务错误）==")
        try:
            client.login("beifan_1105", "wrong_password")
        except EcommerceError as e:
            print("  捕获:", e)
    finally:
        client.close()
        print("\nSession 已关闭")


if __name__ == "__main__":
    main()
