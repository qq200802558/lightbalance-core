"""RuleManager - 规则管理与回滚模块

职责：
1. 管理规则文件的读取、修改、保存
2. 实现规则版本控制和回滚机制
3. 记录所有规则变更操作日志
4. 提供自省查询接口
"""

import json
import os
import hashlib
import shutil
from datetime import datetime
from typing import Dict, Optional, List, Any
from pathlib import Path
from .log_keeper import get_log_keeper


class RuleManager:
    """规则管理器 - 支持规则修改、版本控制和回滚"""
    
    def __init__(self, rules_dir: str = None):
        """
        初始化规则管理器
        
        :param rules_dir: 规则文件目录，默认 ~/Documents/LightBalance/rules
        """
        if rules_dir is None:
            self._rules_dir = Path.home() / "Documents" / "LightBalance" / "rules"
        else:
            self._rules_dir = Path(rules_dir)
        
        self._rules_dir.mkdir(parents=True, exist_ok=True)
        
        # 版本历史目录
        self._history_dir = self._rules_dir / "history"
        self._history_dir.mkdir(exist_ok=True)
        
        # 当前加载的规则
        self._rules: Dict[str, Any] = {}
        
        # 操作日志
        self._operation_log: List[Dict] = []
        
        # 日志守护器
        self._log_keeper = get_log_keeper()
        
        # 加载规则
        self._load_all_rules()
    
    def _load_all_rules(self):
        """加载所有规则文件"""
        for rule_file in self._rules_dir.glob("*.json"):
            try:
                with open(rule_file, "r", encoding="utf-8") as f:
                    rule_name = rule_file.stem
                    self._rules[rule_name] = json.load(f)
            except Exception as e:
                print(f"Failed to load rule file {rule_file}: {e}")
    
    def get_rule(self, rule_name: str) -> Optional[Dict]:
        """获取指定规则"""
        return self._rules.get(rule_name)
    
    def get_all_rules(self) -> Dict[str, Any]:
        """获取所有规则"""
        return dict(self._rules)
    
    def set_rule(self, rule_name: str, content: Dict, reason: str = "") -> bool:
        """
        修改或创建规则
        
        :param rule_name: 规则名称
        :param content: 规则内容
        :param reason: 修改原因
        :return: 是否成功
        """
        try:
            # 记录旧值用于回滚
            old_value = self._rules.get(rule_name)
            
            # 创建版本快照
            self._create_version_snapshot(rule_name, reason)
            
            # 更新规则
            self._rules[rule_name] = content
            
            # 保存到文件
            rule_file = self._rules_dir / f"{rule_name}.json"
            with open(rule_file, "w", encoding="utf-8") as f:
                json.dump(content, f, ensure_ascii=False, indent=2)
            
            # 记录操作日志
            self._record_operation("SET_RULE", rule_name, old_value, content, reason)
            
            # 记录到LogKeeper
            self._log_keeper.record_action(
                self._log_keeper._generate_trace_id(),
                f"Rule modified: {rule_name}",
                result_code=0
            )
            
            return True
        except Exception as e:
            self._log_keeper.record_error(
                self._log_keeper._generate_trace_id(),
                "rule_manager",
                f"Failed to set rule {rule_name}: {str(e)}"
            )
            return False
    
    def delete_rule(self, rule_name: str, reason: str = "") -> bool:
        """
        删除规则
        
        :param rule_name: 规则名称
        :param reason: 删除原因
        :return: 是否成功
        """
        try:
            if rule_name not in self._rules:
                return False
            
            # 记录旧值
            old_value = self._rules[rule_name]
            
            # 创建版本快照
            self._create_version_snapshot(rule_name, reason)
            
            # 删除规则
            del self._rules[rule_name]
            
            # 删除文件
            rule_file = self._rules_dir / f"{rule_name}.json"
            if rule_file.exists():
                rule_file.unlink()
            
            # 记录操作日志
            self._record_operation("DELETE_RULE", rule_name, old_value, None, reason)
            
            # 记录到LogKeeper
            self._log_keeper.record_action(
                self._log_keeper._generate_trace_id(),
                f"Rule deleted: {rule_name}",
                result_code=0
            )
            
            return True
        except Exception as e:
            self._log_keeper.record_error(
                self._log_keeper._generate_trace_id(),
                "rule_manager",
                f"Failed to delete rule {rule_name}: {str(e)}"
            )
            return False
    
    def _create_version_snapshot(self, rule_name: str, reason: str = ""):
        """创建规则版本快照"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        snapshot_file = self._history_dir / f"{rule_name}_{timestamp}.json"
        
        # 保存当前状态
        if rule_name in self._rules:
            with open(snapshot_file, "w", encoding="utf-8") as f:
                json.dump({
                    "timestamp": datetime.now().isoformat(),
                    "rule_name": rule_name,
                    "content": self._rules[rule_name],
                    "reason": reason,
                    "hash": self._calculate_hash(json.dumps(self._rules[rule_name]))
                }, f, ensure_ascii=False, indent=2)
        
        # 保留最近10个版本
        self._cleanup_history(rule_name)
    
    def _cleanup_history(self, rule_name: str, keep_count: int = 10):
        """清理历史版本，保留指定数量"""
        snapshots = sorted(self._history_dir.glob(f"{rule_name}_*.json"), reverse=True)
        for snap in snapshots[keep_count:]:
            snap.unlink()
    
    def _calculate_hash(self, content: str) -> str:
        """计算内容哈希"""
        return hashlib.sha256(content.encode()).hexdigest()
    
    def _record_operation(self, op_type: str, target: str, 
                          old_value: Any, new_value: Any, reason: str = ""):
        """记录操作日志"""
        operation = {
            "timestamp": datetime.now().isoformat(),
            "operation_type": op_type,
            "target": target,
            "old_value": old_value,
            "new_value": new_value,
            "reason": reason,
            "hash": self._calculate_hash(str(old_value) + str(new_value))
        }
        self._operation_log.append(operation)
        
        # 保留最近100条操作日志
        if len(self._operation_log) > 100:
            self._operation_log = self._operation_log[-100:]
    
    def rollback(self, steps: int = 1) -> List[Dict]:
        """
        回滚最近N步操作
        
        :param steps: 回滚步数
        :return: 被撤销的操作列表
        """
        undone = []
        
        for _ in range(min(steps, len(self._operation_log))):
            operation = self._operation_log.pop()
            
            if operation["operation_type"] == "SET_RULE":
                # 恢复旧值
                if operation["old_value"] is not None:
                    self._rules[operation["target"]] = operation["old_value"]
                    rule_file = self._rules_dir / f"{operation['target']}.json"
                    with open(rule_file, "w", encoding="utf-8") as f:
                        json.dump(operation["old_value"], f, ensure_ascii=False, indent=2)
                else:
                    # 原来是不存在的，删除新建的
                    del self._rules[operation["target"]]
                    rule_file = self._rules_dir / f"{operation['target']}.json"
                    if rule_file.exists():
                        rule_file.unlink()
            
            elif operation["operation_type"] == "DELETE_RULE":
                # 恢复被删除的规则
                if operation["old_value"] is not None:
                    self._rules[operation["target"]] = operation["old_value"]
                    rule_file = self._rules_dir / f"{operation['target']}.json"
                    with open(rule_file, "w", encoding="utf-8") as f:
                        json.dump(operation["old_value"], f, ensure_ascii=False, indent=2)
            
            undone.append(operation)
            
            # 记录回滚操作
            self._log_keeper.record_action(
                self._log_keeper._generate_trace_id(),
                f"Rollback: {operation['operation_type']} {operation['target']}",
                result_code=0
            )
        
        return undone
    
    def rollback_to_version(self, rule_name: str, version_timestamp: str) -> bool:
        """
        回滚到指定版本
        
        :param rule_name: 规则名称
        :param version_timestamp: 版本时间戳（格式：YYYYMMDD_HHMMSS）
        :return: 是否成功
        """
        snapshot_file = self._history_dir / f"{rule_name}_{version_timestamp}.json"
        
        if not snapshot_file.exists():
            return False
        
        try:
            with open(snapshot_file, "r", encoding="utf-8") as f:
                snapshot = json.load(f)
            
            # 保存当前状态作为新版本
            self._create_version_snapshot(rule_name, f"Rollback to {version_timestamp}")
            
            # 恢复旧版本
            self._rules[rule_name] = snapshot["content"]
            rule_file = self._rules_dir / f"{rule_name}.json"
            with open(rule_file, "w", encoding="utf-8") as f:
                json.dump(snapshot["content"], f, ensure_ascii=False, indent=2)
            
            # 记录操作日志
            self._record_operation(
                "ROLLBACK_VERSION",
                rule_name,
                None,
                snapshot["content"],
                f"Rollback to version {version_timestamp}"
            )
            
            return True
        except Exception as e:
            self._log_keeper.record_error(
                self._log_keeper._generate_trace_id(),
                "rule_manager",
                f"Failed to rollback {rule_name} to {version_timestamp}: {str(e)}"
            )
            return False
    
    def get_history(self, rule_name: str = None) -> List[Dict]:
        """
        获取规则历史版本
        
        :param rule_name: 规则名称，None表示获取所有
        :return: 历史版本列表
        """
        history = []
        
        if rule_name:
            snapshots = sorted(self._history_dir.glob(f"{rule_name}_*.json"), reverse=True)
        else:
            snapshots = sorted(self._history_dir.glob("*_*.json"), reverse=True)
        
        for snap in snapshots:
            try:
                with open(snap, "r", encoding="utf-8") as f:
                    history.append(json.load(f))
            except Exception:
                continue
        
        return history
    
    def get_operation_log(self, limit: int = 20) -> List[Dict]:
        """获取操作日志"""
        return self._operation_log[-limit:]
    
    def get_rules_summary(self) -> Dict:
        """获取规则摘要"""
        summary = {
            "total_rules": len(self._rules),
            "rule_names": list(self._rules.keys()),
            "total_operations": len(self._operation_log),
            "history_count": len(list(self._history_dir.glob("*_*.json"))),
            "last_modified": None
        }
        
        if self._operation_log:
            summary["last_modified"] = self._operation_log[-1]["timestamp"]
        
        return summary
    
    def validate_rules(self) -> Dict[str, bool]:
        """验证所有规则的完整性"""
        results = {}
        
        for rule_name, content in self._rules.items():
            try:
                # 简单验证：检查必要字段
                if isinstance(content, dict):
                    results[rule_name] = True
                else:
                    results[rule_name] = False
            except Exception:
                results[rule_name] = False
        
        return results


# 全局单例
_rule_manager_instance = None


def get_rule_manager() -> RuleManager:
    """获取全局规则管理器实例"""
    global _rule_manager_instance
    if _rule_manager_instance is None:
        _rule_manager_instance = RuleManager()
    return _rule_manager_instance
