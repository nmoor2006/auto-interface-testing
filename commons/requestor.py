"""
封装请求发送：统一超时、日志、异常；传入 session 时复用 cookie 与连接池。
"""

import logging

import requests

logger=logging.getLogger(__name__) #__name__ 是 Python 的一个内置变量，表示当前模块的名称

def send_request(method:str,url:str,*,session:requests.Session|None=None,**kwargs)->requests.Response:
    """发送HTTP请求，记录请求和响应简要信息"""
    logger.info(f"发送请求：{method.upper()} {url}")
    if 'params' in kwargs:
        logger.debug(f"查询参数：{kwargs['params']}")

    if 'json' in kwargs:
        logger.debug(f"JSON请求体：{kwargs['json']}")

    try:
        if session is not None:
            # 走 Session：自动保存/回传 cookie、复用 TCP/TLS 连接
            resp=session.request(method,url,**kwargs)
        else:
            # 无 Session：行为与改造前一致（每次临时 session）
            resp=requests.request(method,url,**kwargs)
        logger.info(f"响应状态码：{resp.status_code}")
        return resp

    except Exception as e:
        logger.info(f"异常：{e}")
        raise
