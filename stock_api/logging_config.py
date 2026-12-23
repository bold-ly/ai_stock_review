"""
日志配置模块
"""
import logging
import os
import re
from datetime import datetime
from logging.handlers import RotatingFileHandler, TimedRotatingFileHandler

from httpx import URL


class _RedactQueryCredentials(logging.Filter):
    _pattern = re.compile(r'''([?&](?:token|access_token|refresh_token)=)[^&#\s"'<>]+''', re.IGNORECASE)

    @classmethod
    def redact(cls, value):
        return cls._pattern.sub(r"\g<1>[redacted]", value) if isinstance(value, str) else value

    def filter(self, record):
        record.msg = self.redact(record.msg)
        if isinstance(record.args, tuple):
            # Keep the argument tuple for Uvicorn's access formatter.
            record.args = tuple(self.redact(arg) for arg in record.args)
        return True


class _ExcludeModelRequestURL(logging.Filter):
    def filter(self, record):
        args = record.args if isinstance(record.args, tuple) else ()
        return not any(isinstance(arg, URL) and arg.path.endswith("/chat/completions") for arg in args)


def setup_logging(log_dir: str = "logs", log_level: str = "INFO"):
    """
    配置日志系统
    
    参数:
        log_dir: 日志文件目录
        log_level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """
    # 创建日志目录
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    # 日志级别映射
    level_map = {
        "DEBUG": logging.DEBUG,
        "INFO": logging.INFO,
        "WARNING": logging.WARNING,
        "ERROR": logging.ERROR,
        "CRITICAL": logging.CRITICAL
    }
    level = level_map.get(log_level.upper(), logging.INFO)
    
    # 日志格式
    log_format = logging.Formatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # 控制台日志格式（简化版）
    console_format = logging.Formatter(
        fmt='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%H:%M:%S'
    )
    
    # 获取根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # 清除已有的处理器
    root_logger.handlers.clear()
    
    # 1. 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(console_format)
    root_logger.addHandler(console_handler)
    
    # 2. 所有日志文件处理器（按日期轮转）
    all_log_file = os.path.join(log_dir, f"app_{datetime.now().strftime('%Y%m%d')}.log")
    all_handler = TimedRotatingFileHandler(
        filename=all_log_file,
        when='midnight',
        interval=1,
        backupCount=30,
        encoding='utf-8'
    )
    all_handler.setLevel(logging.DEBUG)
    all_handler.setFormatter(log_format)
    all_handler.suffix = "%Y%m%d"
    root_logger.addHandler(all_handler)
    
    # 3. 错误日志文件处理器（按大小轮转）
    error_log_file = os.path.join(log_dir, "error.log")
    error_handler = RotatingFileHandler(
        filename=error_log_file,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(log_format)
    root_logger.addHandler(error_handler)
    
    # 4. API访问日志处理器
    api_log_file = os.path.join(log_dir, f"api_access_{datetime.now().strftime('%Y%m%d')}.log")
    api_handler = TimedRotatingFileHandler(
        filename=api_log_file,
        when='midnight',
        interval=1,
        backupCount=30,
        encoding='utf-8'
    )
    api_handler.setLevel(logging.INFO)
    api_handler.setFormatter(log_format)
    api_handler.suffix = "%Y%m%d"
    
    # 为uvicorn的access日志添加处理器
    uvicorn_access_logger = logging.getLogger("uvicorn.access")
    uvicorn_access_logger.addHandler(api_handler)
    for uvicorn_logger in (uvicorn_access_logger, logging.getLogger("uvicorn.error")):
        if not any(isinstance(log_filter, _RedactQueryCredentials) for log_filter in uvicorn_logger.filters):
            uvicorn_logger.addFilter(_RedactQueryCredentials())
    httpx_logger = logging.getLogger("httpx")
    if not any(isinstance(log_filter, _ExcludeModelRequestURL) for log_filter in httpx_logger.filters):
        httpx_logger.addFilter(_ExcludeModelRequestURL())
    
    # 5. 数据获取日志处理器
    data_log_file = os.path.join(log_dir, f"data_fetch_{datetime.now().strftime('%Y%m%d')}.log")
    data_handler = TimedRotatingFileHandler(
        filename=data_log_file,
        when='midnight',
        interval=1,
        backupCount=30,
        encoding='utf-8'
    )
    data_handler.setLevel(logging.INFO)
    data_handler.setFormatter(log_format)
    data_handler.suffix = "%Y%m%d"
    
    # 为数据获取模块添加处理器
    data_loggers = [
        "services",
        "stock_ai_system",
        "get_intraday_data",
        "get_market_volume",
        "get_market_distribution",
        "get_sentiment_data",
        "get_limit_board_data",
        "get_limit_board_effect"
    ]
    for logger_name in data_loggers:
        logger = logging.getLogger(logger_name)
        logger.addHandler(data_handler)
    
    # 记录启动信息
    root_logger.info("=" * 80)
    root_logger.info("股票AI系统启动")
    root_logger.info(f"日志目录: {os.path.abspath(log_dir)}")
    root_logger.info(f"日志级别: {log_level}")
    root_logger.info(f"启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    root_logger.info("=" * 80)
    
    return root_logger


def get_logger(name: str = None):
    """
    获取日志记录器
    
    参数:
        name: 日志记录器名称，通常使用 __name__
    
    返回:
        logging.Logger: 日志记录器实例
    """
    return logging.getLogger(name)


# 日志装饰器
def log_function_call(logger=None):
    """
    函数调用日志装饰器
    
    使用示例:
        @log_function_call()
        def my_function(arg1, arg2):
            pass
    """
    import functools
    
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            func_logger = logger or logging.getLogger(func.__module__)
            func_logger.info(f"调用函数: {func.__name__}")
            func_logger.debug(f"参数: args={args}, kwargs={kwargs}")
            
            try:
                result = func(*args, **kwargs)
                func_logger.info(f"函数 {func.__name__} 执行成功")
                return result
            except Exception as e:
                func_logger.error(f"函数 {func.__name__} 执行失败: {str(e)}", exc_info=True)
                raise
        
        return wrapper
    return decorator


# API请求日志中间件
class LoggingMiddleware:
    """API请求日志中间件"""
    
    def __init__(self, app):
        self.app = app
        self.logger = logging.getLogger("api.requests")
    
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            method = scope["method"]
            path = scope["path"]
            client = scope.get("client", ["unknown", 0])
            
            self.logger.info(f"请求开始: {method} {path} - 客户端: {client[0]}:{client[1]}")
            
            async def send_wrapper(message):
                if message["type"] == "http.response.start":
                    status_code = message["status"]
                    self.logger.info(f"请求完成: {method} {path} - 状态码: {status_code}")
                await send(message)
            
            await self.app(scope, receive, send_wrapper)
        else:
            await self.app(scope, receive, send)
