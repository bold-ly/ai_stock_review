# 更新日志

## [1.1.0] - 2026-04-17

### 🎉 新增功能

#### Streamlit Web 应用
- ✨ 全新的 Web 界面应用 (`src/streamlit_app.py`)
- 📊 实时行情监控面板
- 📈 交互式图表展示（折线图、K线图、成交量图）
- 🔄 自动刷新功能（每5分钟）
- 📅 灵活的时间范围选择（30天至全部数据）
- 📊 四大指数对比分析
- 🎨 现代化 UI 设计
- 📱 响应式布局支持

#### 启动脚本
- 🪟 Windows 启动脚本 (`run_streamlit.bat`)
- 🐧 Linux/Mac 启动脚本 (`run_streamlit.sh`)

#### 测试工具
- 🧪 应用测试脚本 (`test_streamlit.py`)
  - 依赖库检查
  - 数据获取测试
  - 图表功能验证

#### 文档
- 📖 快速启动指南 (`QUICKSTART.md`)
- 📚 功能详解文档 (`docs/STREAMLIT_FEATURES.md`)
- 🔧 安装使用指南 (`STREAMLIT_SETUP.md`)
- 📝 更新日志 (`CHANGELOG.md`)

### 🔄 更新内容

#### 依赖更新
- ➕ 添加 `streamlit>=1.28.0`
- ➕ 添加 `plotly>=5.17.0`

#### 文档更新
- 📝 更新 `README.md`
  - 添加 Streamlit 使用说明
  - 更新项目结构
  - 更新功能特性列表
  - 更新版本历史
  - 更新下一步开发计划

### 📊 功能详情

#### 实时行情概览
- 四大指数实时价格
- 涨跌额和涨跌幅
- 颜色标识（红涨绿跌）
- 4列网格布局

#### 详细走势图
- 标签页切换查看各指数
- 统计指标行（最新价、最高、最低、均价、涨跌幅）
- 三种图表类型：
  - 折线图（带填充）
  - K线图（蜡烛图）
  - K线图+成交量
- 原始数据表格查看

#### 侧边栏配置
- 时间范围选择（6个选项）
- 图表类型选择（3种类型）
- 自动刷新开关
- 立即刷新按钮
- 最后更新时间显示

#### 对比分析
- 四大指数相对涨跌幅对比
- 归一化处理（基准=100）
- 多条曲线叠加显示
- 交互式图例

#### 交互功能
- 鼠标悬停显示详细数据
- 图表缩放和平移
- 双击重置视图
- 下载图表为图片
- 点击图例显示/隐藏

### 🎨 设计特点

#### 视觉设计
- 渐变背景
- 圆角卡片
- 阴影效果
- 自定义 CSS 样式
- 现代化配色方案

#### 配色方案
- 上证指数：蓝色 (#1f77b4)
- 深证成指：橙色 (#ff7f0e)
- 创业板指：绿色 (#2ca02c)
- 科创综指：红色 (#d62728)
- 上涨：红色 (#ff4444)
- 下跌：绿色 (#00C851)

### ⚡ 性能优化

- 数据缓存机制（5分钟 TTL）
- 按需加载图表
- Plotly 硬件加速
- 响应式设计

### 📱 兼容性

- 桌面端完整支持
- 平板端自适应
- 移动端优化
- 主流浏览器兼容

### 🔐 数据来源

- API：AKShare
- 接口：`ak.stock_zh_index_daily_tx()`
- 数据源：腾讯财经

### 📦 文件清单

#### 新增文件（7个）
1. `src/streamlit_app.py` - 主应用程序
2. `run_streamlit.bat` - Windows 启动脚本
3. `run_streamlit.sh` - Linux/Mac 启动脚本
4. `test_streamlit.py` - 测试脚本
5. `QUICKSTART.md` - 快速指南
6. `STREAMLIT_SETUP.md` - 安装指南
7. `docs/STREAMLIT_FEATURES.md` - 功能详解
8. `CHANGELOG.md` - 本文件

#### 更新文件（2个）
1. `requirements.txt` - 添加新依赖
2. `README.md` - 更新文档

### 🚀 使用方法

#### 快速启动
```bash
# 安装依赖
pip install -r requirements.txt

# 启动应用
streamlit run src/streamlit_app.py
```

#### Windows
```bash
# 双击运行
run_streamlit.bat
```

#### Linux/Mac
```bash
# 添加执行权限
chmod +x run_streamlit.sh

# 运行脚本
./run_streamlit.sh
```

### 📖 文档资源

- [README.md](README.md) - 项目总览
- [QUICKSTART.md](QUICKSTART.md) - 5分钟快速上手
- [STREAMLIT_SETUP.md](STREAMLIT_SETUP.md) - 完整安装指南
- [STREAMLIT_FEATURES.md](docs/STREAMLIT_FEATURES.md) - 功能详解

### 🐛 已知问题

- 非交易时间数据不会实时更新
- 免费接口可能有1-3分钟延迟
- 首次加载可能需要较长时间

### 🔮 下一步计划

- [ ] 添加更多技术指标
- [ ] 支持个股查询
- [ ] 实现数据导出
- [ ] 添加价格预警
- [ ] 优化移动端体验
- [ ] 添加暗色主题

---

## [1.0.0] - 2026-04-16

### 初始版本

#### 功能
- ✅ 数据源测试
- ✅ 四大指数数据获取
- ✅ 基础可视化
- ✅ 增强版实时可视化
- ✅ 数据调试工具

#### 文件
- `src/test_data_sources.py`
- `src/get_index_data.py`
- `src/visualize_index.py`
- `src/visualize_index_realtime.py`
- `src/debug_data.py`
- `docs/API_GUIDE.md`
- `README.md`
- `requirements.txt`

---

## 版本说明

### 版本号规则

采用语义化版本号：`主版本号.次版本号.修订号`

- **主版本号**：重大功能变更或不兼容的 API 修改
- **次版本号**：新增功能，向下兼容
- **修订号**：问题修复，向下兼容

### 更新类型标识

- 🎉 新增功能
- 🔄 更新内容
- 🐛 问题修复
- 📝 文档更新
- ⚡ 性能优化
- 🎨 样式改进
- 🔧 配置变更
- 🚀 部署相关

---

**最后更新**: 2026-04-17
