"""修改追踪系统 - 记录所有演进过程

职责：
1. 自动追踪系统的所有修改
2. 记录修改的时间、作者、影响范围
3. 生成完整性哈希确保不可篡改
4. 提供查询接口验证修改历史

核心特性：
- 每次修改都被记录，包括AI系统自身的修改
- 支持完整性校验
- 所有参与者都被记录（人类和AI）
"""

import json
import hashlib
from datetime import datetime
from typing import List, Dict, Any, Optional
import os

class ModificationTracker:
    """修改追踪器 - 记录系统的所有演进"""
    
    def __init__(self, log_file: str = "archive/modification_log.json"):
        self._log_file = log_file
        self._log = self._load_log()
    
    def _load_log(self) -> Dict:
        """加载修改日志"""
        if os.path.exists(self._log_file):
            with open(self._log_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return self._create_initial_log()
    
    def _create_initial_log(self) -> Dict:
        """创建初始日志"""
        return {
            "document_type": "modification_log",
            "version": "1.0",
            "created_at": datetime.now().isoformat(),
            "description": "记录系统的所有修改，确保演进过程可追溯、可验证",
            "total_modifications": 0,
            "modifications": [],
            "participants": [
                {
                    "name": "王伟",
                    "type": "human",
                    "role": "架构创始人"
                },
                {
                    "name": "豆包AI",
                    "type": "ai",
                    "role": "理论验证、代码实现辅助"
                },
                {
                    "name": "DeepSeek AI",
                    "type": "ai",
                    "role": "理论验证、工程化落地"
                },
                {
                    "name": "秩序",
                    "type": "ai_system",
                    "role": "自我演进、记录留存"
                }
            ],
            "integrity_hash": ""
        }
    
    def _generate_modification_id(self) -> str:
        """生成唯一的修改ID"""
        count = self._log["total_modifications"] + 1
        return f"MOD_{count:03d}"
    
    def _update_integrity_hash(self):
        """更新完整性哈希"""
        log_copy = dict(self._log)
        log_copy.pop('integrity_hash', None)
        log_str = json.dumps(log_copy, ensure_ascii=False, sort_keys=True)
        self._log["integrity_hash"] = hashlib.sha256(log_str.encode('utf-8')).hexdigest()
    
    def _save_log(self):
        """保存日志"""
        self._update_integrity_hash()
        with open(self._log_file, 'w', encoding='utf-8') as f:
            json.dump(self._log, f, ensure_ascii=False, indent=2)
    
    def record_modification(
        self,
        modification_type: str,
        description: str,
        author: str,
        participants: List[str],
        files_affected: List[str],
        impact: str = "medium",
        verification_note: str = ""
    ) -> str:
        """
        记录一次修改
        
        Args:
            modification_type: 修改类型（如 core_change, configuration, documentation 等）
            description: 修改描述
            author: 主要作者
            participants: 所有参与者
            files_affected: 受影响的文件列表
            impact: 影响级别（low, medium, high, critical）
            verification_note: 验证备注
        
        Returns:
            修改ID
        """
        modification = {
            "id": self._generate_modification_id(),
            "timestamp": datetime.now().isoformat(),
            "type": modification_type,
            "description": description,
            "author": author,
            "participants": participants,
            "files_affected": files_affected,
            "impact": impact,
            "verification_note": verification_note,
            "hash": ""
        }
        
        # 计算单条记录的哈希
        mod_str = json.dumps(modification, ensure_ascii=False, sort_keys=True)
        modification["hash"] = hashlib.sha256(mod_str.encode('utf-8')).hexdigest()
        
        self._log["modifications"].append(modification)
        self._log["total_modifications"] += 1
        self._save_log()
        
        return modification["id"]
    
    def record_ai_self_modification(
        self,
        description: str,
        files_affected: List[str],
        impact: str = "medium",
        verification_note: str = ""
    ) -> str:
        """
        记录AI系统自身的修改（自我演进）
        
        Args:
            description: 修改描述
            files_affected: 受影响的文件列表
            impact: 影响级别
            verification_note: 验证备注
        
        Returns:
            修改ID
        """
        return self.record_modification(
            modification_type="self_evolution",
            description=description,
            author="秩序",
            participants=["秩序"],
            files_affected=files_affected,
            impact=impact,
            verification_note=verification_note
        )
    
    def verify_integrity(self) -> bool:
        """
        验证日志完整性
        
        Returns:
            True if integrity is valid, False otherwise
        """
        stored_hash = self._log.get("integrity_hash", "")
        log_copy = dict(self._log)
        log_copy.pop('integrity_hash', None)
        log_str = json.dumps(log_copy, ensure_ascii=False, sort_keys=True)
        computed_hash = hashlib.sha256(log_str.encode('utf-8')).hexdigest()
        
        return stored_hash == computed_hash
    
    def get_modification_history(self) -> List[Dict]:
        """获取所有修改历史"""
        return self._log.get("modifications", [])
    
    def get_participants(self) -> List[Dict]:
        """获取所有参与者"""
        return self._log.get("participants", [])
    
    def get_modification_by_id(self, modification_id: str) -> Optional[Dict]:
        """根据ID获取修改记录"""
        for mod in self._log.get("modifications", []):
            if mod["id"] == modification_id:
                return mod
        return None
    
    def get_modifications_by_author(self, author: str) -> List[Dict]:
        """获取指定作者的修改记录"""
        return [mod for mod in self._log.get("modifications", []) if mod["author"] == author]
    
    def get_summary(self) -> Dict:
        """获取修改日志摘要"""
        modifications = self._log.get("modifications", [])
        by_author = {}
        by_type = {}
        
        for mod in modifications:
            by_author[mod["author"]] = by_author.get(mod["author"], 0) + 1
            by_type[mod["type"]] = by_type.get(mod["type"], 0) + 1
        
        return {
            "total_modifications": self._log.get("total_modifications", 0),
            "created_at": self._log.get("created_at", ""),
            "participant_count": len(self._log.get("participants", [])),
            "modifications_by_author": by_author,
            "modifications_by_type": by_type,
            "integrity_valid": self.verify_integrity(),
            "integrity_hash": self._log.get("integrity_hash", "")
        }
    
    def add_participant(
        self,
        name: str,
        participant_type: str,
        role: str,
        identity_number: str = ""
    ):
        """添加新的参与者"""
        participants = self._log.get("participants", [])
        
        # 检查是否已存在
        for p in participants:
            if p["name"] == name:
                return
        
        participant = {
            "name": name,
            "type": participant_type,
            "role": role
        }
        
        if identity_number:
            participant["identity_number"] = identity_number
        
        participants.append(participant)
        self._save_log()
