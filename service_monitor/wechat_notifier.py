# coding:utf-8
"""
企业微信应用消息通知客户端
采用 requests + 代理连接池，确保代理隧道稳定与 Token 自动续期
"""
import time
import logging
from typing import Optional, Dict, Any
import requests

from config import config

logger = logging.getLogger(__name__)


class WeChatNotifier:
    """企业微信应用消息推送服务"""

    def __init__(self):
        self.corp_id = config.WECHAT_CORP_ID
        self.corp_secret = config.WECHAT_CORP_SECRET
        self.agent_id = config.WECHAT_AGENT_ID
        self.proxy = config.WECHAT_PROXY.strip() if config.WECHAT_PROXY else None
        self.to_users = config.WECHAT_TO_USERS

        self._access_token: Optional[str] = None
        self._token_expires_at: float = 0.0

    @property
    def proxies(self) -> Optional[Dict[str, str]]:
        """获取代理配置字典"""
        if self.proxy:
            return {"http": self.proxy, "https": self.proxy}
        return None

    def get_access_token(self, force_refresh: bool = False) -> Optional[str]:
        """
        获取企业微信 access_token（带内存缓存与自动续期机制）
        """
        now = time.time()
        # 如果缓存未过期且未要求强制刷新，直接使用缓存中的 token
        if not force_refresh and self._access_token and now < self._token_expires_at:
            return self._access_token

        url = "https://qyapi.weixin.qq.com/cgi-bin/gettoken"
        params = {
            "corpid": self.corp_id,
            "corpsecret": self.corp_secret
        }

        try:
            logger.info("向企业微信请求新的 access_token (通过代理)...")
            resp = requests.get(url, params=params, proxies=self.proxies, timeout=10.0)
            resp.raise_for_status()
            data = resp.json()

            errcode = data.get("errcode", 0)
            if errcode == 0:
                self._access_token = data.get("access_token")
                # 提前 300 秒刷新，防止临界时间失效
                expires_in = data.get("expires_in", 7200)
                self._token_expires_at = now + max(expires_in - 300, 60)
                logger.info(f"企业微信 access_token 获取成功 (有效时长: {expires_in}s)")
                return self._access_token
            else:
                logger.error(f"企业微信获取 access_token 失败: errcode={errcode}, errmsg={data.get('errmsg')}")
                return None

        except Exception as e:
            logger.error(f"请求企业微信 token 发生网络异常: {e}")
            return None

    def send_markdown(self, content: str, to_users: Optional[str] = None) -> bool:
        """
        发送 Markdown 格式的企业微信应用消息
        """
        target_users = to_users or self.to_users
        token = self.get_access_token()
        if not token:
            logger.error("无法发送消息：未能获取有效的 access_token")
            return False

        url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={token}"
        payload = {
            "touser": target_users,
            "msgtype": "markdown",
            "agentid": self.agent_id,
            "markdown": {
                "content": content
            }
        }

        try:
            resp = requests.post(url, json=payload, proxies=self.proxies, timeout=15.0)
            resp.raise_for_status()
            data = resp.json()

            errcode = data.get("errcode", 0)
            # Token 过期错误代码处理 (40014: 不合法的access_token, 42001: access_token已过期)
            if errcode in (40014, 42001):
                logger.warning(f"access_token 已失效 (errcode={errcode})，正在重新获取并重试...")
                token = self.get_access_token(force_refresh=True)
                if token:
                    retry_url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={token}"
                    resp = requests.post(retry_url, json=payload, proxies=self.proxies, timeout=15.0)
                    resp.raise_for_status()
                    data = resp.json()
                    errcode = data.get("errcode", 0)

            if errcode == 0:
                logger.info(f"企业微信消息推送成功: 接收人={target_users}")
                return True
            else:
                logger.error(f"企业微信消息推送失败: errcode={errcode}, errmsg={data.get('errmsg')}")
                return False

        except Exception as e:
            logger.error(f"发送企业微信消息网络异常: {e}")
            return False

    # ══════════════════════════════════════════════════════════════
    #  标准化告警卡片模板
    # ══════════════════════════════════════════════════════════════

    def send_service_down_alert(
        self,
        target_url: str,
        error_msg: str,
        consecutive_failures: int,
        check_time: str
    ) -> bool:
        """发送【服务宕机严重告警】"""
        content = (
            f"### <font color=\"warning\">【严重告警】股票复盘系统后端服务异常</font>\n"
            f"> **监控目标**：`{target_url}`\n"
            f"> **告警级别**：<font color=\"warning\">CRITICAL (宕机)</font>\n"
            f"> **连续失败**：`{consecutive_failures} 次`\n"
            f"> **异常原因**：<font color=\"comment\">{error_msg}</font>\n"
            f"> **发生时间**：`{check_time}`\n"
            f"> **通知对象**：`{self.to_users}`\n\n"
            f"**处置建议**：目标端口无响应或进程异常退出，请立即登录服务器排查进程！"
        )
        return self.send_markdown(content)

    def send_continuous_down_alert(
        self,
        target_url: str,
        error_msg: str,
        down_duration_str: str,
        check_time: str
    ) -> bool:
        """发送【故障持续未恢复催办通知】"""
        content = (
            f"### <font color=\"warning\">【持续告警】股票系统后端仍未恢复！</font>\n"
            f"> **监控目标**：`{target_url}`\n"
            f"> **持续停机**：<font color=\"warning\">已持续 {down_duration_str}</font>\n"
            f"> **最新错误**：<font color=\"comment\">{error_msg}</font>\n"
            f"> **巡检时间**：`{check_time}`\n"
            f"> **通知对象**：`{self.to_users}`\n\n"
            f"**温馨提示**：后端服务仍不可用，前端界面可能全部报错，请尽快处理！"
        )
        return self.send_markdown(content)

    def send_service_recovered_alert(
        self,
        target_url: str,
        down_duration_str: str,
        recovery_time: str,
        latency_ms: float
    ) -> bool:
        """发送【服务恢复正常通知】"""
        content = (
            f"### <font color=\"info\">【服务恢复】股票复盘系统后端已恢复正常</font>\n"
            f"> **监控目标**：`{target_url}`\n"
            f"> **当前状态**：<font color=\"info\">HEALTHY (正常运行)</font>\n"
            f"> **响应延迟**：`{latency_ms:.1f} ms`\n"
            f"> **本次故障历时**：`{down_duration_str}`\n"
            f"> **恢复时间**：`{recovery_time}`\n"
            f"> **通知对象**：`{self.to_users}`\n\n"
            f"**状态确认**：健康检查接口已重新返回 200 OK，系统已恢复对外提供服务。"
        )
        return self.send_markdown(content)

    def send_test_message(self) -> bool:
        """发送连通性测试消息"""
        now_str = time.strftime("%Y-%m-%d %H:%M:%S")
        proxy_mode = "已配置 HTTP 代理" if self.proxy else "直连"
        content = (
            f"### <font color=\"info\">【测试】股票系统监控服务连通性验证</font>\n"
            f"> **通知通道**：企业微信自建应用\n"
            f"> **代理模式**：`{proxy_mode}`\n"
            f"> **接收人员**：`{self.to_users}`\n"
            f"> **发送时间**：`{now_str}`\n\n"
            f"恭喜！企业微信告警通道已配置成功，监控守护进程能够正常向您推送通知。"
        )
        return self.send_markdown(content)


notifier = WeChatNotifier()
