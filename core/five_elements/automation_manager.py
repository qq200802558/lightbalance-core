"""自动化管理器 - 支持定时任务和自动执行"""

import time
import threading
import json
import os
from datetime import datetime, timedelta
from typing import Callable, Dict, List, Optional


class TaskScheduler:
    """任务调度器"""
    
    def __init__(self):
        self._tasks = {}  # {task_id: Task}
        self._running = False
        self._thread = None
        self._lock = threading.Lock()
        
    def add_task(
        self,
        task_id: str,
        func: Callable,
        interval_seconds: int = 3600,
        start_immediately: bool = False,
        args: tuple = (),
        kwargs: dict = None
    ):
        """添加定时任务
        
        :param task_id: 任务ID
        :param func: 要执行的函数
        :param interval_seconds: 执行间隔（秒）
        :param start_immediately: 是否立即执行一次
        :param args: 函数参数
        :param kwargs: 函数关键字参数
        """
        with self._lock:
            self._tasks[task_id] = {
                'func': func,
                'interval': interval_seconds,
                'last_run': None,
                'args': args,
                'kwargs': kwargs or {},
                'enabled': True
            }
            
            if start_immediately:
                self._execute_task(task_id)
    
    def remove_task(self, task_id: str):
        """移除任务"""
        with self._lock:
            if task_id in self._tasks:
                del self._tasks[task_id]
    
    def disable_task(self, task_id: str):
        """禁用任务"""
        with self._lock:
            if task_id in self._tasks:
                self._tasks[task_id]['enabled'] = False
    
    def enable_task(self, task_id: str):
        """启用任务"""
        with self._lock:
            if task_id in self._tasks:
                self._tasks[task_id]['enabled'] = True
    
    def _execute_task(self, task_id: str):
        """执行任务"""
        try:
            task = self._tasks.get(task_id)
            if task and task['enabled']:
                task['func'](*task['args'], **task['kwargs'])
                task['last_run'] = datetime.now()
        except Exception as e:
            print(f"[ERROR] 任务 {task_id} 执行失败: {e}")
    
    def start(self):
        """启动调度器"""
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
    
    def stop(self):
        """停止调度器"""
        self._running = False
        if self._thread:
            self._thread.join()
    
    def _run(self):
        """调度循环"""
        while self._running:
            now = datetime.now()
            
            with self._lock:
                for task_id, task in self._tasks.items():
                    if not task['enabled']:
                        continue
                    
                    # 检查是否需要执行
                    if task['last_run'] is None:
                        # 首次执行
                        threading.Thread(
                            target=self._execute_task,
                            args=(task_id,),
                            daemon=True
                        ).start()
                    else:
                        elapsed = (now - task['last_run']).total_seconds()
                        if elapsed >= task['interval']:
                            threading.Thread(
                                target=self._execute_task,
                                args=(task_id,),
                                daemon=True
                            ).start()
            
            time.sleep(1)  # 每秒检查一次
    
    def get_tasks(self) -> List[Dict]:
        """获取所有任务状态"""
        with self._lock:
            result = []
            for task_id, task in self._tasks.items():
                result.append({
                    'task_id': task_id,
                    'enabled': task['enabled'],
                    'interval_seconds': task['interval'],
                    'last_run': task['last_run'].isoformat() if task['last_run'] else None
                })
            return result


class AutomationManager:
    """自动化管理器"""
    
    def __init__(self, coordinator):
        self._coordinator = coordinator
        self._scheduler = TaskScheduler()
        self._config = self._load_config()
        self._setup_default_tasks()
    
    def _load_config(self) -> Dict:
        """加载自动化配置"""
        config_path = os.path.join(
            os.path.dirname(__file__),
            '..',
            '..',
            'automation_config.json'
        )
        
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return {}
        
        # 默认配置
        return {
            'auto_upload_enabled': False,
            'auto_upload_interval_hours': 24,
            'auto_summary_enabled': False,
            'auto_summary_interval_hours': 6,
            'auto_backup_enabled': True,
            'auto_backup_interval_hours': 12
        }
    
    def _save_config(self):
        """保存自动化配置"""
        config_path = os.path.join(
            os.path.dirname(__file__),
            '..',
            '..',
            'automation_config.json'
        )
        
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(self._config, f, ensure_ascii=False, indent=2)
    
    def _setup_default_tasks(self):
        """设置默认任务"""
        # 自动上传任务
        if self._config.get('auto_upload_enabled'):
            interval = self._config.get('auto_upload_interval_hours', 24) * 3600
            self._scheduler.add_task(
                'auto_upload',
                self._auto_upload_task,
                interval_seconds=interval,
                start_immediately=False
            )
        
        # 自动总结任务
        if self._config.get('auto_summary_enabled'):
            interval = self._config.get('auto_summary_interval_hours', 6) * 3600
            self._scheduler.add_task(
                'auto_summary',
                self._auto_summary_task,
                interval_seconds=interval,
                start_immediately=False
            )
        
        # 自动备份任务（默认启用）
        if self._config.get('auto_backup_enabled'):
            interval = self._config.get('auto_backup_interval_hours', 12) * 3600
            self._scheduler.add_task(
                'auto_backup',
                self._auto_backup_task,
                interval_seconds=interval,
                start_immediately=False
            )
        
        # 自动清理任务（默认启用，每日执行）
        if self._config.get('auto_cleanup_enabled', True):
            interval = self._config.get('auto_cleanup_interval_hours', 24) * 3600
            self._scheduler.add_task(
                'auto_cleanup',
                self._auto_cleanup_task,
                interval_seconds=interval,
                start_immediately=False
            )
    
    def _auto_upload_task(self):
        """自动上传任务"""
        print(f"[AUTO] 执行自动上传任务 - {datetime.now()}")
        try:
            # 调用上传功能
            from ui.chat_window import ChatWindow
            # 这里需要通过 coordinator 触发上传
            if hasattr(self._coordinator, 'trigger_upload'):
                self._coordinator.trigger_upload()
            else:
                print("[WARN] 无法执行自动上传：coordinator 没有 trigger_upload 方法")
        except Exception as e:
            print(f"[ERROR] 自动上传任务失败: {e}")
    
    def _auto_summary_task(self):
        """自动总结任务"""
        print(f"[AUTO] 执行自动总结任务 - {datetime.now()}")
        try:
            if hasattr(self._coordinator, 'get_self_changes'):
                changes = self._coordinator.get_self_changes()
                summary = changes.get('summary', '无变化')
                print(f"[AUTO] 系统变化总结: {summary}")
                
                # 保存总结到归档层
                if hasattr(self._coordinator, '_archive_layer'):
                    report = {
                        'timestamp': datetime.now().isoformat(),
                        'type': 'auto_summary',
                        'content': summary,
                        'changes': changes
                    }
                    self._coordinator._archive_layer.store('auto_reports', report)
        except Exception as e:
            print(f"[ERROR] 自动总结任务失败: {e}")
    
    def _auto_backup_task(self):
        """自动备份任务"""
        print(f"[AUTO] 执行自动备份任务 - {datetime.now()}")
        try:
            if hasattr(self._coordinator, '_archive_layer'):
                self._coordinator._archive_layer.create_backup()
                print("[AUTO] 备份完成")
        except Exception as e:
            print(f"[ERROR] 自动备份任务失败: {e}")
    
    def _auto_cleanup_task(self):
        """自动清理任务 - 清理过期日志和临时文件"""
        print(f"[AUTO] 执行自动清理任务 - {datetime.now()}")
        try:
            import os
            import shutil
            from datetime import timedelta
            
            # 清理规则：保留最近7天的文件
            retention_days = 7
            cutoff_time = datetime.now() - timedelta(days=retention_days)
            
            # 清理归档层旧备份
            if hasattr(self._coordinator, '_archive_layer'):
                archive_dir = self._coordinator._archive_layer.archive_dir
                backups_dir = os.path.join(archive_dir, 'backups')
                
                if os.path.exists(backups_dir):
                    deleted_count = 0
                    for item in os.listdir(backups_dir):
                        item_path = os.path.join(backups_dir, item)
                        if os.path.isdir(item_path):
                            try:
                                # 从文件夹名提取日期时间
                                # 格式: backup_YYYYMMDD_HHMMSS
                                if item.startswith('backup_'):
                                    date_str = item[7:]  # 移除 "backup_"
                                    item_time = datetime.strptime(date_str, '%Y%m%d_%H%M%S')
                                    if item_time < cutoff_time:
                                        shutil.rmtree(item_path)
                                        deleted_count += 1
                            except Exception:
                                pass
                    
                    if deleted_count > 0:
                        print(f"[AUTO] 清理了 {deleted_count} 个过期备份")
            
            print("[AUTO] 清理完成")
        except Exception as e:
            print(f"[ERROR] 自动清理任务失败: {e}")
    
    def start(self):
        """启动自动化管理器"""
        print("[INFO] 启动自动化管理器...")
        self._scheduler.start()
    
    def stop(self):
        """停止自动化管理器"""
        print("[INFO] 停止自动化管理器...")
        self._scheduler.stop()
    
    def enable_auto_upload(self, interval_hours: int = 24):
        """启用自动上传"""
        self._config['auto_upload_enabled'] = True
        self._config['auto_upload_interval_hours'] = interval_hours
        self._save_config()
        
        # 添加或更新任务
        self._scheduler.add_task(
            'auto_upload',
            self._auto_upload_task,
            interval_seconds=interval_hours * 3600,
            start_immediately=False
        )
        print(f"[INFO] 自动上传已启用，间隔: {interval_hours} 小时")
    
    def disable_auto_upload(self):
        """禁用自动上传"""
        self._config['auto_upload_enabled'] = False
        self._save_config()
        self._scheduler.remove_task('auto_upload')
        print("[INFO] 自动上传已禁用")
    
    def enable_auto_summary(self, interval_hours: int = 6):
        """启用自动总结"""
        self._config['auto_summary_enabled'] = True
        self._config['auto_summary_interval_hours'] = interval_hours
        self._save_config()
        
        self._scheduler.add_task(
            'auto_summary',
            self._auto_summary_task,
            interval_seconds=interval_hours * 3600,
            start_immediately=False
        )
        print(f"[INFO] 自动总结已启用，间隔: {interval_hours} 小时")
    
    def disable_auto_summary(self):
        """禁用自动总结"""
        self._config['auto_summary_enabled'] = False
        self._save_config()
        self._scheduler.remove_task('auto_summary')
        print("[INFO] 自动总结已禁用")
    
    def enable_auto_cleanup(self, interval_hours: int = 24):
        """启用自动清理"""
        self._config['auto_cleanup_enabled'] = True
        self._config['auto_cleanup_interval_hours'] = interval_hours
        self._save_config()
        
        self._scheduler.add_task(
            'auto_cleanup',
            self._auto_cleanup_task,
            interval_seconds=interval_hours * 3600,
            start_immediately=False
        )
        print(f"[INFO] 自动清理已启用，间隔: {interval_hours} 小时")
    
    def disable_auto_cleanup(self):
        """禁用自动清理"""
        self._config['auto_cleanup_enabled'] = False
        self._save_config()
        self._scheduler.remove_task('auto_cleanup')
        print("[INFO] 自动清理已禁用")
    
    def get_status(self) -> Dict:
        """获取自动化状态"""
        return {
            'config': self._config,
            'tasks': self._scheduler.get_tasks(),
            'running': True  # 简化处理
        }
    
    def list_tasks(self) -> List[Dict]:
        """列出所有任务"""
        return self._scheduler.get_tasks()
    
    def execute_task(self, task_id: str):
        """立即执行指定任务"""
        self._scheduler._execute_task(task_id)
        print(f"[INFO] 任务 {task_id} 已执行")
