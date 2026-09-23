# coding:utf-8
"""
企业微信通知通道连通性测试脚本
测试内容：
1. 验证 HTTP 代理与企业微信 API 通信
2. 获取并校验 access_token
3. 向指定接收人 (LiuYou) 发送一条测试卡片通知
"""
import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

from config import config
from wechat_notifier import notifier

def test_wechat_channel():
    print("=" * 60)
    print("正在测试企业微信告警通道...")
    print(f"CorpID: {config.WECHAT_CORP_ID}")
    print(f"AgentID: {config.WECHAT_AGENT_ID}")
    print(f"代理地址: {config.WECHAT_PROXY}")
    print(f"接收人: {config.WECHAT_TO_USERS}")
    print("=" * 60)

    # 1. 测试 Token 获取
    print("[步骤 1/2] 正在通过代理获取 access_token...")
    token = notifier.get_access_token(force_refresh=True)
    if token:
        masked_token = token[:6] + "..." + token[-6:] if len(token) > 12 else "***"
        print(f"-> 成功获取 access_token: {masked_token}")
    else:
        print("-> [FAIL] 获取 access_token 失败，请检查网络代理、CorpID 与 CorpSecret！")
        return False

    # 2. 测试消息发送
    print("\n[步骤 2/2] 正在向指定接收人发送测试 Markdown 卡片...")
    success = notifier.send_test_message()
    if success:
        print(f"-> [PASS] 测试消息已成功送达企业微信！请查看手机或电脑端企业微信通知。")
    else:
        print(f"-> [FAIL] 消息发送失败，请检查接收人拼音是否在应用可见范围内！")

    print("=" * 60)
    return success

if __name__ == "__main__":
    ok = test_wechat_channel()
    sys.exit(0 if ok else 1)
