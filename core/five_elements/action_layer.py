"""动作执行神经层 - 全域协调操作系统

职责：
1. 任务落地拆解
2. 全域资源调度
3. 全流程校验纠错
4. 异常兜底容错
5. 状态实时反馈
"""

from typing import Any, List, Dict, Optional, Callable
from datetime import datetime
from .data_structures import Task, ActionResult, Priority
from .llm_router import LLMRouter
from .prompt_builder import PromptBuilder, SystemRuntimeData


class ActionLayer:
    """动作执行神经层 - 意识体唯一行为落地中枢"""

    def __init__(self, llm_router: Optional[LLMRouter] = None, memory_system=None):
        self._llm_router = llm_router
        self._memory_system = memory_system
        self._coordinator = None
        self._tool_registry: Dict[str, Callable] = {}
        self._execution_history: List[ActionResult] = []
        self._active_tasks: Dict[str, Task] = {}
        self._register_builtin_tools()
        
        # Prompt 审查回调——每次调用 LLM 前触发，暴露实际发送的 messages
        self.on_prompt_built = None
        
        # 系统运行时数据——由 coordinator 注入
        self._system_data = SystemRuntimeData()

    def set_coordinator(self, coordinator):
        """注入 coordinator 引用（用于系统工具回调）"""
        self._coordinator = coordinator

    def _register_builtin_tools(self):
        """注册内置工具（操作类 + 系统类）"""
        self._tool_registry = {
            # 操作类工具
            "run_command": self._tool_run_command,
            "open_file": self._tool_open_file,
            "read_file": self._tool_read_file,
            "write_file": self._tool_write_file,
            "screenshot": self._tool_screenshot,
            "list_directory": self._tool_list_directory,
            "get_system_load": self._tool_get_system_load,
            "query_memory": self._tool_query_memory,
            "list_processes": self._tool_list_processes,
            "list_ports": self._tool_list_ports,
            # 系统类工具
            "self_check": self._tool_self_check,
            "get_system_status": self._tool_get_system_status,
            "generate_summary": self._tool_generate_summary,
            "get_archive_stats": self._tool_get_archive_stats,
            "git_log": self._tool_git_log,
        }

    def register_tool(self, name: str, handler: Callable):
        """注册工具处理器"""
        self._tool_registry[name] = handler

    def set_prompt_context(self, system_data: SystemRuntimeData):
        """由 coordinator 注入系统运行时数据"""
        self._system_data = system_data

    def unregister_tool(self, name: str) -> bool:
        """注销工具"""
        if name in self._tool_registry:
            del self._tool_registry[name]
            return True
        return False

    def execute_task(self, task: Task) -> ActionResult:
        """执行单个任务"""
        start_time = datetime.now()

        if task.status == "cancelled":
            return ActionResult(
                task_id=task.id,
                success=False,
                error="Task was cancelled"
            )

        task.status = "running"
        self._active_tasks[task.id] = task

        try:
            if task.requires_tool and task.tool_name:
                result = self._execute_tool(task)
            elif task.task_type == "dialogue":
                result = self._execute_dialogue(task)
            elif task.task_type == "anomaly_clarification":
                result = self._execute_dialogue(task)
            elif task.requires_heavy_reasoning:
                result = self._execute_llm_reasoning(task)
            else:
                result = self._execute_simple_task(task)

            execution_time = (datetime.now() - start_time).total_seconds()
            task.execution_time = execution_time

            action_result = ActionResult(
                task_id=task.id,
                success=True,
                result=result,
                execution_time=execution_time
            )

        except Exception as e:
            action_result = ActionResult(
                task_id=task.id,
                success=False,
                error=str(e),
                execution_time=(datetime.now() - start_time).total_seconds()
            )

        finally:
            task.status = "completed" if action_result.success else "failed"
            if task.id in self._active_tasks:
                del self._active_tasks[task.id]
            self._execution_history.append(action_result)

        return action_result

    def _execute_tool(self, task: Task) -> Any:
        """执行工具调用"""
        tool_name = task.tool_name
        if tool_name not in self._tool_registry:
            return {"error": f"Tool {tool_name} not found"}

        tool_handler = self._tool_registry[tool_name]
        return tool_handler(task.tool_params)

    def _execute_llm_reasoning(self, task: Task) -> Any:
        """执行 LLM 重型推理"""
        if self._llm_router is None:
            return {"error": "LLM router not available"}

        original_content = task.metadata.get("original_content", task.description)

        # 获取历史上下文
        history_context = ""
        if self._memory_system:
            context = self._memory_system.get_context_for_prompt(max_loops=3)
            if context:
                history_context = context

        # 动态拼装提示词
        messages = PromptBuilder.build(
            system_data=self._system_data,
            user_input=original_content,
            history_context=history_context
        )

        # Prompt 审查——暴露实际发送的消息体
        if self.on_prompt_built:
            self.on_prompt_built(messages)

        result = self._llm_router.chat(messages)
        
        # 处理错误情况
        if "error" in result:
            error_msg = result.get("message", result["error"])
            return {"error": error_msg}

        # 处理正常返回
        try:
            # 处理字典格式的返回
            if isinstance(result, dict):
                choices = result.get("choices", [])
                if choices:
                    message = choices[0].get("message", {})
                    if isinstance(message, dict):
                        return message.get("content", str(result))
                    else:
                        return getattr(message, "content", str(result))
                return str(result)
            # 处理对象格式的返回
            return result.choices[0].message.content
        except (KeyError, IndexError, AttributeError):
            return str(result)

    def _execute_simple_task(self, task: Task) -> Any:
        """执行简单任务"""
        return {"status": "completed", "description": task.description}

    def _execute_dialogue(self, task: Task) -> Any:
        """执行对话任务"""
        if self._llm_router is None:
            return {"error": "LLM router not available"}

        original_content = task.metadata.get("original_content", task.description)

        # 获取历史上下文
        history_context = ""
        if self._memory_system:
            context = self._memory_system.get_context_for_prompt(max_loops=3)
            if context:
                history_context = context

        # 判断是否走工具执行
        is_tool = task.requires_tool and task.tool_name in self._tool_registry and task.tool_name not in ["run_command"]

        # 动态拼装提示词
        messages = PromptBuilder.build(
            system_data=self._system_data,
            user_input=original_content,
            history_context=history_context,
            is_tool_execution=is_tool
        )

        # Prompt 审查——暴露实际发送的消息体
        if self.on_prompt_built:
            self.on_prompt_built(messages)

        result = self._llm_router.chat(messages)
        
        # 处理错误情况
        if "error" in result:
            error_msg = result.get("message", result["error"])
            return {"error": error_msg}

        # 处理正常返回
        try:
            # 处理字典格式的返回
            if isinstance(result, dict):
                choices = result.get("choices", [])
                if choices:
                    message = choices[0].get("message", {})
                    if isinstance(message, dict):
                        return message.get("content", str(result))
                    else:
                        return getattr(message, "content", str(result))
                return str(result)
            # 处理对象格式的返回
            return result.choices[0].message.content
        except (KeyError, IndexError, AttributeError):
            return str(result)

    def _tool_run_command(self, params: Dict) -> Any:
        """运行命令工具"""
        command = params.get("command", "")
        if not command:
            return {"error": "No command provided"}

        try:
            import subprocess
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30
            )
            return {
                "stdout": result.stdout,
                "stderr": result.stderr,
                "returncode": result.returncode
            }
        except Exception as e:
            return {"error": str(e)}

    def _tool_open_file(self, params: Dict) -> Any:
        """打开文件工具"""
        path = params.get("path", "")
        if not path:
            return {"error": "No path provided"}

        try:
            import os
            import subprocess
            if os.path.isfile(path):
                subprocess.Popen(["start", path], shell=True)
            elif os.path.isdir(path):
                subprocess.Popen(["explorer", path])
            return {"status": "opened", "path": path}
        except Exception as e:
            return {"error": str(e)}

    def _tool_read_file(self, params: Dict) -> Any:
        """读取文件工具"""
        path = params.get("path", "")
        if not path:
            return {"error": "No path provided"}

        try:
            encoding = params.get("encoding", "utf-8")
            with open(path, "r", encoding=encoding) as f:
                content = f.read()
            return {"content": content, "path": path}
        except Exception as e:
            return {"error": str(e)}

    def _tool_write_file(self, params: Dict) -> Any:
        """写入文件工具"""
        path = params.get("path", "")
        content = params.get("content", "")
        if not path:
            return {"error": "No path provided"}

        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            return {"status": "written", "path": path}
        except Exception as e:
            return {"error": str(e)}

    def _tool_screenshot(self, params: Dict) -> Any:
        """截图工具"""
        try:
            import subprocess
            import os
            from datetime import datetime

            screenshot_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "screenshots")
            os.makedirs(screenshot_dir, exist_ok=True)

            filename = f"screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            filepath = os.path.join(screenshot_dir, filename)

            result = subprocess.run(
                ["powershell", "-Command", f"Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.Screen]::PrimaryScreen | Select-Object -ExpandProperty Bounds | ForEach-Object {{ Start-Process -FilePath 'mspaint' -ArgumentList '/p' -PassThru }}; Start-Sleep -Milliseconds 500"],
                capture_output=True
            )

            return {"filepath": filepath, "status": "screenshot saved"}
        except Exception as e:
            return {"error": str(e)}

    def _tool_list_directory(self, params: Dict) -> Any:
        """列出目录工具"""
        path = params.get("path", ".")
        if not path:
            path = "."

        try:
            import os
            items = os.listdir(path)
            return {"items": items, "path": path, "count": len(items)}
        except Exception as e:
            return {"error": str(e)}

    def _tool_get_system_load(self, params: Dict) -> Any:
        """获取系统负载工具"""
        try:
            import psutil
            return {
                "cpu_percent": psutil.cpu_percent(interval=0.1),
                "memory_percent": psutil.virtual_memory().percent,
                "disk_percent": psutil.disk_usage('/').percent
            }
        except ImportError:
            return {"error": "psutil not available"}
        except Exception as e:
            return {"error": str(e)}

    def _tool_query_memory(self, params: Dict) -> Any:
        """查询记忆工具"""
        query = params.get("query", "")
        limit = params.get("limit", 10)

        try:
            memory_file = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                "memory", "commands.json"
            )
            if not os.path.exists(memory_file):
                return {"results": [], "query": query}

            import json
            with open(memory_file, "r", encoding="utf-8") as f:
                memories = json.load(f)

            if not query:
                return {"results": memories[:limit], "query": query}

            results = [m for m in memories if query.lower() in str(m).lower()]
            return {"results": results[:limit], "query": query}
        except Exception as e:
            return {"error": str(e)}

    def _tool_list_processes(self, params: Dict) -> Any:
        """列出进程工具"""
        filter_name = params.get("filter", "")
        top_n = params.get("top", 20)

        try:
            import psutil
            processes = []
            for proc in psutil.process_iter(['pid', 'name', 'memory_info']):
                try:
                    info = proc.info
                    if not filter_name or filter_name.lower() in info['name'].lower():
                        processes.append({
                            "pid": info['pid'],
                            "name": info['name'],
                            "memory_mb": info['memory_info'].rss / 1024 / 1024 if info['memory_info'] else 0
                        })
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            processes.sort(key=lambda x: x['memory_mb'], reverse=True)
            return {"processes": processes[:top_n], "count": len(processes)}
        except ImportError:
            return {"error": "psutil not available"}
        except Exception as e:
            return {"error": str(e)}

    def _tool_list_ports(self, params: Dict) -> Any:
        """列出端口工具"""
        port_filter = params.get("port", None)

        try:
            import psutil
            ports = []
            for conn in psutil.net_connections(kind='inet'):
                if conn.status == 'LISTEN':
                    local_port = conn.laddr.port
                    if port_filter is None or local_port == port_filter:
                        try:
                            proc = psutil.Process(conn.pid)
                            proc_name = proc.name()
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            proc_name = "unknown"

                        ports.append({
                            "port": local_port,
                            "pid": conn.pid,
                            "process": proc_name
                        })

            return {"ports": ports, "count": len(ports)}
        except ImportError:
            return {"error": "psutil not available"}
        except Exception as e:
            return {"error": str(e)}

    # ── 系统类工具（委托 coordinator 执行） ──

    def _tool_self_check(self, params: Dict) -> Any:
        """执行系统自检"""
        if not self._coordinator:
            return {"error": "coordinator not available"}
        try:
            report = self._coordinator.run_self_check()
            return {"status": "completed", "message": report}
        except Exception as e:
            return {"error": str(e)}

    def _tool_get_system_status(self, params: Dict) -> Any:
        """获取系统运行状态"""
        if not self._coordinator:
            return {"error": "coordinator not available"}
        try:
            s = self._coordinator.get_status()
            lines = ["【系统状态】"]
            lines.append(f"  LLM可用: {'✅' if s.get('llm_available') else '❌'}")
            lines.append(f"  当前提供商: {s.get('current_provider', '未知')}")
            lines.append(f"  运行状态: {'运行中' if s.get('running') else '停止'}")
            lines.append(f"  待处理任务: {s.get('pending_tasks', 0)}")
            lines.append(f"  输入缓存: {s.get('input_buffer_size', 0)}")
            archive = s.get('archive_stats', {})
            lines.append(f"  归档闭环数: {archive.get('total_loops', 0)}")
            return {"status": "completed", "message": "\n".join(lines)}
        except Exception as e:
            return {"error": str(e)}

    def _tool_generate_summary(self, params: Dict) -> Any:
        """生成系统变化总结"""
        if not self._coordinator:
            return {"error": "coordinator not available"}
        try:
            from .modification_tracker import ModificationTracker
            tracker = ModificationTracker()
            count = tracker._log.get('total_modifications', 0)
            mods = tracker._log.get('modifications', [])
            lines = [f"【系统变化总结】"]
            lines.append(f"  修改记录总数: {count}")
            if mods:
                lines.append(f"  最近修改:")
                for m in mods[-5:]:
                    lines.append(f"    - {m.get('id', '?')}: {m.get('description', '')[:60]}")
            return {"status": "completed", "message": "\n".join(lines)}
        except Exception as e:
            return {"error": str(e)}

    def _tool_git_log(self, params: Dict) -> Any:
        """查询 git 提交历史（只读）"""
        try:
            import subprocess
            project_dir = os.path.join(os.path.dirname(__file__), "..", "..")
            project_dir = os.path.normpath(project_dir)

            lines_count = params.get("lines", 15)
            result = subprocess.run(
                ["git", "-C", project_dir, "log", f"--oneline", f"-{lines_count}"],
                capture_output=True, text=True, timeout=15
            )
            if result.returncode != 0:
                return {"status": "completed", "message": "git 不可用或不是仓库"}

            commits = [line for line in result.stdout.strip().split("\n") if line.strip()]
            lines = ["【提交历史】"]
            for c in commits:
                lines.append(f"  {c}")
            return {"status": "completed", "message": "\n".join(lines)}
        except Exception as e:
            return {"error": str(e)}

    def _tool_get_archive_stats(self, params: Dict) -> Any:
        """获取归档统计"""
        if not self._coordinator:
            return {"error": "coordinator not available"}
        try:
            stats = self._coordinator.get_archive_statistics()
            lines = ["【归档统计】"]
            lines.append(f"  总闭环数: {stats.get('total_loops', 0)}")
            lines.append(f"  已完成: {stats.get('completed', 0)}")
            lines.append(f"  常用工具: {', '.join(stats.get('most_used_tools', [])) or '无'}")
            return {"status": "completed", "message": "\n".join(lines)}
        except Exception as e:
            return {"error": str(e)}

    def get_active_tasks(self) -> List[Task]:
        """获取活跃任务"""
        return list(self._active_tasks.values())

    def get_execution_history(self, limit: int = 100) -> List[ActionResult]:
        """获取执行历史"""
        return self._execution_history[-limit:]

    def clear_history(self):
        """清空执行历史"""
        self._execution_history.clear()

    def set_llm_router(self, router: LLMRouter):
        """设置 LLM 路由器"""
        self._llm_router = router


import os
