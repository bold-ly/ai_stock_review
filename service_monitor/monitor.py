# coding:utf-8
"""
监控守护主服务 (Monitor Daemon)
负责定时巡检目标服务、状态机流转、防抖判定、首发告警、持续故障催办与自动恢复闭环通知
"""
import os
import sys
import time
import signal
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime, timedelta
from typing import Optional

from config import config
from checker import checker
from wechat_notifier import notifier

# ── 日志初始化 ──────────────────────────────────────────────
log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(log_dir, exist_ok=True)
log_file = os.path.join(log_dir, "monitor.log")

logger = logging.getLogger("ServiceMonitor")
logger.setLevel(logging.INFO)

# 控制台 Handler
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S"))
logger.addHandler(console_handler)

# 文件滚动 Handler (单文件 5MB, 最多备份 5 个)
file_handler = RotatingFileHandler(log_file, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8")
file_handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S"))
logger.addHandler(file_handler)


def format_duration(start_dt: datetime, end_dt: datetime) -> str:
    """格式化时间差为可读文本，例如 3分45秒 或 1小时20分"""
    total_seconds = int((end_dt - start_dt).total_seconds())
    if total_seconds < 60:
        return f"{total_seconds} 秒"
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    if minutes < 60:
        return f"{minutes} 分 {seconds} 秒" if seconds else f"{minutes} 分钟"
    hours = minutes // 60
    rem_min = minutes % 60
    return f"{hours} 小时 {rem_min} 分钟" if rem_min else f"{hours} 小时"


class MonitorDaemon:
    """监控守护进程核心状态机"""

    def __init__(self):
        self.running = True
        self.is_currently_down = False
        self.consecutive_failures = 0
        self.first_down_time: Optional[datetime] = None
        self.last_alert_time: Optional[datetime] = None
        self.last_error_msg = ""

    def stop(self, signum=None, frame=None):
        logger.info("收到退出信号，正在停止监控服务...")
        self.running = False

    def run(self):
        logger.info("=" * 60)
        logger.info("股票复盘后端独立监控服务已启动")
        logger.info(f"监控目标地址: {config.TARGET_URL}")
        logger.info(f"巡检频率: 每 {config.CHECK_INTERVAL_SECONDS} 秒检测一次")
        logger.info(f"防抖阈值: 连续失败 {config.FAIL_THRESHOLD} 次触发告警")
        logger.info(f"重复告警周期: 每 {config.REPEAT_ALERT_MINUTES} 分钟催办一次")
        logger.info(f"企业微信接收人: {config.WECHAT_TO_USERS}")
        logger.info("=" * 60)

        # 注册优雅停机信号
        signal.signal(signal.SIGINT, self.stop)
        signal.signal(signal.SIGTERM, self.stop)

        while self.running:
            try:
                now = datetime.now()
                now_str = now.strftime("%Y-%m-%d %H:%M:%S")

                # 执行健康探测
                result = checker.check()

                if result.is_healthy:
                    # ── 情况 A: 服务当前健康 ──
                    if self.is_currently_down:
                        # 从故障中恢复！
                        recovery_time_str = now_str
                        duration_str = format_duration(self.first_down_time, now) if self.first_down_time else "未知"
                        logger.info(f"★★★ [服务已恢复] 历时: {duration_str}, 响应耗时: {result.latency_ms:.1f}ms ★★★")

                        # 发送企微恢复通知
                        notifier.send_service_recovered_alert(
                            target_url=config.TARGET_URL,
                            down_duration_str=duration_str,
                            recovery_time=recovery_time_str,
                            latency_ms=result.latency_ms
                        )

                        # 重置状态机
                        self.is_currently_down = False
                        self.consecutive_failures = 0
                        self.first_down_time = None
                        self.last_alert_time = None
                        self.last_error_msg = ""
                    else:
                        # 正常状态
                        self.consecutive_failures = 0
                        logger.info(f"[正常] 服务健康运行 (耗时: {result.latency_ms:.1f}ms)")

                else:
                    # ── 情况 B: 探测失败 ──
                    self.consecutive_failures += 1
                    self.last_error_msg = result.error_msg
                    logger.warning(
                        f"[异常] 探测失败 ({self.consecutive_failures}/{config.FAIL_THRESHOLD}) | "
                        f"原因: {result.error_msg}"
                    )

                    # 达到防抖阈值，正式判定宕机
                    if self.consecutive_failures >= config.FAIL_THRESHOLD:
                        if not self.is_currently_down:
                            # 首次触发宕机告警！
                            self.is_currently_down = True
                            self.first_down_time = now
                            self.last_alert_time = now
                            logger.error(f"！！！【触发宕机告警】已连续失败 {self.consecutive_failures} 次，正在推送企业微信通知 ！！！")

                            notifier.send_service_down_alert(
                                target_url=config.TARGET_URL,
                                error_msg=self.last_error_msg,
                                consecutive_failures=self.consecutive_failures,
                                check_time=now_str
                            )
                        else:
                            # 持续停机中，检查是否达到重复告警周期 (例如 30 分钟)
                            elapsed_minutes = (now - self.last_alert_time).total_seconds() / 60.0
                            if elapsed_minutes >= config.REPEAT_ALERT_MINUTES:
                                duration_str = format_duration(self.first_down_time, now)
                                logger.warning(f"【故障持续未恢复】已停机 {duration_str}，发送催办重报通知...")

                                notifier.send_continuous_down_alert(
                                    target_url=config.TARGET_URL,
                                    error_msg=self.last_error_msg,
                                    down_duration_str=duration_str,
                                    check_time=now_str
                                )
                                self.last_alert_time = now

            except Exception as e:
                logger.error(f"监控巡检主循环异常: {e}", exc_info=True)

            # 等待下一周期
            for _ in range(config.CHECK_INTERVAL_SECONDS):
                if not self.running:
                    break
                time.sleep(1)

        logger.info("监控服务已正常退出")


if __name__ == "__main__":
    daemon = MonitorDaemon()
    daemon.run()
