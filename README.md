# 股市复盘系统 (A-Stock Market Dashboard)

基于 Vue3 + Element Plus + FastAPI 技术栈开发的专业A股市场复盘系统，提供实时市场数据分析、情绪监控和投资决策支持。

## 🎯 系统特性

### 📊 核心功能
- **大盘指数监控** - 实时追踪上证指数、深证成指、创业板指、科创综指
- **市场成交分析** - 成交额统计、资金流向分析、北向资金监控
- **涨跌分布统计** - 市场涨跌家数分布、情绪温度计算
- **情绪指标分析** - 市场情绪评分、涨停板表现、连板高度统计
- **涨停强度分析** - 炸板率、封板资金、连板梯队分布
- **赚钱效应评估** - 打板成功率、盈利率、收益分布分析

### 🎨 界面特色
- **专业金融设计** - Element Plus 设计语言，极简商务风格
- **响应式布局** - 2x2网格桌面布局，移动端单列自适应
- **实时数据刷新** - 30秒自动刷新，保持数据时效性
- **交互式图表** - ECharts 可视化，支持 hover 详情展示
- **主题切换支持** - 深色/浅色主题，适应不同使用场景

### 🔧 技术架构
- **前端**: Vue 3 + Element Plus + ECharts + Axios + Vite
- **后端**: FastAPI + Pydantic + akshare + pandas
- **数据源**: 东方财富、akshare金融数据接口
- **样式**: SCSS + CSS变量 + 响应式设计

## 🚀 快速开始

### 环境要求
- Node.js 16+ 
- Python 3.8+
- npm 或 yarn

### 1. 克隆项目
```bash
git clone <repository-url>
cd stock-market-dashboard
```

### 2. 后端设置
```bash
# 进入后端目录
cd stock_api

# 安装Python依赖
pip install -r requirements.txt

# 启动API服务
python main.py
```

后端服务将在 `http://localhost:8000` 启动

### 3. 前端设置
```bash
# 进入前端目录
cd stock-frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

前端服务将在 `http://localhost:8080` 启动

### 4. 系统测试
```bash
# 运行API连通性测试
python test_system.py
```

## 📁 项目结构

```
├── stock_api/                 # 后端API服务
│   ├── api/routes/           # API路由定义
│   ├── models/               # 数据模型
│   ├── services/             # 业务逻辑服务
│   ├── core/                 # 核心配置
│   ├── stock_ai_system/      # 数据获取脚本
│   └── main.py               # API入口文件
├── stock-frontend/           # 前端Vue应用
│   ├── src/
│   │   ├── components/       # Vue组件
│   │   │   └── dashboard/    # 仪表盘组件
│   │   ├── views/            # 页面视图
│   │   ├── api/              # API接口封装
│   │   ├── utils/            # 工具函数
│   │   ├── styles/           # 样式文件
│   │   └── router/           # 路由配置
│   ├── public/               # 静态资源
│   └── package.json          # 前端依赖配置
├── backend/                  # 备用后端(可选)
├── test_system.py            # 系统测试脚本
└── README.md                 # 项目文档
```

## 🔌 API接口文档

### 核心端点

#### 分时数据
- `GET /api/v1/intraday/{index_code}` - 获取指数分时数据
- `GET /api/v1/intraday/default` - 获取默认指数数据

#### 市场成交
- `GET /api/v1/volume/market` - 获取市场成交额和资金流向
- `GET /api/v1/volume/trend` - 获取成交额趋势数据

#### 涨跌分布
- `GET /api/v1/distribution/market` - 获取市场涨跌分布数据

#### 市场情绪
- `GET /api/v1/sentiment/market` - 获取完整市场情绪数据
- `GET /api/v1/sentiment/summary` - 获取市场情绪摘要

#### 涨停板分析
- `GET /api/v1/limit-board/statistics` - 获取涨停板统计数据
- `GET /api/v1/limit-board/effect` - 获取打板效应数据

### API文档访问
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## 🎨 组件说明

### 仪表盘组件

#### IndexCard - 大盘指数卡片
- 支持四大指数切换(上证/深证/创业板/科创综指)
- 实时价格、涨跌额、涨跌幅显示
- 分时图表展示，红色填充面积图
- 关键时间点标注(09:30/11:30/15:00)

#### VolumeCard - 成交额卡片  
- 当日总成交额及较昨日变化
- 北向资金、主力资金净流入显示
- 成交额+北向资金双轴组合图表
- 蓝色柱状图+红色折线图

#### DistributionCard - 涨跌分布卡片
- 九档涨跌幅区间分布柱状图
- 上涨/下跌/平盘家数统计及占比
- 市场情绪自动解读文案
- 红涨绿跌配色规范

#### SentimentCard - 市场情绪卡片
- 情绪温度计显示(0-100℃)
- 昨日涨停表现、连板高度、涨跌停数量
- 涨跌停分时双折线图
- 情绪等级自动判断

#### LimitBoardCard - 涨停强度卡片
- 涨停强度环形进度条
- 炸板率、封板资金关键指标
- 最高连板股票信息展示
- 连板梯队分布表格

#### LimitBoardEffectCard - 赚钱效应卡片
- 打板成功率、盈利率、综合评分
- 效应等级和风险等级评估
- 昨日涨停次日涨幅分布柱状图
- 非一字涨停数量统计

## 🎯 配色规范

遵循中国金融市场约定：
- **红色 (#f56c6c)** - 上涨、涨停、资金流入
- **绿色 (#67c23a)** - 下跌、跌停、资金流出  
- **蓝色 (#409eff)** - 中性指标、主题色
- **灰色 (#909399)** - 平盘、辅助信息

## 📱 响应式设计

### 桌面端 (≥768px)
- 2x2网格布局，四个主要卡片
- 扩展模块可折叠展示
- 图表完整功能展示

### 移动端 (<768px)  
- 单列堆叠布局
- 卡片内容自适应调整
- 保持核心功能可用性

## 🔄 数据刷新机制

- **自动刷新**: 30秒间隔自动更新所有数据
- **手动刷新**: 支持用户主动触发刷新
- **错误处理**: 网络异常时显示友好提示
- **加载状态**: Element Plus loading 组件反馈

## 🛠️ 开发指南

### 添加新组件
1. 在 `src/components/dashboard/` 创建组件文件
2. 在 `src/api/` 添加对应API接口
3. 在 `Dashboard.vue` 中引入和使用
4. 添加响应式样式适配

### 自定义样式
- 全局样式: `src/styles/index.scss`
- 变量定义: `src/styles/variables.scss`
- 组件样式: 使用 scoped CSS

### API集成
- 基础请求: `src/utils/request.js`
- 接口定义: `src/api/*.js`
- 错误处理: 统一拦截器处理

## 🐛 故障排除

### 常见问题

#### 1. API连接失败
```bash
# 检查后端服务状态
curl http://localhost:8000/health

# 检查端口占用
netstat -an | grep 8000
```

#### 2. 前端构建失败
```bash
# 清除缓存重新安装
rm -rf node_modules package-lock.json
npm install
```

#### 3. 数据获取异常
- 检查网络连接
- 验证akshare数据源可用性
- 查看后端日志输出

### 日志查看
- 后端日志: 控制台输出
- 前端日志: 浏览器开发者工具
- API测试: 使用 `test_system.py`

## 📈 性能优化

### 前端优化
- 组件懒加载
- 图表按需渲染
- 请求防抖处理
- 缓存策略应用

### 后端优化  
- 数据库连接池
- 响应数据压缩
- 异步处理机制
- 错误重试策略

## 🔮 未来规划

### 功能扩展
- [ ] 新闻词云图模块
- [ ] 自定义指标配置
- [ ] 历史数据回测
- [ ] 预警通知系统
- [ ] 多市场支持

### 技术升级
- [ ] TypeScript 重构
- [ ] PWA 支持
- [ ] 微服务架构
- [ ] 实时WebSocket推送
- [ ] 移动端原生应用

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情

## 🤝 贡献指南

欢迎提交 Issue 和 Pull Request 来改进项目！

### 贡献步骤
1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

## 📞 联系方式

如有问题或建议，请通过以下方式联系：
- 提交 GitHub Issue
- 发送邮件至项目维护者

---

**⚡ 让数据驱动投资决策，让技术赋能财富增长！**