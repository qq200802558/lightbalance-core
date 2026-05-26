"""本地错误日志模块 - 作为 guardian.error_channel 的备用方案

当 guardian.error_channel 不可用时，提供本地文件日志记录功能
"""

import os
import json
import time
from datetime import datetime
from typing import Optional

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
LOG_FILE = os.path.join(LOG_DIR, "chat_window_errors.log")


class LocalLogger:
    """本地日志记录器"""
    
    def __init__(self, source: str = "chat_window"):
        self._source = source
        self._ensure_log_dir()
    
    def _ensure_log_dir(self):
        """确保日志目录存在"""
        try:
            os.makedirs(LOG_DIR, exist_ok=True)
        except Exception:
            pass
    
    def _write_log(self, level: str, message: str, detail: str = ""):
        """写入日志文件"""
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            log_entry = {
                "timestamp": timestamp,
                "source": self._source,
                "level": level,
                "message": message,
                "detail": detail
            }
            
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
        except Exception:
            pass
    
    def info(self, message: str, detail: str = ""):
        """记录信息"""
        self._write_log("INFO", message, detail)
    
    def warning(self, message: str, detail: str = ""):
        """记录警告"""
        self._write_log("WARNING", message, detail)
    
    def error(self, message: str, detail: str = ""):
        """记录错误"""
        self._write_log("ERROR", message, detail)
    
    @staticmethod
    def get_log_file_path() -> str:
        """获取日志文件路径"""
        return LOG_FILE
    
    @staticmethod
    def read_recent_logs(count: int = 50) -> list:
        """读取最近的日志记录"""
        logs = []
        try:
            if not os.path.exists(LOG_FILE):
                return logs
            
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            logs.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass
                        if len(logs) > count:
                            break
        except Exception:
            pass
        
        return logs[-count:]


def get_logger(source: str = "chat_window") -> LocalLogger:
    """获取日志记录器实例"""
    return LocalLogger(source)


# 便捷函数
def log_info(message: str, detail: str = ""):
    """记录信息"""
    get_logger().info(message, detail)


def log_warning(message: str, detail: str = ""):
    """记录警告"""
    get_logger().warning(message, detail)


def log_error(message: str, detail: str = ""):
    """记录错误"""
    get_logger().error(message, detail)