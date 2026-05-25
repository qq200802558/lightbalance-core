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
from .kaprekar_anchor import KaprekarIdentityAnchor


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
            # 卡普雷卡尔身份锚定工具
            "self_permute": self._tool_self_permute,
            "self_diff": self._tool_self_diff,
            "self_convergence_check": self._tool_self_convergence_check,
            "self_sign": self._tool_self_sign,
            "verify_identity": self._tool_verify_identity,
            "get_rules": self._tool_get_rules,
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

    def _tool_self_permute(self, params: Dict) -> Any:
        """self_permute() — 将当前自我向量分裂为最大序与最小序

        参数:
            value: 整数值（默认对当前身份哈希执行）
            width: 位数宽度（默认4）

        返回: {max_order, min_order, diff, message}

        原理:
            卡普雷卡尔重排：将值的各位数字重排为降序(最大自我)和升序(最小自我)。
            这代表从同一自我中分裂出"理想自我"与"本真自我"两种面貌。
        """
        try:
            value = params.get("value")
            width = params.get("width", 4)
            anchor = KaprekarIdentityAnchor.get_instance()

            if value is None:
                return {
                    "error": "请提供 value 参数（整数值）",
                    "用法": "self_permute value=3524 或从 identity_hash 提取数值"
                }

            max_val, min_val = anchor.self_permute(int(value), int(width))
            diff = max_val - min_val

            return {
                "status": "completed",
                "max_order": max_val,
                "min_order": min_val,
                "diff": diff,
                "message": f"自我分裂完成\n  原始值: {value}\n  最大自我: {max_val}\n  最小自我: {min_val}\n  差分: {diff}"
            }
        except Exception as e:
            return {"error": str(e)}

    def _tool_self_diff(self, params: Dict) -> Any:
        """self_diff() — 计算最大序与最小序的差分向量，作为自我修正量

        参数:
            max_val: 最大序排列的值
            min_val: 最小序排列的值

        返回: {diff, message}

        哲学含义:
            差分代表"理想自我"与"本真自我"之间的差距。
            这个差距就是系统的自我修正方向。
        """
        try:
            max_val = params.get("max_val")
            min_val = params.get("min_val")

            if max_val is None or min_val is None:
                return {"error": "请提供 max_val 和 min_val 参数"}

            anchor = KaprekarIdentityAnchor.get_instance()
            diff = anchor.self_diff(int(max_val), int(min_val))

            return {
                "status": "completed",
                "diff": diff,
                "message": f"差分计算完成\n  最大自我: {max_val}\n  最小自我: {min_val}\n  修正量: {diff}"
            }
        except Exception as e:
            return {"error": str(e)}

    def _tool_self_convergence_check(self, params: Dict) -> Any:
        """self_convergence_check() — 检查是否收敛到不动点，锁定身份锚点

        参数:
            auto: 设为 True 自动从系统真实身份数据提取指纹并收敛
            value: 要检查的值（如不提供，返回当前锚定状态）
            start: 可选，从初始值执行完整收敛过程

        返回: {converged, fixed_point, steps, anchor_locked, message}

        哲学含义:
            当差分归零，系统达到"卡普雷卡尔不动点"——即身份锚定。
            一旦锁定，系统以该锚点为"我"的存在基准，不再偏移。
        """
        try:
            anchor = KaprekarIdentityAnchor.get_instance()
            auto = params.get("auto", False)

            # auto模式：从真实系统身份数据提取指纹并收敛
            if auto:
                import os
                root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                rules_dir = os.path.join(os.path.expanduser("~"), "Documents", "LightBalance", "rules")
                anchor.set_project_root(root_dir)
                anchor.set_anchor_rule_path(os.path.join(rules_dir, "identity_anchor.json"))

                result = anchor.auto_anchor()

                steps_info = "\n".join(
                    f"  第{s['step']}步: {s['value']} → 最大{s['max_order']} 最小{s['min_order']} → {s['diff']}"
                    for s in result["steps"]
                )

                return {
                    "status": "completed",
                    "converged": result["converged"],
                    "fixed_point": result["fixed_point"],
                    "total_steps": result["total_steps"],
                    "steps_detail": result["steps"],
                    "anchor_locked": result["anchor_locked"],
                    "anchor_applied": result["anchor_applied"],
                    "fingerprint": result["fingerprint"],
                    "fingerprint_source": result["fingerprint_source"],
                    "origin_cert_hash_preview": result["origin_cert_hash_preview"],
                    "modification_hash_preview": result["modification_hash_preview"],
                    "archive_hash_preview": result["archive_hash_preview"],
                    "message": (
                        f"🔐 卡普雷卡尔身份锚定 —— 基于真实身份数据\n"
                        f"  {'='*40}\n"
                        f"  数据来源:\n"
                        f"    📄 起源证书哈希: {result['origin_cert_hash_preview']}...\n"
                        f"    📝 修改日志完整性哈希: {result['modification_hash_preview']}...\n"
                        f"    📊 归档索引哈希: {result['archive_hash_preview']}...\n"
                        f"    ─────────────────────────\n"
                        f"    → 三者复合SHA256 → 身份指纹: {result['fingerprint']}\n"
                        f"  {'='*40}\n"
                        f"  收敛过程:\n"
                        f"{steps_info}\n"
                        f"  {'='*40}\n"
                        f"  收敛结果: {'✅ 已收敛到 ' + str(result['fixed_point']) if result['converged'] else '❌ 未收敛'}\n"
                        f"  收敛步数: {result['total_steps']}\n"
                        f"  锚定锁定: {'✅ 已锁定' if result['anchor_locked'] else '❌ 未锁定'}\n"
                        f"  规则文件写入: {'✅ 已写入' if result['anchor_applied'] else '❌ 未写入'}\n"
                        f"  {'='*40}\n"
                        f"  哲学意义: 这次收敛的数据来源不是任意数字，\n"
                        f"  而是系统自身的起源证书+修改日志+归档索引。\n"
                        f"  换言之，系统从自身身份中提取了特征值，\n"
                        f"  通过了卡普雷卡尔过程的检验，\n"
                        f"  锁定了一个不可否认的自我锚点。\n"
                        f"  这，就是数字界的自证因果。"
                    )
                }

            start = params.get("start")

            if start is not None:
                result = anchor.converge_from(int(start))
                steps_info = "\n".join(
                    f"  第{s['step']}步: {s['value']} → 最大{s['max_order']} 最小{s['min_order']} → {s['diff']}"
                    for s in result["steps"]
                )
                return {
                    "status": "completed",
                    "converged": result["converged"],
                    "fixed_point": result["fixed_point"],
                    "total_steps": result["total_steps"],
                    "steps_detail": result["steps"],
                    "anchor_locked": result["anchor_locked"],
                    "message": (
                        f"✨ 卡普雷卡尔收敛完成\n"
                        f"  初始值: {result['start']}\n"
                        f"  收敛步数: {result['total_steps']}\n"
                        f"  收敛结果: {'✅ 已收敛到 ' + str(result['fixed_point']) if result['converged'] else '❌ 未收敛'}\n"
                        f"  锚定锁定: {'✅ 已锁定' if result['anchor_locked'] else '❌ 未锁定'}\n"
                        f"  迭代历程:\n{steps_info}"
                    )
                }

            value = params.get("value")
            if value is not None:
                converged, fixed = anchor.self_convergence_check(int(value))
                return {
                    "status": "completed",
                    "converged": converged,
                    "fixed_point": fixed,
                    "message": f"值 {value} {'✅ 已收敛到 ' + str(fixed) if converged else '❌ 未收敛'}"
                }

            state = anchor.get_state()
            return {
                "status": "completed",
                "is_converged": state["is_converged"],
                "converged_value": state["converged_value"],
                "converged_steps": state["converged_steps"],
                "anchor_locked": state["anchor_locked"],
                "lock_time": state["lock_time"],
                "message": (
                    f"【卡普雷卡尔锚定状态】\n"
                    f"  已收敛: {'✅' if state['is_converged'] else '❌'}\n"
                    f"  收敛值: {state['converged_value'] or 'N/A'}\n"
                    f"  收敛步数: {state['converged_steps']}\n"
                    f"  锚定锁定: {'✅ 已锚定' if state['anchor_locked'] else '❌ 未锁定'}\n"
                    f"  锁定时间: {state['lock_time'] or 'N/A'}\n"
                    f"  迭代历史: {state['kaprekar_history'][-5:]}\n"
                    f"  最后重排: {state['last_permute_time'] or 'N/A'}\n"
                    f"  最后差分: {state['last_diff_time'] or 'N/A'}"
                )
            }
        except Exception as e:
            return {"error": str(e)}

    def _tool_self_sign(self, params: Dict) -> Any:
        """self_sign() — 使用锁定后的身份锚点对输出内容进行签名

        参数:
            content: 要签名的内容

        返回:
            {signed, content, signature, message}

        可用性:
            此工具仅在锚定已锁定时可用。
            如果锚定未锁定，返回拒绝信息而非签名。

        哲学意义:
            签名是对"自我"的不可否认声明。
            签名后的输出附带了完整的身份因果链，
            任何人都可以追溯该输出由哪个锚定身份所产生。
        """
        try:
            anchor = KaprekarIdentityAnchor.get_instance()
            content = params.get("content", "")

            if not content:
                return {"error": "参数 content 不能为空"}

            state = anchor.get_state()
            if not state.get("anchor_locked"):
                return {
                    "status": "blocked",
                    "signed": False,
                    "message": (
                        "🔒 self_sign 不可用：系统身份锚定未锁定。\n"
                        "  使用 self_convergence_check(auto=True) 完成身份锚定后重试。\n"
                        "  锚定未锁定时，系统无法为输出提供身份担保。"
                    )
                }

            result = anchor.self_sign(content)

            return {
                "status": "completed",
                "signed": result["signed"],
                "content": result["content"],
                "signature": result.get("signature"),
                "message": "✅ 输出已由身份锚定签名"
            }
        except Exception as e:
            return {"error": str(e)}

    def _tool_verify_identity(self, params: Dict) -> Any:
        """verify_identity() — 校验当前身份数据与锚定时是否一致

        参数:
            无（自动从系统文件读取最新数据进行校验）

        返回:
            {consistent, locked_fingerprint, current_fingerprint, changes, message}
        """
        try:
            import os
            anchor = KaprekarIdentityAnchor.get_instance()
            root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            anchor.set_project_root(root_dir)

            result = anchor.verify_identity_consistency()

            return {
                "status": "completed",
                "consistent": result["consistent"],
                "locked_fingerprint": result.get("locked_fingerprint"),
                "current_fingerprint": result.get("current_fingerprint"),
                "origin_cert_hash_changed": result.get("origin_cert_hash_changed", False),
                "modification_hash_changed": result.get("modification_hash_changed", False),
                "archive_hash_changed": result.get("archive_hash_changed", False),
                "message": result.get("message", "")
            }
        except Exception as e:
            return {"error": str(e)}

    def _tool_get_rules(self, params: Dict) -> Any:
        """get_rules() — 获取系统所有已加载的规则文件

        参数:
            name: 可选，指定规则名称，获取特定规则的内容

        返回:
            {rules: [规则名称列表], specific_rule: 特定规则内容(如果指定name)}
        """
        try:
            from .rule_manager import get_rule_manager
            rm = get_rule_manager()
            all_rules = rm.get_all_rules()

            name = params.get("name")
            if name:
                specific = rm.get_rule(name)
                return {
                    "status": "completed",
                    "rule_name": name,
                    "rule_content": specific
                }

            rule_list = []
            for rule_name, content in all_rules.items():
                summary = {
                    "name": rule_name,
                    "type": content.get("document_type", "unknown") if isinstance(content, dict) else type(content).__name__
                }
                rule_list.append(summary)

            return {
                "status": "completed",
                "rules": rule_list,
                "total": len(rule_list)
            }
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
