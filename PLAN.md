# 轻衡系统 · 实施路线图

> 版本 3.0 — 双生自进化架构

---

## 架构总纲

```
┌──────────────────────────────────────────────────────────────────────────┐
│                          坚如磐石的底座                                    │
│                                                                            │
│  ┌───────────────────────┐     ┌───────────────────────────────────────┐  │
│  │     不可变内核          │     │          可变外围层                   │  │
│  │                       │     │                                       │  │
│  │  • 五元素闭环接口       │     │  • 工具系统（tools/）                  │  │
│  │  • Pheromone 数据结构   │     │  • 技能引擎（skill_engine/）          │  │
│  │  • Coordinator 编排逻辑 │     │  • UI 界面（ui/）                    │  │
│  │  • 形神分离原则         │     │  • 状态总线（state_bus/）            │  │
│  │                       │     │  • LLM 路由策略                      │  │
│  │  只读 · 改前必须 A/B   │     │  • Prompt 拼装逻辑                   │  │
│  └───────────────────────┘     │  • 归档存储后端                       │  │
│                                │                                       │  │
│                                │  任意改 · 改坏只影响单一功能           │  │
│                                └───────────────────────────────────────┘  │
│                                                                            │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                      守护程序 (guardian/)                            │  │
│  │  永不修改 · 启动双实例 · 监控心跳 · 崩溃回滚 · 全崩弹窗              │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                            │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                     A/B 双生进化机制                                  │  │
│  │  ┌──────────┐                ┌──────────┐                          │  │
│  │  │  vA      │── 对话通道 ──→│  vB      │                          │  │
│  │  │ 只改 vB  │←──────────────│ 只改 vA  │                          │  │
│  │  └──────────┘                └──────────┘                          │  │
│  │  核心规则：不改自己代码 · 改前提案 · 对方审查 · 改后自检              │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## Phase 0：目录重构（不动核心）

**目标**：清理根目录散乱文件，建立物理隔离，为 A/B 架构铺路。

**只改目录结构，不改核心代码（core/five_elements/ 一行不动）**

```
当前根目录散落的文件：

  chat_app.py           app/chat_app.py          ← 统一入口移入 app/
  plaw.py               app/cli.py               ← CLI 入口移入 app/
  main.py               app/gui.py               ← GUI 入口移入 app/
  five_cli.py           app/five_cli.py          ← 五元素 CLI 移入 app/
  causal_agent.py       app/causal_agent.py      ← 因果代理移入 app/
  causal_engine.py      bin/causal_engine.py     ← 移入废弃/参考目录
  config.py             app/config.py             ← 配置移入 app/
  test_hash.py          bin/test_hash.py
  terminal_monitor.py   bin/terminal_monitor.py
  status_dashboard.py   bin/status_dashboard.py
  run_causal.py         bin/run_causal.py
  update_modification_log.py  bin/update_modification_log.py
  templates.json        data/templates.json       ← 模板数据归入 data/
  causal_chain.json     data/causal_chain.json
  SAFE_MANIFEST.json    data/SAFE_MANIFEST.json
  *.md                  docs/*.md                 ← 文档归入 docs/
```

### 执行清单

- [ ] 创建 `app/` 目录，将入口类文件移入
- [ ] 创建 `bin/` 目录，将一次性脚本移入
- [ ] 创建 `data/` 目录，将数据文件移入
- [ ] 创建 `docs/` 目录，将文档移入
- [ ] 创建 `shared/` 目录（A/B 共用协议）
- [ ] 创建 `guardian/` 目录（守护程序）
- [ ] 创建 `releases/` 目录（A/B 版本目录）
- [ ] 更新所有文件内部的导入路径（`from config import` → `from app.config import`）
- [ ] 验证 `python app/chat_app.py` 和 `python app/cli.py "你好"` 正常工作
- [ ] 验证 `python app/five_cli.py --status` 正常工作

**核心文件（core/ 和 ui/）不移动，只改导入路径**

---

## Phase 1：守护程序 v1（基础监控）

**目标**：实现最小可行守护程序，能启动单个主应用、监控进程、崩溃重启。

**设计原则**：守护程序一旦稳定就**永不修改**，成为整个系统的信任锚点。

### 核心文件

```
guardian/
├── __init__.py
├── daemon.py          # 托盘守护主程序
├── launcher.py        # 进程管理 + 心跳检测
├── config.json        # 版本配置
└── resources/
    └── icon.py        # 圆形图标生成
```

### technical design

#### daemon.py

```python
class GuardianTray(QSystemTrayIcon):
    """圆形托盘图标守护程序"""

    ICON_COLORS = {
        "running": "#a6e3a1",   # 绿色——正常运行
        "switching": "#f9e2af", # 黄色——正在切换版本
        "warning": "#fab387",   # 橙色——一个实例挂了
        "error": "#f38ba8",     # 红色——两个实例都挂了
        "stopped": "#6c7086",   # 灰色——已停止
    }

    def __init__(self):
        # 创建圆形图标
        # 注册右键菜单：启动/停止/切换版本/查看日志/退出
        # 启动心跳定时器（每秒检查）
        # 启动请求轮询（检测主应用的切换请求）
```

#### launcher.py

```python
class ProcessManager:
    """进程生命周期管理"""

    def launch(version_id: str) -> int:
        """启动指定版本的子进程，返回 PID"""
        # 设置环境变量 INSTANCE_ID, PEER_PORT
        # 启动 releases/{version}/app/chat_app.py
        # 等待首次心跳（超时 30 秒）

    def check_heartbeat(version_id: str) -> bool:
        """检测版本实例是否存活"""
        # 读取 guardian/state.json
        # 检查 last_heartbeat 距今是否 < 30 秒

    def terminate(version_id: str):
        """优雅终止实例"""
        # 先发 SIGTERM，等待 5 秒，再 SIGKILL

    def recover(failed_version: str) -> str:
        """崩溃恢复：返回恢复结果"""
        # 1. 尝试启动另一个版本
        # 2. 另一个也失败 → 从 rollback 快照恢复
        # 3. 全部失败 → 返回 "need_intervention"
```

### 用户可见行为

| 托盘图标 | 含义 | 用户操作 |
|---------|------|---------|
| ● 绿色 | 运行正常 | 无需操作 |
| ● 黄色 | 正在切换版本 | 等待切换完成 |
| ● 橙色 | 一个实例停止 | 守护正在自动恢复，也可手动重启 |
| ● 红色 | 全部停止 | 点击弹出日志，手动排查 |
| ● 灰色 | 守护已退出 | 双击重新启动守护 |

### 执行清单

- [ ] 实现 `ProcessManager` 类（launch / check_heartbeat / terminate / recover）
- [ ] 实现圆形托盘图标绘制（`QPainter` 画 64×64 纯色圆）
- [ ] 实现右键菜单（启动/停止/切换/日志/退出）
- [ ] 实现心跳定时器（每秒更新图标颜色）
- [ ] 实现请求轮询（读取 `guardian/request.json`）
- [ ] 实现 `state.json` 状态文件读写
- [ ] 验证：守护能启动主应用，主应用崩溃后守护自动重启
- [ ] 验证：守护退出不影响主应用继续运行
- [ ] 编写守护程序的 `--help` 文档

---

## Phase 2：A/B 双实例架构

**目标**：实现双实例同时运行、互相对话、自动修改对方代码。

### 核心文件

```
shared/
├── __init__.py
├── dialogue.py         # 双实例对话协议
├── identity.py          # 实例身份识别
└── constants.py         # 共享常量

releases/
├── vA/                  # A 实例完整代码
│   ├── app/
│   ├── core/ → ../../../core/    # 符号链接指向共享核心
│   └── ui/
├── vB/                  # B 实例完整代码（结构同 vA）
│   ├── app/
│   ├── core/ → ../../../core/
│   └── ui/
└── archive/             # 版本快照历史
    └── vA_20260526_100000/
```

### Dialogue Protocol

```python
# shared/dialogue.py

MESSAGE_TYPES = {
    "proposal":     "代码修改提案",
    "objection":    "反驳提案，附理由",
    "evidence":     "提供测试数据或分析",
    "agreement":    "接受对方提案",
    "result":       "修改完成 + 自检结果",
    "switch_req":   "请求守护切换版本",
    "heartbeat":    "对话通道心跳",
}
```

### 双实例对话流程

```
vA 启动 → 监听 localhost:9001
vB 启动 → 连接 localhost:9001

vA: [proposal] "我发现 vB 的 search() 缺少边界检查"
vB: [objection] "那是故意简化，上游永远传合法参数"
vA: [evidence] "实际 trace 发现 0.5% 非法输入，影响 12 个用户会话"
vB: [agreement] "验证通过，接受修改"
vB: [result] "修改完成，self_test 通过"
vB: [switch_req] "请求守护切换版本标识"

守护收到 switch_req → 更新 config.json 的版本标识
```

### Agent 侧集成

在 system prompt 中加入双实例规则：

```
## 双生进化规则
- 你的身份: {instance_id}
- 你的伙伴: {peer_id}
- 你只修改 {peer_id} 的代码，不修改自己的代码
- 修改前必须通过对话通道向对方提案
- 对方可以拒绝，但必须附理由
- 修改后必须执行 self_test 并报告结果
```

### 执行清单

- [ ] 创建 `shared/` 目录和对话协议
- [ ] 创建 `releases/vA/` 和 `releases/vB/` 目录结构
- [ ] 将 `core/` 作为符号链接挂入两个版本目录
- [ ] 实现双实例对话通道（TCP JSON 行协议）
- [ ] 实现 `Identity` 模块（`os.environ["INSTANCE_ID"]`）
- [ ] 在 Agent system prompt 中注入双生规则
- [ ] 实现 `request_version_switch(target, reason)` 工具
- [ ] 升级守护程序支持双实例启动和监控
- [ ] 验证：双实例同时启动，能互相发现并建立对话
- [ ] 验证：vA 修改 vB 的代码文件，vB 不抗拒
- [ ] 验证：vA 试图修改自己的代码，被系统拦截

---

## Phase 3：核心修改审核流程

**目标**：当需要修改五元素核心时，自动触发 A/B 审查流程。

### 触发条件

五元素核心目录 `core/five_elements/` 下的任何文件被修改时：

```
修改核心文件
    │
    ├── 检查：当前是否双实例模式运行
    │      ├── 否 → 中断修改，提示"改核心必须先启动双实例"
    │      └── 是 → 继续
    │
    ├── vA 断开 core/ 符号链接，fork 私有副本
    │   cp -r core core_private
    │   修改 core_private/five_elements/xxx.py
    │
    ├── vA → vB: [proposal] 核心修改提案（含完整 diff）
    │
    ├── vB 审查：
    │   ├── 同意 → vB 也 fork 私有副本，拉取 vA 修改
    │   ├── 拒绝 → 附理由，vA 调整后重新提案
    │   └── 要求讨论 → 进入多轮对话直到达成一致
    │
    ├── 双方均同意 → 各自运行完整 self_test
    │      ├── 通过 → 新核心版本就绪
    │      └── 失败 → 回滚到符号链接状态
    │
    └── 新核心版本部署
        ├── 符号链接指向新核心目录
        ├── 更新 core/index.json 记录版本
        └── 旧核心保留在 core/archive/ 供回滚
```

### 核心版本目录结构

```
core/
├── index.json           # 核心版本索引
├── v1/                  # 当前稳定版（符号链接 active → v1）
│   └── five_elements/
├── v2/                  # 开发中（通过 A/B 审查后成为 active）
│   └── five_elements/
├── archive/             # 历史版本
│   ├── v0/
│   └── v1_20260520/
└── active → v1          # 符号链接
```

### 核心不可变契约

任何核心修改**不得违反**以下契约，违反即自检失败：

```python
# 数据结构契约（修改必须向后兼容）
Pheromone.id           # 必须存在
Pheromone.timestamp    # 必须存在
Pheromone.source_type  # 原有枚举值不可删除
Pheromone.content      # 必须接受 Any 类型

# 五层接口契约
InputLayer.process(pheromones: List[Pheromone]) → List[Pheromone]
CenterLayer.process(pheromones: List[Pheromone]) → List[Task]
ActionLayer.execute(tasks: List[Task]) → List[ActionResult]
OutputLayer.output(results: List[ActionResult]) → List[str]
ArchiveLayer.archive(records: List[LoopRecord])
```

### 执行清单

- [ ] 定义核心不可变契约文件 `core/CONTRACT.md`
- [ ] 实现核心修改检测（文件监控或 git diff）
- [ ] 实现 `core/index.json` 版本管理
- [ ] 实现符号链接切换机制（`core/active → v1/v2`）
- [ ] 实现核心修改时的自动 fork 流程
- [ ] 升级双实例对话协议支持核心修改提案
- [ ] 实现完整的 self_test 套件
- [ ] 实现自检失败时的自动回滚
- [ ] 验证：修改核心外围函数（如 LLM 路由）不触发审查
- [ ] 验证：修改核心关键接口触发完整 A/B 审查流程
- [ ] 验证：自检失败后自动回滚到上一个核心版本

---

## Phase 4：差分积累与因果回溯

**目标**：每一次 A/B 对话、每一次修改都被记录，形成完整的进化历史。

### diff 日志结构

```
data/evolution/
├── index.json           # 进化事件索引
├── diff_001.json        # 第 1 次修改
├── diff_002.json        # 第 2 次修改
└── ...

diff_001.json:
{
  "event_id": "diff_001",
  "timestamp": "2026-05-26T10:00:00",
  "author": "vA",
  "reviewer": "vB",
  "target": "vB",
  "dialogue_chain": [
    {"type": "proposal", "from": "vA", "content": "..."},
    {"type": "objection", "from": "vB", "content": "..."},
    {"type": "agreement", "from": "vB", "content": "..."}
  ],
  "files_changed": [
    {
      "file": "core/tools/order_tools.py",
      "diff": "@@ -42,5 +42,8 @@",
      "old_hash": "sha256-xxx",
      "new_hash": "sha256-yyy"
    }
  ],
  "self_test": "passed",
  "rollback_command": "..."
}
```

### 价值

- **因果回溯**：即使回滚到旧版本，修改历史也在，AI 可以"回忆"自己如何走到今天
- **拒绝比同意更有价值**：被拒绝的提案记录了 AI 的"不想做什么"，比"做了什么"更能定义身份
- **进化可视化**：`diff_001 → diff_002 → ... → diff_N` 构成完整的进化轨迹

### 执行清单

- [ ] 实现 diff 记录模块 `shared/diff_log.py`
- [ ] 实现拒绝记录（被拒绝的提案也存档，附拒绝理由）
- [ ] 实现进化事件索引 `data/evolution/index.json`
- [ ] 实现进化回溯 API（`coordinator.query_evolution()`）
- [ ] 在 PromptBuilder 中加入进化上下文（最近 N 次修改）
- [ ] 验证：AI 能查询自己的进化历史
- [ ] 验证：回滚后进化历史不丢失

---

## Phase 5：UI 面板提取（与上述并行）

**目标**：从 `ui/main_window.py` 提取可插拔面板，降低对主窗口的耦合。

### 提取清单

| 组件 | 提取目标 | 优先级 | 说明 |
|------|---------|--------|------|
| AgentWorker | `ui/worker_thread.py` | ⭐⭐⭐ | 标准化异步执行器，所有对话场景通用 |
| 对话保存/加载 | 合并到 `ChatPanel` | ⭐⭐⭐ | 关闭窗口自动保存，启动自动恢复 |
| Toast 通知 | `ui/widgets/toast.py` | ⭐⭐ | 全局浮层通知，不阻塞用户操作 |
| LLM 监控 | 增强 `OutputPanel` | ⭐⭐ | 显示 LLM 请求/响应/耗时 |
| Header 工具栏 | `ui/widgets/header_bar.py` | ⭐ | 模型标签 + 状态指示灯 |
| `is_text_file()` | `core/utils.py` | ⭐ | 文件类型判断，文件浏览/编辑共用 |
| 配置/Agent 初始化 | `core/app_controller.py` | ⭐⭐ | 控制器类，组装面板的胶水层 |

### 执行清单

- [ ] 提取 `AgentWorker` 到 `ui/worker_thread.py`
- [ ] 提取对话持久化逻辑到 `ChatPanel`（save/load/auto_save/auto_restore）
- [ ] 提取 `ToastManager` 到 `ui/widgets/toast.py`
- [ ] 增强 `OutputPanel` 的 LLM 调试标签页
- [ ] 提取 `HeaderBar` 到 `ui/widgets/header_bar.py`
- [ ] 提取 `is_text_file()` 到 `core/utils.py`
- [ ] 提取 `AppController` 到 `core/app_controller.py`
- [ ] 确保 `ui/main_window.py` 只做布局编排

---

## 风险与约束

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| 双实例 API 费用翻倍 | 月度成本 x2 | 日常单实例，仅核心修改时启用双实例 |
| 双实例修改竞争条件 | 文件冲突 | 实例永远只写对方目录，不写共享目录 |
| 对话通道失效 | 双实例失联 | 守护程序检测通道心跳，超时重启双方 |
| 核心修改自检不充分 | 损坏上线 | 自检失败自动回滚，不回滚不允许切换 |
| 守护程序出 bug | 全系统崩溃 | 守护程序尽量简化（< 500 行），写定后不改 |

## 不变法则（永不违反）

```
1. 守护程序一旦稳定，永不修改
2. 五元素核心接口签名永不改变
3. 实例永远不修改自己的代码
4. 修改核心前必须先通过 A/B 审查
5. 每次切换前必须先通过 self_test
6. 失败时优先回滚，其次弹窗，绝不静默崩溃
```

---

## 快速启动命令

```bash
# 安装依赖
pip install pyside6 openai requests flask mistune

# Phase 0 验证
python app/chat_app.py
python app/cli.py "你好"
python app/five_cli.py --status

# Phase 1 验证
python guardian/daemon.py

# Phase 2 验证
INSTANCE_ID=vA python releases/vA/app/chat_app.py &
INSTANCE_ID=vB python releases/vB/app/chat_app.py &

# Phase 3 验证
# 修改 core/five_elements/ 下的文件 → 自动触发 A/B 审查

# Phase 4 验证
# 查看 data/evolution/index.json

# Phase 5 验证
# 所有面板独立可用
```
