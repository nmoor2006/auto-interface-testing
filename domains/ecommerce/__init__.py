"""电商领域层：封装电商常用接口，返回已解析的业务结果。"""

from domains.ecommerce.client import EcommerceClient, EcommerceError, EcommerceResult

__all__ = ["EcommerceClient", "EcommerceError", "EcommerceResult"]
