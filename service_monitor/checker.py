# coding:utf-8
"""
服务健康探针模块
对目标服务执行 HTTP 健康检查，支持响应延迟测量与状态验证
采用 requests 独立 Session，显式禁用任何网络代理以直连内网
"""
import time
import logging
from typing import Optional
from dataclasses import dataclass
import requests

from config import config

logger = logging.getLogger(__name__)


@dataclass
class CheckResult:
    is_healthy: bool
    latency_ms: float
    error_msg: str = ""
    status_code: Optional[int] = None


class HealthChecker:
    """健康检查器"""

    def __init__(self):
        self.target_url = config.TARGET_URL
        self.timeout = config.TIMEOUT_SECONDS
        self._session = requests.Session()
        # 严格禁用环境代理，防止内网请求被误路由到外网代理
        self._session.trust_env = False

    def check(self, target_url: Optional[str] = None) -> CheckResult:
        """
        执行单次健康检查
        返回 CheckResult(is_healthy, latency_ms, error_msg, status_code)
        """
        url = target_url or self.target_url
        start_time = time.perf_counter()

        try:
            response = self._session.get(url, timeout=self.timeout)
            latency_ms = (time.perf_counter() - start_time) * 1000.0

            if response.status_code != 200:
                return CheckResult(
                    is_healthy=False,
                    latency_ms=latency_ms,
                    status_code=response.status_code,
                    error_msg=f"HTTP 状态码异常: {response.status_code}"
                )

            # 验证响应内容
            try:
                data = response.json()
                status = data.get("data", {}).get("status") if isinstance(data.get("data"), dict) else None
                if data.get("success") is True and status == "healthy":
                    return CheckResult(
                        is_healthy=True,
                        latency_ms=latency_ms,
                        status_code=200,
                        error_msg=""
                    )
                else:
                    return CheckResult(
                        is_healthy=False,
                        latency_ms=latency_ms,
                        status_code=200,
                        error_msg=f"健康检查响应数据异常: {data.get('message', 'status 非 healthy')}"
                    )
            except Exception as json_err:
                return CheckResult(
                    is_healthy=True,
                    latency_ms=latency_ms,
                    status_code=200,
                    error_msg=f"JSON解析警告: {json_err}"
                )

        except requests.exceptions.ConnectTimeout:
            latency_ms = (time.perf_counter() - start_time) * 1000.0
            return CheckResult(
                is_healthy=False,
                latency_ms=latency_ms,
                error_msg=f"连接超时 (超过 {self.timeout}s 未响应)"
            )
        except requests.exceptions.ReadTimeout:
            latency_ms = (time.perf_counter() - start_time) * 1000.0
            return CheckResult(
                is_healthy=False,
                latency_ms=latency_ms,
                error_msg=f"读取响应超时 (超过 {self.timeout}s)"
            )
        except requests.exceptions.ConnectionError as ce:
            latency_ms = (time.perf_counter() - start_time) * 1000.0
            return CheckResult(
                is_healthy=False,
                latency_ms=latency_ms,
                error_msg=f"目标拒绝连接 (服务未启动或端口不通): {ce}"
            )
        except Exception as e:
            latency_ms = (time.perf_counter() - start_time) * 1000.0
            return CheckResult(
                is_healthy=False,
                latency_ms=latency_ms,
                error_msg=f"网络检测未知异常: {str(e)}"
            )


checker = HealthChecker()
