# 开宝乐 (A-Stock Market Dashboard)

基于 **Vue 3 + Element Plus + ECharts + FastAPI** 构建的 A 股市场复盘、资金情绪监控、自选工作台与 AI 投研决策辅助系统，提供多维行情分析、实时快讯聚合、产业链透视与大模型流式诊断能力。

---

## 📊 核心功能模块

### 1. 大盘与市场总览
- **实时指数与全球行情**：顶部支持上证、深证、创业板、科创、北证及全球主要指数滚动追踪。
- **市场成交与涨跌分布**：全市场成交额、资金流向对比、九档涨跌幅分布及市场情绪温度评估。
- **周期与情绪监控**：市场周期、情绪周期、短线情绪、涨跌停切换与赚钱效应追踪。

### 2. 自选股与个股工作台 (`Watchlist`)
- **双池隔离管理**：支持「持仓（上限 20）」与「机会池（上限 10）」分组管理、代码/名称/题材检索与同板块过滤。
- **实时行情与量能监控**：覆盖代码、名称、所属行业、最新价、涨跌、涨幅、`总量(手)`、`现量(手)`（腾讯 + 东财 `f30` 并发补齐，红买绿卖方向区分）、市盈率及近 10 日事件标签。
- **四宫格深度联动**：集成日/周/月 K 线与筹码分布（均线/筹码/KDJ/MACD/量能开关）、个股大事/资讯/公告/研报 Tab，以及 **八维 AI 流式体检诊断**。

### 3. 资金、游资与国家队追踪
- **板块与个股资金**：今日 / 5 日 / 10 日多周期板块资金流向、每日资金统计、封板资金与暗盘资金监控。
- **龙虎榜与游资**：龙虎榜明细、游资动向、上榜统计（机构 / 游资净额拆解）与指数游资增幅。
- **国家队持仓与动向**：追踪国家队相关 ETF 与持仓动向变化。
- **国家队资金研究 V4.0** · [数据来源与计算口径](docs/国家队资金研究V4.0-数据来源与口径.md)

### 4. 题材、产业链与龙头梯队
- **产业链图谱**：默认「上游原料/设备 → 中游制造 → 下游应用」三段泳道看板，支持切换网络拓扑图，内置 AI 战情速览与标的级深度透视。
- **题材与热点**：热门概念、题材轮动、题材梯队、题材晋级、热门板块成长、明日热点与当日预期。
- **龙头与异动**：涨停强度、连板梯队、核心龙头、趋势涨幅分析、人气榜与严重异动基准偏离监控。

### 5. 多源快讯与 AI 投研
- **快讯要闻**：聚合财联社、雪球、华尔街见闻、金十等多源快讯。
- **定时 AI 研报**：基于 `APScheduler` 按交易日 7 时段自动调度新闻研报生成，支持历史研报智能回退与防刷保护。

### 6. 鉴权、VIP 权限与管理后台
- **安全鉴权**：JWT Access/Refresh Token 鉴权、HTTP 与 WebSocket 全链路权限校验。
- **会员与后台**：支持 VIP 权限分级、CDK 兑换管理、用户管理及大模型 Token 用量统计流水看板。

---

## 🔧 技术架构

- **前端 (`stock-frontend`)**：Vue 3.3 + Vite 4.5 + Element Plus 2.4 + Pinia 4 + ECharts 5.4 + Axios + SCSS
- **后端 (`stock_api`)**：FastAPI + Uvicorn + Pydantic Settings + `aiomysql` 异步连接池 + `APScheduler` + `httpx` + `akshare` + `pandas`
- **数据源与 AI**：东方财富、腾讯行情、财联社 / 雪球 / 华尔街见闻 / 金十、`akshare`，以及兼容 OpenAI 协议的大模型服务（默认配置支持小米 MIMO `mimo-v2.6-flash`）

---

## 🚀 快速开始

### 环境要求
- **Node.js** 16+（推荐 18+）
- **Python** 3.10+
- **MySQL** 8.0+

### 1. 克隆项目
```bash
git clone https://gitee.com/Liuyou-bold/ai_stock.git
cd ai_stock
```

### 2. 后端配置与启动 (`stock_api`)
在 `stock_api/.env` 中配置必要环境变量（可参考 `stock_api/core/config.py`）：
```ini
# 服务端口（默认 8000；若配合前端 vite.config.js 默认代理端口可设为 8007）
HOST=0.0.0.0
PORT=8007

# MySQL 数据库配置
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=stock_db
DB_USER=root
DB_PASSWORD=your_password

# JWT 密钥（生产环境务必配置强随机字符串）
SECRET_KEY=your_jwt_secret_key

# 大模型配置（用于 AI 研报与自选八维诊断）
MIMO_API_KEY=your_api_key
MIMO_BASE_URL=https://api.xiaomimimo.com/v1
MIMO_MODEL=mimo-v2.6-flash
```

安装依赖并启动后端服务：
```bash
cd stock_api
pip install -r requirements.txt
python main.py
```
- API 文档（Swagger UI）：`http://localhost:8007/docs`（若使用默认端口则为 `8000`）
- ReDoc 文档：`http://localhost:8007/redoc`
- 健康检查：`http://localhost:8007/health`

### 3. 前端配置与启动 (`stock-frontend`)
```bash
cd stock-frontend
npm install
npm run dev
```
- 本地开发访问：`http://localhost:8080`（`vite.config.js` 默认将 `/api` 代理至 `http://127.0.0.1:8007`）
- 生产构建：`npm run build`
- 单元测试：`npm test`

---

## 📁 项目结构

```text
├── stock_api/                  # FastAPI 后端服务
│   ├── api/routes/             # 路由层（行情、自选、资金、题材、龙头、新闻、鉴权、后台等）
│   ├── services/               # 业务逻辑与缓存/AI 服务层
│   ├── models/                 # Pydantic 数据模型
│   ├── core/                   # 配置(config.py)、定时调度(scheduler.py)、缓存与中间件
│   ├── stock_ai_system/        # 异步数据库管理(db_manager_async.py)与外部数据适配器
│   ├── requirements.txt        # 后端依赖
│   └── main.py                 # 应用入口
├── stock-frontend/             # Vue 3 前端应用
│   ├── src/
│   │   ├── views/              # 页面视图（Watchlist、Dashboard、IndustryChainMap 等）
│   │   ├── components/         # 业务与图表组件
│   │   ├── api/                # Axios 接口封装
│   │   ├── router/             # 路由与权限守卫
│   │   ├── stores/             # Pinia 状态管理
│   │   ├── utils/              # 请求拦截、交易时间工具与单测
│   │   └── styles/             # SCSS 样式与主题变量
│   ├── vite.config.js          # Vite 与代理配置
│   └── package.json            # 前端依赖与脚本
├── service_monitor/            # 服务监控相关脚本
├── docs/                       # 重构方案、数据源说明与复盘文档
├── AGENTS.md                   # 项目工程规范与防阻塞守则
└── README.md                   # 项目说明文档
```

---

## 🛠️ 开发规范与质量检查

本项目后端采用 FastAPI + Uvicorn 单线程事件循环架构，开发与修改后端代码时须严格遵守 [AGENTS.md](AGENTS.md) 中的异步非阻塞规范：
1. 严禁在 `async def` 中调用 `time.sleep()`、同步 `requests` 或直接阻塞调用 `akshare`；
2. 同步第三方库调用须通过 `await asyncio.wait_for(asyncio.to_thread(...), timeout=N)` 卸载并设置硬超时；
3. 列表批量 I/O 优先使用 `await asyncio.gather(..., return_exceptions=True)` 并发执行，高频全市场数据须加内存 TTL 缓存。

提交 Python 代码前，请运行内置静态扫描脚本验证无阻塞调用：
```bash
python .agents/skills/prevent-eventloop-blocking/scripts/check_blocking_calls.py stock_api
```

---

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。
