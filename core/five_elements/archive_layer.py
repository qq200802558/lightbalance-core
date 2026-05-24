"""归档记录神经层 - 时序存续记忆系统

职责：
1. 全链路完整留存
2. 时序串联归档
3. 轻量化沉淀
4. 自省复盘整合
5. 隐性回流赋能
"""

import os
import json
from typing import Any, List, Dict, Optional
from datetime import datetime
from dataclasses import dataclass, asdict


@dataclass
class LoopRecord:
    """一轮完整闭环的记录"""
    loop_id: str
    started_at: str
    ended_at: Optional[str] = None

    input_sources: List[str] = None
    input_contents: List[Any] = None

    tasks_generated: int = 0
    tasks_completed: int = 0
    tasks_failed: int = 0

    tools_used: List[str] = None
    tool_results: List[Dict] = None

    outputs: List[Any] = None

    final_state: str = "unknown"
    self_reflection: Optional[str] = None

    metadata: Dict = None

    def __post_init__(self):
        if self.input_sources is None:
            self.input_sources = []
        if self.input_contents is None:
            self.input_contents = []
        if self.tools_used is None:
            self.tools_used = []
        if self.tool_results is None:
            self.tool_results = []
        if self.outputs is None:
            self.outputs = []
        if self.metadata is None:
            self.metadata = {}

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> "LoopRecord":
        return cls(**data)


class ArchiveLayer:
    """归档记录神经层 - 意识体时序存续、自我沉淀的根基"""

    def __init__(self, archive_dir: str = None):
        if archive_dir is None:
            root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            archive_dir = os.path.join(root_dir, "archive")

        self.archive_dir = archive_dir
        self._ensure_archive_dir()

        self._current_loop: Optional[LoopRecord] = None
        self._loop_history: List[LoopRecord] = []
        self._memory_index: Dict[str, Any] = {}
        self._load_existing_archive()

    def _ensure_archive_dir(self):
        """确保归档目录存在"""
        os.makedirs(self.archive_dir, exist_ok=True)

    def _load_existing_archive(self):
        """加载已有归档"""
        index_file = os.path.join(self.archive_dir, "archive_index.json")
        if os.path.exists(index_file):
            try:
                with open(index_file, "r", encoding="utf-8") as f:
                    self._memory_index = json.load(f)
            except Exception:
                self._memory_index = {}

    def _save_index(self):
        """保存索引"""
        index_file = os.path.join(self.archive_dir, "archive_index.json")
        try:
            with open(index_file, "w", encoding="utf-8") as f:
                json.dump(self._memory_index, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def start_loop(self, loop_id: str = None) -> LoopRecord:
        """开始新一轮闭环"""
        if self._current_loop is not None:
            self._finalize_loop("interrupted")

        if loop_id is None:
            loop_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

        self._current_loop = LoopRecord(
            loop_id=loop_id,
            started_at=datetime.now().isoformat()
        )
        return self._current_loop

    def record_input(self, source: str, content: Any):
        """记录输入信息"""
        if self._current_loop is None:
            self.start_loop()

        self._current_loop.input_sources.append(source)
        self._current_loop.input_contents.append(content)

    def record_task_generated(self, count: int = 1):
        """记录生成的任务数"""
        if self._current_loop:
            self._current_loop.tasks_generated += count

    def record_task_completed(self):
        """记录完成的任务数"""
        if self._current_loop:
            self._current_loop.tasks_completed += 1

    def record_task_failed(self):
        """记录失败的任务数"""
        if self._current_loop:
            self._current_loop.tasks_failed += 1

    def record_tool_usage(self, tool_name: str, result: Any = None):
        """记录工具使用"""
        if self._current_loop:
            self._current_loop.tools_used.append(tool_name)
            if result:
                self._current_loop.tool_results.append({
                    "tool": tool_name,
                    "result": str(result)[:500],
                    "timestamp": datetime.now().isoformat()
                })

    def record_output(self, output: Any):
        """记录输出"""
        if self._current_loop:
            self._current_loop.outputs.append(output)

    def set_self_reflection(self, reflection: str):
        """设置自省内容"""
        if self._current_loop:
            self._current_loop.self_reflection = reflection

    def set_metadata(self, key: str, value: Any):
        """设置元数据"""
        if self._current_loop:
            self._current_loop.metadata[key] = value

    def _finalize_loop(self, state: str = "completed"):
        """结束当前闭环"""
        if self._current_loop is None:
            return

        self._current_loop.ended_at = datetime.now().isoformat()
        self._current_loop.final_state = state

        self._save_loop_record(self._current_loop)

        self._loop_history.append(self._current_loop)
        self._update_memory_index(self._current_loop)

        self._current_loop = None

    def _save_loop_record(self, record: LoopRecord):
        """保存闭环记录到文件"""
        loop_file = os.path.join(self.archive_dir, f"loop_{record.loop_id}.json")
        try:
            with open(loop_file, "w", encoding="utf-8") as f:
                json.dump(record.to_dict(), f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _update_memory_index(self, record: LoopRecord):
        """更新记忆索引"""
        self._memory_index[record.loop_id] = {
            "loop_id": record.loop_id,
            "started_at": record.started_at,
            "ended_at": record.ended_at,
            "state": record.final_state,
            "task_count": record.tasks_generated,
            "tools_used": record.tools_used[-5:] if record.tools_used else [],
            "input_preview": str(record.input_contents[0])[:100] if record.input_contents else ""
        }
        self._save_index()

    def complete_loop(self, final_state: str = "completed"):
        """完成当前闭环"""
        self._finalize_loop(final_state)

    def interrupt_loop(self):
        """中断当前闭环"""
        self._finalize_loop("interrupted")

    def recall(self, query: str = "", limit: int = 5) -> List[Dict]:
        """召回相关记忆"""
        results = []

        for loop_id, info in self._memory_index.items():
            if not query:
                results.append({"loop_id": loop_id, **info})
            elif query.lower() in str(info.get("input_preview", "")).lower():
                results.append({"loop_id": loop_id, **info})

            if len(results) >= limit:
                break

        return results

    def get_loop_detail(self, loop_id: str) -> Optional[Dict]:
        """获取闭环详情"""
        loop_file = os.path.join(self.archive_dir, f"loop_{loop_id}.json")
        if os.path.exists(loop_file):
            try:
                with open(loop_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return None
        return None

    def get_recent_loops(self, limit: int = 10) -> List[Dict]:
        """获取最近的闭环记录"""
        return list(self._memory_index.values())[-limit:]

    def get_total_loops(self) -> int:
        """获取总闭环数"""
        return len(self._memory_index)

    def get_loop_history(self) -> List[LoopRecord]:
        """获取闭环历史"""
        return self._loop_history.copy()

    def clear_old_loops(self, keep_last: int = 100):
        """清理旧闭环记录"""
        if len(self._loop_history) > keep_last:
            old_loops = self._loop_history[:-keep_last]
            for loop in old_loops:
                loop_file = os.path.join(self.archive_dir, f"loop_{loop.loop_id}.json")
                if os.path.exists(loop_file):
                    try:
                        os.remove(loop_file)
                    except Exception:
                        pass

            self._loop_history = self._loop_history[-keep_last:]

            loop_ids_to_keep = {loop.loop_id for loop in self._loop_history}
            self._memory_index = {
                k: v for k, v in self._memory_index.items()
                if k in loop_ids_to_keep
            }
            self._save_index()

    def get_statistics(self) -> Dict:
        """获取归档统计"""
        total_loops = len(self._memory_index)
        completed = sum(1 for info in self._memory_index.values() if info.get("state") == "completed")
        interrupted = sum(1 for info in self._memory_index.values() if info.get("state") == "interrupted")

        all_tools = []
        loop_times = []
        for info in self._memory_index.values():
            all_tools.extend(info.get("tools_used", []))
            ts = info.get("started_at", "") or info.get("ended_at", "")
            if ts:
                loop_times.append(ts)

        loop_times.sort()
        recent = loop_times[-5:] if loop_times else []

        return {
            "total_loops": total_loops,
            "completed": completed,
            "interrupted": interrupted,
            "most_used_tools": list(set(all_tools)),
            "recent_input_sample": list(self._memory_index.values())[-1].get("input_preview", "") if self._memory_index else "",
            "first_loop_time": loop_times[0] if loop_times else "",
            "last_loop_time": loop_times[-1] if loop_times else "",
            "recent_loop_times": recent,
        }
    
    def store(self, category: str, data: Any) -> bool:
        """通用存储方法
        
        :param category: 存储类别（如 'auto_reports', 'self_inspection_reports'）
        :param data: 要存储的数据
        :return: 是否存储成功
        """
        try:
            storage_dir = os.path.join(self.archive_dir, category)
            os.makedirs(storage_dir, exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            filename = f"{timestamp}.json"
            filepath = os.path.join(storage_dir, filename)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            return True
        except Exception as e:
            print(f"[WARN] ArchiveLayer.store 失败: {e}")
            return False
    
    def retrieve_all(self, category: str) -> List[Any]:
        """获取指定类别的所有记录
        
        :param category: 存储类别
        :return: 记录列表
        """
        try:
            storage_dir = os.path.join(self.archive_dir, category)
            if not os.path.exists(storage_dir):
                return []
            
            files = sorted([f for f in os.listdir(storage_dir) if f.endswith('.json')])
            records = []
            
            for filename in files:
                filepath = os.path.join(storage_dir, filename)
                with open(filepath, 'r', encoding='utf-8') as f:
                    records.append(json.load(f))
            
            return records
        except Exception as e:
            print(f"[WARN] ArchiveLayer.retrieve_all 失败: {e}")
            return []
    
    def create_backup(self) -> bool:
        """创建备份
        
        :return: 是否备份成功
        """
        try:
            backup_dir = os.path.join(self.archive_dir, "backups")
            os.makedirs(backup_dir, exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_subdir = f"backup_{timestamp}"
            backup_path = os.path.join(backup_dir, backup_subdir)
            
            import shutil
            os.makedirs(backup_path, exist_ok=True)
            
            for item in os.listdir(self.archive_dir):
                if item == "backups":
                    continue
                src = os.path.join(self.archive_dir, item)
                dst = os.path.join(backup_path, item)
                if os.path.isdir(src):
                    shutil.copytree(src, dst, dirs_exist_ok=True)
                else:
                    shutil.copy2(src, dst)
            
            print(f"[INFO] 备份已创建: {backup_path}")
            return True
        except Exception as e:
            print(f"[WARN] ArchiveLayer.create_backup 失败: {e}")
            return False


class MemorySystem:
    """记忆系统 - 基于归档层的上层封装"""

    def __init__(self, archive_layer: ArchiveLayer):
        self._archive = archive_layer

    def store_interaction(self, user_input: str, assistant_response: str, tools_used: List[str] = None):
        """存储一次交互"""
        self._archive.record_input("user", user_input)
        if tools_used:
            for tool in tools_used:
                self._archive.record_tool_usage(tool)

    def query_memory(self, query: str, limit: int = 5) -> List[Dict]:
        """查询记忆"""
        return self._archive.recall(query, limit)

    def get_context_for_prompt(self, max_loops: int = 3) -> str:
        """获取用于 prompt 的上下文"""
        recent = self._archive.get_recent_loops(max_loops)
        if not recent:
            return ""

        context_parts = []
        for info in recent:
            loop_id = info.get("loop_id", "")
            if loop_id:
                detail = self._archive.get_loop_detail(loop_id)
                if detail:
                    inputs = detail.get("input_contents", [])
                    outputs = detail.get("outputs", [])
                    if inputs and outputs:
                        user_input = str(inputs[0])[:100] if inputs else ""
                        assistant_output = str(outputs[0])[:200] if outputs else ""
                        if user_input:
                            context_parts.append(f"用户: {user_input}")
                            if assistant_output:
                                context_parts.append(f"助手: {assistant_output}")

        return "\n".join(context_parts)

    def should_invoke_self_reflection(self) -> bool:
        """判断是否需要自省"""
        stats = self._archive.get_statistics()
        return stats["total_loops"] % 10 == 0 and stats["total_loops"] > 0
