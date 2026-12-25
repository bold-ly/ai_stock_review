# Stock AI System API

股票AI系统的FastAPI接口服务，提供股票数据获取和分析功能。

## 功能特性

- **分时数据API**: 获取股票指数1分钟K线数据
- **市场数据API**: 市场涨跌分布数据（待实现）
- **市场情绪API**: 市场情绪分析数据（待实现）
- **涨停板API**: 涨停板统计和效应分析（待实现）
- **热点板块API**: 热点题材板块分析（待实现）
- **成交额API**: 市场成交额和资金流向（待实现）

## 项目结构

```
stock_api/
├── main.py                 # FastAPI主应用
├── start_api.py           # 启动脚本
├── start_api.bat          # Windows启动脚本
├── start_api.sh           # Linux/Mac启动脚本
├── requirements.txt       # 依赖包列表
├── core/                  # 核心配置
│   ├── __init__.py
│   └── config.py         # 应用配置
├── api/                   # API路由
│   ├── __init__.py
│   └── routes/           # 路由模块
│       ├── __init__.py
│       ├── intraday.py   # 分时数据路由
│       ├── market.py     # 市场数据路由
│       ├── sentiment.py  # 市场情绪路由
│       ├── limit_board.py # 涨停板路由
│       ├── hot_sectors.py # 热点板块路由
│       └── volume.py     # 成交额路由
├── models/               # 数据模型
│   ├── __init__.py
│   ├── common.py        # 通用模型
│   └── intraday.py      # 分时数据模型
└── services/            # 服务层
    ├── __init__.py
    └── intraday_service.py # 分时数据服务
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 启动服务

**方式一：使用启动脚本**
```bash
# Windows
start_api.bat

# Linux/Mac
chmod +x start_api.sh
./start_api.sh
```

**方式二：直接运行**
```bash
python start_api.py
```

**方式三：使用uvicorn**
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 3. 访问API

- **API文档**: http://localhost:8000/docs
- **ReDoc文档**: http://localhost:8000/redoc
- **健康检查**: http://localhost:8000/health

## API接口

### 分时数据接口

#### 1. 获取单个指数分时数据 (GET)
```
GET /api/v1/intraday/single?em_code=000001&name=上证指数
```

#### 2. 获取单个指数分时数据 (POST)
```
POST /api/v1/intraday/single
Content-Type: application/json

{
    "em_code": "000001",
    "name": "上证指数",
    "target_date": "2026-05-06"
}
```

#### 3. 获取分时数据（带回溯）
```
GET /api/v1/intraday/fallback?em_code=000001&name=上证指数&max_days_back=10
```

#### 4. 批量获取分时数据
```
POST /api/v1/intraday/batch
Content-Type: application/json

{
    "indices": [
        {"em_code": "000001", "name": "上证指数"},
        {"em_code": "399001", "name": "深证成指"}
    ],
    "max_days_back": 10
}
```

#### 5. 获取默认指数分时数据
```
GET /api/v1/intraday/default?max_days_back=10
```

## 配置说明

配置文件位于 `core/config.py`，支持以下配置项：

- `PROJECT_NAME`: 项目名称
- `VERSION`: 版本号
- `DEBUG`: 调试模式
- `HOST`: 服务主机地址
- `PORT`: 服务端口
- `ALLOWED_ORIGINS`: CORS允许的源

## 数据库依赖

本API依赖于 `stock_ai_system` 模块中的数据库管理功能：

- 需要MySQL数据库
- 使用 `stock_ai_system/db_config.py` 中的数据库配置
- 自动初始化数据库表结构

## 开发说明

### 添加新的API模块

1. 在 `services/` 目录下创建服务类
2. 在 `models/` 目录下定义数据模型
3. 在 `api/routes/` 目录下创建路由文件
4. 在 `main.py` 中注册新路由

### 错误处理

API使用标准的HTTP状态码和统一的错误响应格式：

```json
{
    "success": false,
    "message": "错误描述",
    "error_code": "ERROR_CODE",
    "error_detail": "详细错误信息"
}
```

## 注意事项

1. 确保 `stock_ai_system` 目录在Python路径中
2. 确保MySQL数据库服务正在运行
3. 首次运行会自动初始化数据库表结构
4. API请求频率建议控制在合理范围内，避免触发数据源限制
# 推荐活动的代理部署

生产使用 `python start_api.py`、`HOST=127.0.0.1`、`UVICORN_RELOAD=false`，同机 Nginx 配置 `TRUSTED_PROXY_IPS=["127.0.0.1"]`。将 [代理片段](deploy/nginx-referral.conf) 放入实际站点的 TLS `server` 配置。入口以 TCP 对端地址覆盖客户端提供的两个转发头。API 由应用解析一次 IP，Uvicorn 的代理头处理已关闭。无代理的本地环境使用 `TRUSTED_PROXY_IPS=[]`。

此部署限定一个 API 实例和一个 worker。滑块凭证和 HTTP 限流保存在进程内。横向扩容前需要共享这两类状态，再验证跨实例的消费与限流。推荐奖励的账号与 IP 名额继续由 MySQL 事务统一限制。

发布前在实际入口执行 `nginx -t`，核对转发后的请求 IP、入口限流以及外部无法直连 API 端口。首次迁移会使用已核销卡密重算旧付费基线，无可核实来源的有效会员保留原权益期限并按赠送配额计量。旧作废流水缺少原始权益明细时只登记作废和违规，权益差额需人工对账。
