# 股票复盘后端独立监控与企业微信告警服务 (Service Monitor)

本模块是一个**完全独立运行**的系统守护与健康巡检服务，专门用于监控服务器上的股票复盘后端服务（通过 `.env` 配置目标地址）。当后端服务发生宕机、进程异常崩溃、端口被占用或接口超时时，能够自动通过企业微信向指定责任人推送告警通知，并在服务恢复后自动发送闭环通知。

---

## 核心特性

1. **独立外部守护**：与股票后端服务完全解耦，后端崩溃或 OOM 退出不影响本监控运行。
2. **企业微信应用通道**：支持配置企业微信代理（通过 `WECHAT_PROXY` 注入）通过企微白名单，支持发送富文本 Markdown 卡片。
3. **Token 自动维护**：内置本地 Token 缓存与自动续期机制，防重复鉴权。
4. **防抖告警机制 (Debounce)**：连续失败 N 次（默认 2 次）才触发告警，避免网络偶发抖动造成误报。
5. **防刷屏告警催办**：服务持续宕机期间，首次报警后进入静默重报周期（默认每 30 分钟催办一次），杜绝消息轰炸。
6. **故障恢复闭环**：当服务重新恢复健康时，自动推送绿色【服务已恢复】卡片，告知停机历时与恢复状态。
7. **本地日志留存**：自动输出控制台日志并滚动保存至 `logs/monitor.log`。

---

## 目录结构

```text
service_monitor/
├── .env                  # 核心配置文件（目标地址、检查频率、企微凭据、代理等）
├── config.py             # 配置解析模块
├── checker.py            # HTTP 健康探针（直连内网，隔离外网代理）
├── wechat_notifier.py    # 企业微信通知客户端（带代理、Token自动续期与告警模板）
├── monitor.py            # 监控守护主程序（状态机循环、防抖、告警触发）
├── test_wechat_notify.py # 企微通道连通性验证单测脚本
├── run_monitor.bat       # Windows 快捷启动批处理脚本
└── logs/                 # 运行日志目录
```

---

## 配置说明 (`.env`)

| 配置项 | 示例 / 默认值 | 说明 |
| :--- | :--- | :--- |
| `TARGET_URL` | `http://127.0.0.1:8007/health` | 目标健康检查接口 |
| `CHECK_INTERVAL_SECONDS` | `30` | 巡检周期（秒），每 30s 探测一次 |
| `TIMEOUT_SECONDS` | `8` | 单次探测超时阈值（秒） |
| `FAIL_THRESHOLD` | `2` | 连续失败达到此次数时正式触发宕机告警 |
| `REPEAT_ALERT_MINUTES` | `30` | 持续故障状态下的重报催办周期（分钟） |
| `WECHAT_CORP_ID` | `<your_corp_id>` | 企业微信企业 ID |
| `WECHAT_CORP_SECRET` | `<your_corp_secret>` | 自建应用 Secret |
| `WECHAT_AGENT_ID` | `<your_agent_id>` | 自建应用 AgentID |
| `WECHAT_PROXY` | `http://<user>:<password>@<proxy_host>:<port>` | 访问企业微信 API 的 HTTP 代理（可选） |
| `WECHAT_TO_USERS` | `<user_id>` | 接收人账号（多个用竖线 `\|` 分隔） |

---

## 使用方法

### 1. 验证微信通道连通性
在启动前可运行测试脚本，确认代理与微信能否收到测试消息：
```bash
python test_wechat_notify.py
```

### 2. 启动监控服务
- **方式一（快捷方式）**：直接双击运行 `run_monitor.bat`。
- **方式二（命令行启动）**：
  ```bash
  python monitor.py
  ```
- **方式三（后台常驻）**：可使用 Windows 任务计划程序、PM2 或 NSSM 将其注册为 Windows 系统后台服务常驻运行。
