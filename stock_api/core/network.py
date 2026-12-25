"""网络与客户端真实 IP 提取工具。"""

from ipaddress import IPv6Address, ip_address

from fastapi import Request

from core.config import settings


def _clean_ip(raw: object) -> str:
    if not isinstance(raw, str) or "%" in raw:
        return ""
    try:
        address = ip_address(raw.strip())
    except ValueError:
        return ""
    if isinstance(address, IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return str(address)


def get_client_ip(request: Request) -> str:
    """
    仅当请求来自受信任的反向代理时解析代理头。

    从 X-Forwarded-For 最右端逆序跳过受信任代理 IP，取第一个非受信任 IP，
    防止客户端伪造请求头最左侧 IP 绕过限流与风控。
    """
    client = getattr(request, "client", None)
    direct_ip = _clean_ip(getattr(client, "host", None))
    if not direct_ip:
        return "unknown"
    trusted_proxies = {_clean_ip(ip) for ip in settings.TRUSTED_PROXY_IPS} - {""}
    if direct_ip not in trusted_proxies:
        return direct_ip

    headers = getattr(request, "headers", None)
    if headers is None:
        return direct_ip

    forwarded = headers.get("X-Forwarded-For")
    if forwarded is not None:
        for raw in reversed(forwarded.split(",")):
            hop = _clean_ip(raw)
            if not hop:
                return "unknown"
            if hop not in trusted_proxies:
                return hop
        return "unknown"

    x_real_ip = _clean_ip(headers.get("X-Real-IP"))
    if x_real_ip and x_real_ip not in trusted_proxies:
        return x_real_ip

    return "unknown"
