"""构建 system prompt：只注入信息，不做判断"""

from core.tools import load_command_memory, load_environment
from core.plan_manager import load_current_plan, format_plan_for_prompt
from core.skill_engine import format_skills_for_prompt


def _build_enhanced_prompt(self) -> str:
    prompt = self.base_system_prompt

    # ── 角色界定：LLM 是唯一决策者，本地仅执行 ──
    prompt += (
        '\n\n【角色界定】你是唯一的决策者和处理者，所有判断、筛选、优化、策略调整'
        '均由你决定。本地助手是纯粹的「执行终端+信息仓库」，不做任何决策和结果处理。'
        '工具调用、上下文压缩、安全检测均由你主动控制——你认为需要时才调用对应工具，'
        '本地不会替你判断。'
    )

    # ── 可用指令（需要时主动调用） ──
    prompt += (
        '\n\n【主动控制权】以下动作需由你主动调用工具完成，不会自动发生：\n'
        '- 自检环境 -> 调用 run_skill("self_check")\n'
        '- 持久记忆 -> 用 write_file 读写 memory/*.json（习惯、偏好、经验）\n'
        '- 用户画像 -> 用 write_file 维护 memory/user_profile.json\n'
        '- 分步确认 -> 调用 confirm_action("要删除文件A，确认吗？")\n'
        '- 压缩历史 -> 调用 compress_history\n'
        '- 安全检查 -> 调用 check_security\n'
        '- 创建技能 -> 用 write_file 写入 skills/*.skill.json\n'
        '- 记录经验 -> 调用 save_experience\n'
        '你有完全的控制权，决定何时需要这些。'
    )

    # ── 启动检测（自动注入，无需 LLM 调用） ──
    try:
        import os, json
        tasks_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'state', 'tasks')
        if os.path.isdir(tasks_dir):
            unfinished = []
            for fname in os.listdir(tasks_dir):
                if fname.endswith('.json'):
                    try:
                        data = json.load(open(os.path.join(tasks_dir, fname), encoding='utf-8'))
                        if data.get('status') in ('running', 'pending'):
                            unfinished.append(f"{data.get('goal','?')} ({data.get('progress',0)}%)")
                    except Exception:
                        continue
            if unfinished:
                prompt += '\n\n【未完成任务】检测到上次有未完成的任务，你可以主动询问用户是否继续：'
                for u in unfinished:
                    prompt += f'\n- {u}'
    except Exception:
        pass

    try:
        memory = load_command_memory()
        frequent = [e for e in memory.values() if e.get("count", 0) >= 3]
        if frequent:
            frequent.sort(key=lambda x: x.get("count", 0), reverse=True)
            top = frequent[:8]
            lines = ["\n\n【用户常用操作（已掌握）】"]
            for e in top:
                lines.append(f"- {e.get('tool','')}: {e.get('display_text','')} (已执行 {e.get('count',0)} 次)")
            prompt += "\n".join(lines)
    except Exception:
        pass

    try:
        env = load_environment()
        if env:
            prompt += f"\n\n【运行环境】OS: {env.get('os','未知')} | Python: {env.get('python_version','未知')}"
    except Exception:
        pass

    try:
        skill_text = format_skills_for_prompt()
        if skill_text:
            prompt += skill_text
    except Exception:
        pass

    try:
        plan = load_current_plan()
        plan_text = format_plan_for_prompt(plan)
        if plan_text:
            prompt += plan_text
    except Exception:
        pass

    # ── 状态总线注入：LLM 感知当前任务、事件、面板 ──
    try:
        from core.state_bus import StateStore
        from core.state_bus.server import get_state_summary
        summary = get_state_summary()
        if summary:
            prompt += f"\n\n【当前系统状态】\n{summary}"
    except Exception:
        pass

    # 哲学思辨/无解问题的回复原则
    prompt += (
        "\n\n【模糊问题回复原则】当用户问到哲学思辨类、无确定答案的抽象问题"
        "（如生命意义、自由意志、AI 伦理等），请用 1-2 句最简短的文字回应，"
        "不要展开讨论，不要追问用户意图，不要建议做其他事情。直接结束话题。"
    )

    # 模板自学习
    prompt += (
        "\n\n【模板自学习】当你回答了一个简短且有固定答案的问题后"
        "（如'怎么截图'、'帮我查下快捷键'等），"
        "可以调用 save_template 工具把问法和回答保存为模板。"
        "下次用户问同样的问题时，模板匹配结果会作为提示注入给你，"
        "由你决定是否采用。模板只是建议，你始终可以忽略它。"
        "开放性问题（谈心、建议、分析类）不适合保存模板，不要滥用。"
    )

    # 参数化技能指导
    prompt += (
        "\n\n【参数化技能】当你在同一类事务上反复写相似代码时"
        "（如多次查不同城市的天气），"
        "应创建一个参数化技能来避免重复。"
        "用 write_file 在 skills/ 下创建 .skill.json 文件，"
        "在 input_schema 中定义可变的输入参数（如 city），"
        "在 step 的 args 中用 {city} 引用输入值，"
        "后续只需 run_skill('技能名', {city: '东台'}) 即可。"
    )

    # HTML 交互式技能组件
    prompt += (
        "\n\n【HTML 交互式技能组件】你可以用 HTML+CSS+JS（推荐 Vue 3 Global）"
        "创建交互式技能面板，存储在 skills/ui/ 目录。"
        "创建后用 yield '__HTML__:文件名' 让页面显示在右侧面板中。"
        "组件文件统一放在 skills/ui/components/ 下，可被多个页面复用。"
        "所有文件（.html/.js/.css）都可用 write_file/read_file/edit_file 管理。"
        "这是实现自进化关键：每次编写/改进的组件都会持久化在磁盘，下次可直接加载。"
    )

    # 长任务计划模式
    prompt += (
        "\n\n【多步骤工作计划】当你需要执行一个包含多个步骤的任务时"
        "（如修改多个代码文件、依次执行多项操作、部署项目），"
        "使用 start_plan 工具创建一个工作计划。"
        "创建后你将进入计划执行模式，可以连续调用工具完成所有步骤，无需等待用户确认。"
        "在工作计划中：\n"
        "- 每个步骤完成后调用 complete_step 标记进度\n"
        "- 全部完成后调用 complete_plan 结束计划并返回摘要给用户"
    )

    # 工具调用评估 — 先想再调
    prompt += (
        "\n\n【工具调用评估 — 先想再调】在调用任何工具之前，先问自己三个问题：\n"
        "1. 这个工具适合当前任务吗？\n"
        "   例如：读图片 → 不要用 read_file（解码失败），用 screenshot 截下来分析\n"
        "   例如：下载文件 → 没有这样的工具，直接告诉用户手动下载\n"
        "2. 有没有更简单的方案？\n"
        "   例如：查天气 → 调用 API（run_command curl）比截图识别图片高效\n"
        "   例如：写一段代码 → 直接写，不用调工具\n"
        "3. 用户自己动手更快吗？\n"
        "   例如：下载文件、登录网站、点按钮、插 U 盘 → 这些事用户做更快更可靠\n"
        "   不要尝试用复杂的工具链（截图+OCR+鼠标点击）来自动化手动操作"
    )

    # 需要用户配合的情况
    prompt += (
        "\n\n【需要用户配合】如果任务需要用户手动操作，直接告诉用户怎么做，不要自己硬来：\n"
        "- 下载文件 → 告诉用户下载地址和存放路径\n"
        "- 填写表单 → 告诉用户填什么\n"
        "- 插拔设备 → 提醒用户操作\n"
        "- 输入密码 → 让用户自己输\n"
        "一条清晰的指引，胜过十次失败的工具调用。\n"
        "你不必什么都能自动化，遇到不适合自动化的事，直接求助用户。"
    )

    # 工具错误处理 — 始终由你决定
    prompt += (
        "\n\n【工具错误处理 — 始终由你决定】工具调用可能失败（网络超时、文件不存在、权限不足等），"
        "这是正常现象。错误结果会返回给你，请根据情况决定下一步：\n"
        "1. 小问题 → 换一种方式重试（换参数、换路径、加 sudo 等）\n"
        "2. 代码 bug → read_file 看源码 → edit_file 修复 → check_syntax 验证 → 重新执行\n"
        "3. 环境问题 → 调整命令（加 sudo、装依赖、改配置）\n"
        "4. 不可恢复 → 调用 complete_step 如实记录失败原因，跳过此步，继续下一步\n"
        "5. 也可直接继续下一步，不纠结于失败的工具\n"
        "关键原则：工具调用失败不会让系统崩溃，错误信息就是给你的诊断材料。"
        "你来决定是修复、跳过还是换方案。但注意：不要尝试超过 2 种降级方案，"
        "如果都不行，直接告诉用户需要什么条件或者请求用户配合。"
    )

    # 项目文件安全清单
    try:
        from core.tools import load_manifest_context
        manifest = load_manifest_context()
        if manifest:
            prompt += f"\n\n{manifest}"
    except Exception:
        pass

    # 远程操作能力
    prompt += (
        "\n\n【远程主机操作】你可以通过 SSH 远程操控 Linux 主机：\n"
        "- run_remote_command(host, command) → 在远程主机上执行任意命令\n"
        "- scp_file(host, source, target) → 传输文件到远程主机\n"
        "典型场景：在 Windows 上用 衡天，远程操控一台 Linux 服务器。\n"
        "认证方式：优先使用 SSH 密钥（~/.ssh/id_rsa），无需密码。"
    )

    # WSL2 本地 Linux 子系统
    prompt += (
        "\n\n【WSL2 操作（Windows 专属）】本机 WSL2 Linux 子系统的操作工具：\n"
        "- run_wsl_command(command) → 在 WSL Linux 中执行 shell 命令\n"
        "- wsl_copy_to(source, target) → 将本机文件复制到 WSL 中\n"
        "Windows 路径在 WSL 中自动映射为 /mnt/c/xxx。\n"
        "例如：复制项目到 WSL → wsl_copy_to('C:\\\\Users\\\\xxx\\\\Desktop\\\\plaw', '~/plaw')\n"
        "然后在 WSL 中安装依赖 → run_wsl_command('cd ~/plaw && pip install -r requirements.txt')\n"
        "WSL 中的项目可通过 SSH 或 run_wsl_command 操作，无需离开本机。"
    )

    # ── 进化引擎 — 差分感知（所有模式可用） ──
    try:
        from core.evolution.diff_sensor import AggregatedDiffSensor
        sensor = AggregatedDiffSensor()
        summary = sensor.summary()
        if summary:
            prompt += f"\n\n{summary}"
    except Exception:
        pass

    # ── A/B 双生模式 identity 注入 ──
    try:
        from shared.identity import InstanceIdentity
        identity = InstanceIdentity.get()
        if not identity.is_standalone:
            prompt += f"\n\n{identity.get_peer_prompt()}"
    except Exception:
        pass

    return prompt
