"""LogKeeper - 运行数据流日志模块

职责：
1. 接收并持久化每个闭环阶段的日志
2. 生成 trace_id 追踪完整因果链
3. 支持内存队列 + 文件追加或 SQLite
4. 提供查询接口用于自省分析
"""

import json
import uuid
import os
import hashlib
from datetime import datetime
from typing import Dict, Optional, List, Any
from pathlib import Path


class LogKeeper:
    """运行数据流日志守护器"""
    
    def __init__(self, log_dir: str = None, storage_type: str = "file"):
        """
        初始化 LogKeeper
        
        :param log_dir: 日志存储目录，默认 ~/Documents/LightBalance/logs
        :param storage_type: 存储类型，可选 'file' 或 'sqlite'
        """
        if log_dir is None:
            self._log_dir = Path.home() / "Documents" / "LightBalance" / "logs"
        else:
            self._log_dir = Path(log_dir)
        
        self._log_dir.mkdir(parents=True, exist_ok=True)
        self._storage_type = storage_type
        self._memory_queue: List[Dict] = []
        self._max_queue_size = 1000
        
        # 今日日志文件
        self._today_file = self._log_dir / f"{datetime.now().strftime('%Y%m%d')}.log"
        
    def _generate_trace_id(self) -> str:
        """生成唯一追踪ID"""
        return str(uuid.uuid4())[:8] + "-" + str(int(datetime.now().timestamp()))
    
    def record_input(self, raw_input: str, normalized: str = "") -> str:
        """记录输入层数据"""
        trace_id = self._generate_trace_id()
        
        log_entry = {
            "trace_id": trace_id,
            "timestamp": datetime.now().isoformat(),
            "layer": "input",
            "data": {
                "type": "text",
                "raw": raw_input,
                "normalized": normalized if normalized else self._normalize_input(raw_input)
            }
        }
        
        self._save_log(log_entry)
        return trace_id
    
    def record_center(self, trace_id: str, trigger: str, decision_chain: List[str],
                     selected_action: str, causality_reason: str = "",
                     anomaly_info: Optional[Dict] = None,
                     metadata: Optional[Dict] = None):
        """记录中枢层决策过程"""
        log_entry = {
            "trace_id": trace_id,
            "timestamp": datetime.now().isoformat(),
            "layer": "center",
            "data": {
                "trigger": trigger,
                "decision_chain": decision_chain,
                "selected_action": selected_action,
                "causality_reason": causality_reason,
                "anomaly_info": anomaly_info or {},
                "metadata": metadata or {}
            }
        }

        self._save_log(log_entry)
    
    def record_action(self, trace_id: str, execute: str, access_archives: List[str] = None,
                     result_code: int = 0, error: str = ""):
        """记录执行层执行结果"""
        log_entry = {
            "trace_id": trace_id,
            "timestamp": datetime.now().isoformat(),
            "layer": "action",
            "data": {
                "execute": execute,
                "access_archives": access_archives or [],
                "result_code": result_code,
                "error": error
            }
        }
        
        self._save_log(log_entry)
    
    def record_output(self, trace_id: str, expression: str, format_type: str = "text",
                     metadata: Optional[Dict] = None):
        """记录输出层表达内容"""
        log_entry = {
            "trace_id": trace_id,
            "timestamp": datetime.now().isoformat(),
            "layer": "output",
            "data": {
                "expression": expression[:500] + "..." if len(expression) > 500 else expression,
                "format": format_type,
                "metadata": metadata or {}
            }
        }
        
        self._save_log(log_entry)
    
    def record_archive(self, trace_id: str, indexed: bool = True, hash_value: str = ""):
        """记录归档层状态"""
        log_entry = {
            "trace_id": trace_id,
            "timestamp": datetime.now().isoformat(),
            "layer": "archive",
            "data": {
                "indexed": indexed,
                "hash": hash_value
            }
        }
        
        self._save_log(log_entry)
    
    def record_error(self, trace_id: str, layer: str, error: str, stack_trace: str = ""):
        """记录错误日志"""
        log_entry = {
            "trace_id": trace_id,
            "timestamp": datetime.now().isoformat(),
            "layer": layer,
            "level": "ERROR",
            "data": {
                "error": error,
                "stack_trace": stack_trace[:1000] if stack_trace else ""
            }
        }
        
        self._save_log(log_entry)
    
    def _normalize_input(self, raw_input: str) -> str:
        """简单的输入归一化"""
        input_lower = raw_input.strip().lower()
        
        if any(keyword in input_lower for keyword in ["架构", "原理", "设计"]):
            return "architecture_query"
        elif any(keyword in input_lower for keyword in ["修改", "优化", "改进"]):
            return "modification_request"
        elif any(keyword in input_lower for keyword in ["帮助", "怎么", "如何"]):
            return "help_request"
        else:
            return "general_dialogue"
    
    def _save_log(self, log_entry: Dict):
        """保存日志到存储"""
        # 添加到内存队列
        self._memory_queue.append(log_entry)
        
        # 队列满时写入文件
        if len(self._memory_queue) >= self._max_queue_size:
            self._flush_queue()
        
        # 同时直接写入文件（确保不丢失）
        self._append_to_file(log_entry)
    
    def _append_to_file(self, log_entry: Dict):
        """追加到日志文件"""
        try:
            with open(self._today_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
        except Exception as e:
            print(f"LogKeeper write error: {e}")
    
    def _flush_queue(self):
        """刷新内存队列到文件"""
        try:
            with open(self._today_file, "a", encoding="utf-8") as f:
                for entry in self._memory_queue:
                    f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            self._memory_queue.clear()
        except Exception as e:
            print(f"LogKeeper flush error: {e}")
    
    def query_by_trace_id(self, trace_id: str) -> List[Dict]:
        """根据trace_id查询完整因果链"""
        results = []
        
        # 先查内存队列
        for entry in self._memory_queue:
            if entry["trace_id"] == trace_id:
                results.append(entry)
        
        # 再查文件
        try:
            with open(self._today_file, "r", encoding="utf-8") as f:
                for line in f:
                    try:
                        entry = json.loads(line)
                        if entry["trace_id"] == trace_id:
                            results.append(entry)
                    except json.JSONDecodeError:
                        continue
        except FileNotFoundError:
            pass
        
        # 按时间排序
        return sorted(results, key=lambda x: x["timestamp"])
    
    def query_by_layer(self, layer: str, limit: int = 10) -> List[Dict]:
        """根据层级查询日志"""
        results = []
        
        # 查内存队列
        for entry in self._memory_queue:
            if entry.get("layer") == layer:
                results.append(entry)
        
        # 查文件（倒序读取）
        try:
            with open(self._today_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
                for line in reversed(lines):
                    try:
                        entry = json.loads(line)
                        if entry.get("layer") == layer:
                            results.append(entry)
                            if len(results) >= limit:
                                break
                    except json.JSONDecodeError:
                        continue
        except FileNotFoundError:
            pass
        
        return results[-limit:]
    
    def get_today_summary(self) -> Dict:
        """获取今日运行摘要"""
        summary = {
            "total_requests": 0,
            "by_layer": {"input": 0, "center": 0, "action": 0, "output": 0, "archive": 0},
            "by_type": {},
            "errors": 0,
            "start_time": None,
            "last_time": None
        }
        
        # 合并内存和文件
        all_entries = list(self._memory_queue)
        
        try:
            with open(self._today_file, "r", encoding="utf-8") as f:
                for line in f:
                    try:
                        all_entries.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        except FileNotFoundError:
            pass
        
        for entry in all_entries:
            layer = entry.get("layer")
            if layer in summary["by_layer"]:
                summary["by_layer"][layer] += 1
            
            if entry.get("level") == "ERROR":
                summary["errors"] += 1
            
            # 统计输入类型
            if layer == "input":
                input_type = entry["data"].get("normalized", "unknown")
                summary["by_type"][input_type] = summary["by_type"].get(input_type, 0) + 1
            
            timestamp = entry.get("timestamp")
            if timestamp:
                if not summary["start_time"] or timestamp < summary["start_time"]:
                    summary["start_time"] = timestamp
                if not summary["last_time"] or timestamp > summary["last_time"]:
                    summary["last_time"] = timestamp
        
        summary["total_requests"] = summary["by_layer"]["input"]
        return summary
    
    def get_daily_log_hash(self, date_str: str = None) -> str:
        """获取指定日期日志的完整性哈希"""
        if date_str is None:
            date_str = datetime.now().strftime("%Y%m%d")
        
        log_file = self._log_dir / f"{date_str}.log"
        
        if not log_file.exists():
            return ""
        
        try:
            with open(log_file, "rb") as f:
                content = f.read()
                return hashlib.sha256(content).hexdigest()
        except Exception as e:
            print(f"Hash calculation error: {e}")
            return ""
    
    def close(self):
        """关闭时刷新队列"""
        self._flush_queue()


# 全局单例
_log_keeper_instance = None

def get_log_keeper() -> LogKeeper:
    """获取全局 LogKeeper 实例"""
    global _log_keeper_instance
    if _log_keeper_instance is None:
        _log_keeper_instance = LogKeeper()
    return _log_keeper_instance
