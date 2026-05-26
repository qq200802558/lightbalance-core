# Plaw 架构核心原则

> 版本 2.1 — AI 原生壳层，CLI 优先，界面无固定形式

## 一句话定义

**Plaw = 壳层程序，LLM = 大脑**

核心信条：**一切必须符合 AI 的工作特长**。不符合就废弃。

AI 的特长是什么？
- **处理文本流**：输入一行文本，输出一行文本
- **文件操作**：读写 JSON、HTML、Python 文件
- **结构化数据**：善用 JSON、schema、目录结构
- **管道/流**：`stdin → LLM → stdout`，最自然的 AI 交互方式

## PEV 循环 — 代码修改的黄金工作流

Plaw 的代码修改遵循 **Plan → Execute → Verify** 循环，这也是本项目的核心开发方法论：

```
Phase 1: Plan（理解 + 规划）
  ├─ 读上下文（read_file / search_content）
  ├─ 分析意图（结合对话历史 + 项目记忆）
  └─ 形成步骤（在心里或 plan 中排好顺序）

Phase 2: Execute（分步执行）
  ├─ 一个步骤一次修改（不要一口气全改）
  ├─ 读 → 改 → 验证，每步独立
  └─ 工具精确（replace_in_file / edit_file，不改无关代码）

Phase 3: Verify（立即验证）
  ├─ 修改后立刻检查（read_lints / check_syntax）
  ├─ 零错误才放心
  └─ 出错 → 定位原因 → 重试（不超过 3 次）
```

**关键原则**：
- **先读后写**：改任何文件前必须读当前内容
- **一改一查**：每次修改后立即验证，不累积错误
- **归一化路径**：Windows 上始终用 `os.path.normpath()` 比较路径
- **失败不沉默**：工具执行失败必须记录路径/状态（如 `load_file` 无论成功失败都设 `_file_path`）

## 长任务计划模式（v2.1 新增）

对于多步骤的代码修改任务，Plaw 支持 **LLM 自主执行模式**：

```
用户请求 → LLM 调用 start_plan → 进入计划模式
    │
    ▼
for _round in range(50):
    1. 注入当前进度到 system prompt
    2. LLM.chat() 自主决定下一步
    3. 工具执行循环：
       ├─ complete_step → 标记进度
       ├─ complete_plan → 退出 + 返回摘要
       └─ 其他工具(read/edit/check) → 执行
    4. 无工具且计划完成 → 自动退出
    │
    ▼
返回执行摘要给用户
```

**配套工具**：
- `start_plan(goal, steps)` — 创建计划，进入自主模式
- `complete_step(summary)` — 标记当前步骤完成
- `complete_plan(summary)` — 结束计划，返回摘要

**安全机制**：
- 最大 50 轮自动退出
- `_stop_requested` 可随时中断
- 每一步的验证（check_syntax）是强制性建议

## 界面无固定形式

```
Plaw 核心（纯 Python 模块，CLI 入口）
  │
  │  python plaw.py "查天气"
  │  → 返回 JSON/文本
  │
  ├─ 当前壳：PySide6 桌面窗口
  ├─ 可加壳：Web UI（Vue/React）
  ├─ 可加壳：微信小程序 / Telegram Bot
  ├─ 可加壳：手机 App
  └─ 完全无界面：服务器上跑 cron / 自动化脚本
```

**界面只是展示壳，不是核心。** 核心在任何设备上都能运行。

## 决策权归属

```
所有决策 → LLM
├─ 理解用户意图
├─ 选择调用技能还是工具还是直接回答
├─ 判断是否需要追问
├─ 判断什么可固化为技能
├─ 判断什么可存为模板
├─ 决定如何展示（文字 / JSON / HTML 页面）
├─ 是否需要用 plan 模式（start_plan 由 LLM 自主决定）

不决策 → Plaw 壳层
├─ 不分析、不解压、不分类
├─ 只执行 LLM 明确要求的操作
└─ 只提供文件读写、命令执行等基础工具
```

## 工具调用原则 — 先想再调

LLM 容易陷入"不断降级尝试"的陷阱。为预防这一点，系统 prompt 要求 LLM 在调用任何工具前评估三个问题：

```
1. 工具适合当前任务吗？
   读图片 → 不用 read_file（解码失败），用 screenshot
   下载文件 → 没有工具，直接告诉用户手动下载

2. 有更简单的方案吗？
   查天气 → curl API 比截图+OCR 高效
   写代码 → 直接回复文本，不用调工具

3. 用户自己动手更快吗？
   下载文件、登录网站、插 U 盘 → 用户做更可靠
   不要尝试用复杂工具链自动化手动操作
```

**关键原则**：
- 一次合理的用户求助，好过十次失败的工具调用
- 不要尝试超过 2 种降级方案，不行就求助
- 工具是死的，LLM 是活的——工具不合适就换方案，方案都不行就告诉用户

AI 在计划模式执行多步骤任务时，工具调用可能失败。这不是设计缺陷，这是**自修复能力的触发点**：

```
工具出错 → LLM 读取错误输出
    │
    ├── 环境问题？→ 调整命令 / 装依赖 / 配环境
    ├── 代码 bug？→ read_file 分析源码
    │                  → edit_file 修改代码
    │                  → check_syntax 验证语法
    │                  → 重新执行操作
    │
    └── 还是失败？→ 继续读更多代码 → 换方案 → 重试
```

**关键设计原则**：
- 所有代码编辑工具（`read_file`/`edit_file`/`check_syntax`/`search_in_files`）在计划模式中完全可用
- LLM 被告知"修改自身代码是你的能力范围"
- 错误不是死胡同，而是 LLM 的诊断输入
- 这使 Plaw 在长任务中具备**自我进化能力**：遇到没见过的错误 → 读代码 → 修代码 → 继续执行

## 自进化机制

AI 通过自己最擅长的文件操作来实现"自进化"：

```
LLM 判断 → write_file / edit_file → 固化

core/long_task/            ← 长任务计划能力（PlanSession + plan_tools）
skills/*.skill.json        ← 操作流程固化（由 patterns.py 自动生成）
skills/ui/*.html           ← 交互式展示组件
templates.json             ← 固定问答（零算力命中）
memory/*.json              ← 执行历史 / 模式记录
```

每次对话中，LLM 可以：
1. 创建新技能 → 下次 `run_skill` 调用
2. 保存模板 → 下次直接命中，0 token 消耗
3. 生成 HTML 页面 → 下次加载展示
4. 修改已有技能 → 修复错误、优化流程
5. 使用 plan 模式 → 自主完成多步骤修改

Plaw 只提供基础工具，怎么用是 LLM 的事。

## 三层能力模型

```
Layer 1: 本地模板（0 token）
  条件: templates.json 命中
  执行: 本地查找 → 直接返回
  特点: 不调 API，毫秒级

Layer 2: 本地技能（低 token）
  条件: 有 .skill.json
  执行: run_skill → execute_skill
  特点: 仅消耗 run_skill 一次调用

Layer 3: LLM 推理（全 token）
  条件: 技能和模板都覆盖不了
  执行: 完整 LLM 调用 + 工具
  特点: 最灵活，也最昂贵

Layer 4: 长任务计划（多轮 token）
  条件: 多步骤任务 + LLM 自主判断
  执行: start_plan → 50 轮内部循环 → complete_plan
  特点: 自主执行，无需用户确认每步
```

## 混合模型架构 — 未来演进方向

Plaw 的能力扩展方向：**本地小模型 + 远程大模型协同**

```
用户输入 → 本地小模型（0.5B-7B）→ 分类意图
  ├─ 简单/模板 → 本地处理（毫秒级、离线、零成本）
  │   开文件、查时间、关键词匹配、基础命令
  │
  └─ 复杂/未知 → 远程大模型（DeepSeek/千问）
      推理、代码、规划、长任务、工具编排
      可把子任务回传给本地模型
```

**为什么需要两层：**
- 隐私：密码、日记、本地文件索引 → 从不出本机
- 速度：简单请求 100ms 响应，不绕 API
- 成本：本地消化简单请求，节省 API token
- 离线：断网时基础功能可用

**实现路径：**
```
Phase 1（当前）：纯远程 + 模板命中（0 token）
Phase 2：接入 Ollama/llama.cpp，本地跑小模型
Phase 3：本地做意图路由，远程做推理引擎
```

## 开发工作原则

```
1. 不强制固定格式 → 目标是代码可读、少出错、AI 好理解
2. 意图不确定时 → 先确认再执行，不自作主张
3. 用户可能打错字 → 理解正确意图
4. 遇到不合理/有风险的要求 → 指出风险并确认
5. 代码规范的核心 → 减少阅读理解难度、减少出错几率
6. 不要重构大文件 → replace_in_file 精确替换
7. 改了立刻验证 → read_lints 检查
8. 同一文件出错不超过 3 次 → 第 3 次停止并询问
```

## 代码规范（AI 优先）

```
每文件 ≤ 100 行（流式处理这类单一职责可放宽到 ~150 行）
文件名 = 功能描述（compress.py / prompt_builder.py）
无继承链，纯函数优先
每个文件顶部有"""注释"""说明职责
edit_file / replace_in_file 用文件路径定位，而非文件内模糊搜索
错误路径也要保留路径状态（关键：去重逻辑依赖 _file_path）
路径比较用 os.path.normpath() 归一化
```

### 当前文件结构（v2.1）

```
core/
  long_task/                 ← 长任务计划系统（新增 v2.1）
    __init__.py              ← PlanSession 数据模型

  agent/                     ← Agent 调度核心（6 个文件）
    __init__.py              ← Agent 类组装 + 计划循环
    prompt_builder.py        ← system prompt 构建
    compress.py              ← 历史压缩
    chat_sync.py             ← 同步 LLM 调用
    stream.py                ← 流式 LLM 调用 + start_plan 检测

  base_tools/                ← 工具系统（8 个文件）
    __init__.py              ← 统一导出
    definitions.py           ← 工具 schema 列表
    system.py                ← 注册/执行/校验/日志
    functions.py             ← 所有工具实现
    history.py               ← 命令历史记录
    memory.py                ← 命令记忆 + 环境
    security_config.py       ← 受保护文件 + 危险命令
    save_template.py         ← 模板保存工具

  skill_engine/              ← 技能引擎（5 个文件）
    __init__.py              ← 统一导出
    schema.py                ← Schema 校验
    store.py                 ← 技能加载/索引
    runner.py                ← 技能执行/变量替换
    patterns.py              ← 模式记录/草稿生成

  tools/                     ← 工具系统（动态加载）
    __init__.py              ← 合并静态+动态工具
    code_editor.py           ← 代码编辑工具集
    run_skill.py             ← 技能调用工具
    plan_tools.py            ← 计划管理工具
    remote_tools.py          ← 远程 SSH/SCP 工具（新增）

  llm.py                     ← LLM 接口封装
  plan_manager.py            ← 工作计划管理
  security.py                ← 安全核验
```

## 历史教训

| 做过的错误 | 教训 |
|-----------|------|
| PySide6 重度 UI 耦合 | 界面应该是可替换的壳，不应该是核心 |
| 本地硬编码解压逻辑 | LLM 自己会解压，不需要 Plaw 代劳 |
| 本地状态收集注入 | LLM 需要时会自己调工具获取 |
| 复杂 QtWidget 架构 | CLI 一行输入一行输出就足够 |
| load_file 失败不记路径 | 去重逻辑失效，同一文件可以反复打开 |
| 双层 Tab 栏 | QTabWidget 自带 Tab 栏，再加一层造成空白间隙 |
| preview vs open 互不感知 | 同一文件预览和编辑各开一个 Tab |
