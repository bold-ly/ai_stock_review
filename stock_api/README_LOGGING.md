# 日志系统说明

## 日志文件位置

所有日志文件保存在 `stock_api/logs/` 目录下：

```
stock_api/
├── logs/
│   ├── app_20260508.log          # 当日所有日志（按天轮转）
│   ├── api_access_20260508.log   # API访问日志（按天轮转）
│   ├── data_fetch_20260508.log   # 数据获取日志（按天轮转）
│   ├── error.log                 # 错误日志（按大小轮转，最多5个文件）
│   └── startup_20260508.log      # 启动日志
```

## 日志级别

- **DEBUG**: 详细的调试信息
- **INFO**: 一般信息（默认级别）
- **WARNING**: 警告信息
- **ERROR**: 错误信息
- **CRITICAL**: 严重错误

## 日志内容

### 1. 应用日志 (app_YYYYMMDD.log)
记录所有系统运行日志，包括：
- 系统启动/关闭
- 配置加载
- 模块初始化
- 一般运行信息

### 2. API访问日志 (api_access_YYYYMMDD.log)
记录所有API请求，包括：
- 请求方法和路径
- 客户端IP和端口
- 响应状态码
- 请求处理时间

### 3. 数据获取日志 (data_fetch_YYYYMMDD.log)
记录数据获取过程，包括：
- 数据源调用
- 数据获取成功/失败
- 数据处理过程
- 数据库操作

### 4. 错误日志 (error.log)
只记录ERROR和CRITICAL级别的错误，包括：
- 异常堆栈信息
- 错误发生的位置
- 错误上下文

### 5. 启动日志 (startup_YYYYMMDD.log)
记录系统启动过程，包括：
- Python环境检查
- 依赖包检查
- 服务启动信息

## 日志轮转策略

### 按时间轮转（每日）
- `app_*.log` - 保留30天
- `api_access_*.log` - 保留30天
- `data_fetch_*.log` - 保留30天
- `startup_*.log` - 保留30天

### 按大小轮转
- `error.log` - 单文件最大10MB，保留5个备份文件

## 日志格式

```
2026-05-08 14:30:25 - module_name - INFO - filename.py:123 - 日志消息内容
```

格式说明：
- 时间戳：精确到秒
- 模块名：日志来源模块
- 级别：日志级别
- 位置：文件名和行号
- 消息：具体日志内容

## 使用示例

### 在代码中使用日志

```python
from logging_config import get_logger

# 获取日志记录器
logger = get_logger(__name__)

# 记录不同级别的日志
logger.debug("调试信息")
logger.info("一般信息")
logger.warning("警告信息")
logger.error("错误信息")
logger.critical("严重错误")
```

### 使用日志装饰器

```python
from logging_config import log_function_call

@log_function_call()
def my_function(arg1, arg2):
    """函数调用会自动记录日志"""
    return arg1 + arg2
```

## 查看日志

### Windows
```bash
# 查看最新日志
type logs\app_20260508.log

# 实时查看日志（需要安装tail工具）
tail -f logs\app_20260508.log

# 查看错误日志
type logs\error.log
```

### Linux/Mac
```bash
# 查看最新日志
cat logs/app_20260508.log

# 实时查看日志
tail -f logs/app_20260508.log

# 查看错误日志
cat logs/error.log

# 搜索特定内容
grep "ERROR" logs/app_20260508.log
```

## 日志配置

可以在 `logging_config.py` 中修改：
- 日志目录
- 日志级别
- 日志格式
- 轮转策略
- 保留天数

## 注意事项

1. 日志文件会自动创建，无需手动创建目录
2. 日志文件使用UTF-8编码，支持中文
3. 错误日志会同时输出到控制台和文件
4. 生产环境建议设置日志级别为INFO或WARNING
5. 定期清理过期日志文件以节省磁盘空间
