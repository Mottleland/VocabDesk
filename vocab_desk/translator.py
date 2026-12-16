import html
import json
import socket
import ssl
from http.client import HTTPException, RemoteDisconnected
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, getproxies, proxy_bypass, urlopen


class TranslationError(Exception):
    pass


def network_message(exc, host):
    reason = exc.reason if isinstance(exc, URLError) else exc
    if isinstance(reason, FileNotFoundError):
        return "安全连接组件缺失，请检查安装文件"
    if isinstance(reason, ssl.SSLCertVerificationError):
        return "证书验证失败，请检查系统时间和证书"
    if isinstance(reason, TimeoutError):
        return "网络连接或读取响应超时"
    if isinstance(reason, socket.gaierror):
        return "域名解析失败，请检查 DNS 设置"
    if isinstance(reason, ConnectionError) and getproxies().get("https") and not proxy_bypass(host):
        return "经系统代理的连接中断，请检查代理或上游服务"
    if isinstance(reason, ssl.SSLError):
        return "安全连接失败，请检查网络设置"
    if isinstance(reason, (ConnectionResetError, RemoteDisconnected)):
        return "连接已中断，请稍后重试"
    if isinstance(reason, ConnectionRefusedError):
        return "连接被拒绝，请检查网络设置"
    return "无法连接翻译服务，可手动填写"


def translate(word, code):
    word = word.strip()
    if not word:
        raise TranslationError("请先输入单词")
    if len(word.encode("utf-8")) > 500:
        raise TranslationError("查询内容超过 500 字节，请缩短")
    params = urlencode({"q": word, "langpair": f"{code}|zh-CN"})
    request = Request("https://api.mymemory.translated.net/get?" + params,
                      headers={"User-Agent": "VocabDesk/1.0"})
    try:
        with urlopen(request, timeout=12) as response:
            data = json.load(response)
    except HTTPError as exc:
        if exc.code == 429:
            raise TranslationError("查询额度已用尽，可手动填写") from exc
        raise TranslationError(f"查询服务异常（HTTP {exc.code}），可手动填写") from exc
    except (OSError, HTTPException) as exc:
        raise TranslationError(network_message(exc, request.host)) from exc
    except (ValueError, RecursionError) as exc:
        raise TranslationError("查询结果解析失败，可手动填写") from exc

    if not isinstance(data, dict):
        raise TranslationError("查询结果格式异常，可手动填写")
    status = str(data.get("responseStatus"))
    if status == "429" or data.get("quotaFinished") is True:
        raise TranslationError("查询额度已用尽，可手动填写")
    if status != "200":
        raise TranslationError("查询失败，可手动填写")
    result = data.get("responseData")
    value = result.get("translatedText") if isinstance(result, dict) else None
    text = html.unescape(value).strip() if isinstance(value, str) else ""
    if not text:
        raise TranslationError("未查到释义，可手动填写")
    return text
