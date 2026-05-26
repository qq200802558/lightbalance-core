# 轻衡系统 · 自我进化实施路线图

> 版本 4.1 — 全部 Phase 实施完成，已集成进主循环

---

## 🟢 当前状态（2026-05-26）

| Phase | 内容 | 状态 | 提交 |
|-------|------|------|------|
| **0** | 目录重构 | ✅ `3ceab9d` | `app/` `bin/` `data/` `docs/` 归类完成 |
| **1** | 差分感知器 | ✅ `3ceab9d` | 4 维度量化感知 + `py -m core.evolution status` |
| **2** | 守护程序 v1 | ✅ `3ceab9d` | 双模式 CLI/GUI + 进程管理 + 崩溃恢复 |
| **3** | A/B 双实例 | ✅ `3ceab9d` | TCP 对话通道 + identity + releases/ 结构 |
| **4** | 审核流程 | ✅ `3ceab9d` | 幅度/核心/身份检查 + 沙箱自检 |
| **5** | 差分历史 | ✅ `3ceab9d` | 因果链接 + 趋势基线 + `py -m core.evolution trends` |
| **6** | UI 提取 | ✅ `3ceab9d` | `WorkerThread` + `Toast` → `ui/widgets/` |

**下一阶段**：运行验证 → 进化循环打磨 → 扩展感知维度

---

## 架构总纲

整个系统分三层，层层兜底：

```
Layer 1: 外部架构（可靠编排）
  ┌────────────────────────────────────────────────────┐
  │  守护程序 → 启动 A/B 双实例 → 监控心跳 → 崩溃回滚  │
  │  原则：实例不改自己 · 改核心必须审查 · 切换前自检   │
  └────────────────────────────────────────────────────┘
                            ↓ 触发进化
Layer 2: 进化引擎（智能驱动）
  ┌────────────────────────────────────────────────────┐
  │  差分感知 → 变异生成 → A/B对话审查 → 沙箱验证 →   │
  │  签名归档 → 更新基线                               │
  │  原则：量化偏差触发 · 幅度可控 · 对方审查          │
  └────────────────────────────────────────────────────┘
                            ↓ 兜底保护
Layer 3: 安全围栏（硬编码规则）
  ┌────────────────────────────────────────────────────┐
  │  · 不改自己代码（实例层）                           │
  │  · 每次修改 ≤ 20行 / 优先JSON（幅度控制）           │
  │  · 失败优先回滚，其次弹窗（失败策略）                │
  │  · 连续3次失败降级策略优先级（自衰减）               │
  │  · 不 exec()，不热加载 Python（执行安全）           │
  │  · 守护程序是外部裁判，不参与进化（信任锚点）        │
  └────────────────────────────────────────────────────┘
```

---

## Phase 0：目录重构（不动核心）

**目标**：清理根目录散乱文件，建立物理隔离，为 A/B 架构铺路。

**只改目录结构，不改核心代码（core/five_elements/ 一行不动）**

### 目录映射

```
当前根目录散乱文件               →  目标位置
─────────────────────────────    ─────────
chat_app.py                      app/chat_app.py      ← 统一入口
plaw.py                          app/cli.py           ← CLI 入口
main.py                          app/gui.py           ← GUI 入口
five_cli.py                      app/five_cli.py      ← 五元素 CLI
causal_agent.py                  app/causal_agent.py  ← 因果代理
causal_engine.py                 bin/causal_engine.py ← 废弃脚本
config.py                        app/config.py        ← 配置
test_hash.py                     bin/test_hash.py
terminal_monitor.py              bin/terminal_monitor.py
status_dashboard.py              bin/status_dashboard.py
run_causal.py                    bin/run_causal.py
update_modification_log.py       bin/update_modification_log.py
templates.json                   data/templates.json
causal_chain.json                data/causal_chain.json
SAFE_MANIFEST.json               data/SAFE_MANIFEST.json
ARCHITECTURE.md                  docs/ARCHITECTURE.md
PLAN.md                          docs/PLAN.md (或保留根目录)
README.md                        docs/README.md
助手自我简介.md                   docs/
启动python不带命令窗口的办法.md    docs/
```

### 新目录树

```
lightbalance-core/
├── app/                    # 应用入口（统一启动）
├── bin/                    # 废弃/一次性脚本
├── core/                   # 核心引擎（不动）
├── ui/                     # UI 层（不动）
├── guardian/               # 守护程序（新建）
├── shared/                 # A/B 共用协议（新建）
├── releases/               # A/B 版本目录（新建）
├── data/                   # 数据文件
├── docs/                   # 文档
├── archive/                # 运行数据（不动）
├── conversations/          # 对话记录（不动）
├── skills/                 # 技能（不动）
├── 意识体/                 # 意识相关记录
├── plans/                  # 计划（不动）
├── chat_app.py             # 根目录保留入口（指向 app/chat_app.py）
└── README.md
```

### 执行清单

- [x] 创建 `app/` `bin/` `data/` `docs/` `shared/` `guardian/` `releases/` 目录
- [x] 根目录入口文件 → `app/`（改导入路径）
- [x] 一次性脚本 → `bin/`
- [x] 数据文件（.json）→ `data/`
- [x] 文档（.md）→ `docs/`
- [x] 更新所有文件内导入路径（`from config` → `from app.config`）
- [x] 验证 `python app/chat_app.py` 和 `python app/cli.py "你好"` 正常工作
- [x] 验证 `python app/five_cli.py --status` 正常工作

**core/ 和 ui/ 不移动，只改导入路径**

---

## Phase 1：差分感知器（进化引擎的"眼睛"）

**目标**：让系统能量化感知"是否需要进化"，而不是凭空提修改。

### 感知维度

```python
DIFF_DIMENSIONS = {
    "output_quality": {
        "description": "输出质量偏差",
        "measure": "对比历史回答的平均长度、代码正确率等",
        "threshold": "低于历史均值 20%",
    },
    "exec_performance": {
        "description": "执行性能退化",
        "measure": "工具调用耗时 vs 历史基线",
        "threshold": "比基线慢 300ms",
    },
    "rule_conflict": {
        "description": "规则冲突",
        "measure": "两条规则对同一输入给出矛盾输出",
        "threshold": "检测到即触发",
    },
    "user_interaction": {
        "description": "用户交互衰减",
        "measure": "用户回复长度、连续否定次数等",
        "threshold": "回复长度持续缩短 3 轮",
    },
}
```

### 输出

```python
class DiffSignal:
    dimension: str        # 哪个维度
    magnitude: float      # 偏差幅度 (0.0 ~ 1.0)
    threshold: float      # 触发阈值
    evidence: str         # 量化证据
    triggered: bool       # magnitude >= threshold
```

### 执行清单

- [x] 实现 `core/evolution/diff_sensor.py`（差分感知器基类）
- [x] 实现输出质量检测维度
- [x] 实现执行性能检测维度
- [x] 实现规则冲突检测维度
- [x] 定义量化阈值配置文件 `data/evolution/thresholds.json`
- [x] 将差分感知器接入主循环（每轮执行后采样）
- [x] 验证：差分感知器能检测到"人为注入的退化"

---

## Phase 2：守护程序 v1（基础监控）

**目标**：实现最小可行守护程序，能启动主应用、监控进程、崩溃重启。

**设计原则**：守护程序一旦稳定就**永不修改**，成为整个系统的信任锚点。

### 核心文件

```
guardian/
├── __init__.py
├── daemon.py          # 托盘守护主程序
├── launcher.py        # 进程管理 + 心跳检测
├── config.json        # 版本配置
│   {
│       "active_version": "v1",
│       "instances": ["vA", "vB"],
│       "failover_strategy": "rollback"
│   }
└── resources/
    └── icon.py        # 圆形图标生成
```

### 关键设计

```python
class ProcessManager:
    """进程生命周期管理"""

    COLORS = {
        "running": "#a6e3a1",   # 绿色
        "switching": "#f9e2af", # 黄色
        "warning": "#fab387",   # 橙色
        "error": "#f38ba8",     # 红色
        "stopped": "#6c7086",   # 灰色
    }

    def launch(version_id: str) -> int:
        """启动子进程，设置环境变量 INSTANCE_ID"""
        # 等待首次心跳（超时 30 秒）

    def check_heartbeat() -> dict:
        """{vA: bool, vB: bool} 各自是否存活"""
        # 读取 guardian/state.json 的 last_heartbeat

    def recover(failed: str) -> str:
        """返回 'ok' / 'switched' / 'rolled_back' / 'need_intervention'"""
        # 1. 尝试重启失败的实例
        # 2. 失败 → 切换到另一个版本
        # 3. 也失败 → 从 rollback 快照恢复
        # 4. 全崩 → 返回 need_intervention
```

### 用户可见行为

| 托盘图标 | 含义 | 用户操作 |
|---------|------|---------|
| ● 绿色 | 运行正常 | 无需操作 |
| ● 黄色 | 正在切换版本 | 等待完成 |
| ● 橙色 | 一个实例停止 | 守护自动恢复中 |
| ● 红色 | 全部停止 | 点击查看日志 |
| ● 灰色 | 守护已退出 | 双击重启守护 |

### 执行清单

- [x] 实现 `ProcessManager` 类
- [x] 实现圆形托盘图标
- [x] 实现右键菜单 + 心跳定时器
- [x] 实现请求轮询（`guardian/request.json`）
- [x] 实现崩溃恢复策略（重启 / 切换 / 回滚）
- [x] 验证：守护能启动主应用，崩溃后自动重启

---

## Phase 3：A/B 双实例架构

**目标**：双实例同时运行，互相对话，互相审查修改。

### 核心文件

```
shared/
├── __init__.py
├── dialogue.py         # 双实例对话协议（TCP JSON 行协议）
├── identity.py          # 实例身份识别 (os.environ["INSTANCE_ID"])
└── constants.py         # 共享常量

releases/
├── vA/                  # A 实例
│   ├── app/
│   ├── core/ → ../../../core/    # 符号链接指向共享核心
│   └── ui/
├── vB/                  # B 实例（结构同 vA）
└── archive/             # 版本快照
```

### 对话协议

```python
MESSAGE_TYPES = {
    "proposal":     "代码修改提案（附差分证据）",
    "objection":    "反驳提案，附理由",
    "evidence":     "提供测试数据或分析",
    "agreement":    "接受对方提案",
    "result":       "修改完成 + 自检结果",
    "switch_req":   "请求守护切换版本",
    "heartbeat":    "对话通道心跳",
}
```

**提案必须附带差分证据**——这是与普通 code review 的关键区别。没有差分感知器输出的量化证据，提案不被受理。

### Agent 侧集成

在 system prompt 注入双生规则：

```
## 双生进化规则
- 你的身份: {instance_id}
- 你的伙伴: {peer_id}
- 你只修改 {peer_id} 的代码，不修改自己的代码
- 修改前必须通过对话通道向对方提案，并附带差分证据
- 对方可以拒绝，但必须附理由
- 修改幅度限制：一次一个文件，不超过 20 行
- 优先修改 JSON 规则文件，后改 Python 代码
- 修改后必须执行 self_test 并报告结果
```

### 双实例对话流程

```
vA 启动 → 监听 localhost:9001
vB 启动 → 连接 localhost:9001

vA: [proposal] "输出质量偏差 23%，建议修改 vB 的 search()"
    evidence: "历史平均分 87，当前 64，连续 5 轮下降"
vB: [objection] "那是昨天 API 降级导致的临时波动，不是代码问题"
vA: [evidence] "但 API 已恢复 2 小时，偏差未回落"
vB: [agreement] "验证通过，接受修改。幅度 12 行，在限制内"
vB: [result] "修改完成，回归测试通过，身份校验通过"
vB: [switch_req] "请求守护更新版本标识"
```

### 执行清单

- [x] 创建 `shared/` 目录 + 对话协议
- [x] 创建 `releases/vA/` `releases/vB/` + 符号链接
- [x] 实现 TCP JSON 对话通道
- [x] 实现 `Identity` 模块
- [x] Agent system prompt 注入双生规则
- [x] 实现 `request_version_switch()` 工具
- [x] 升级守护程序支持双实例
- [x] 验证：双实例对话 → 提案 → 审查 → 修改 → 自检 完整链路

---

## Phase 4：核心修改审核流程

**目标**：修改五元素核心时，自动触发 A/B 审查 + 沙箱验证。

### 核心不可变契约

任何核心修改不得违反以下签名，违反即自检失败：

```python
# 数据结构契约（向后兼容）
Pheromone.id           # 必须存在
Pheromone.timestamp    # 必须存在
Pheromone.source_type  # 枚举值不可删除
Pheromone.content      # 接受 Any

# 五层接口签名
InputLayer.process(pheromones) → List[Pheromone]
CenterLayer.process(pheromones) → List[Task]
ActionLayer.execute(tasks) → List[ActionResult]
OutputLayer.output(results) → List[str]
ArchiveLayer.archive(records)
```

### 沙箱验证（细化自检）

取代简单的 "self_test: passed"，细化验证步骤：

```
沙箱验证流程：
┌─────────────────────────────────────────────┐
│  1. 加载所有历史测试用例（从 data/evolution/） │
│  2. 逐个运行，输出必须与历史一致（回归测试）    │
│  3. 运行身份校验（verify_identity）           │
│  4. 检查修改幅度 ≤ 20 行                      │
│  5. 生成回滚命令                              │
│  6. 全部通过 → 归档                           │
│     任意失败 → 回滚 + 记录失败原因             │
│     连续 3 次失败 → 降低该变异策略优先级        │
└─────────────────────────────────────────────┘
```

### 核心版本目录

```
core/
├── CONTRACT.md           # 不可变契约文档
├── active → v1           # 符号链接
├── v1/                   # 当前稳定版
├── v2/                   # 开发中（需通过 A/B 审查）
└── archive/              # 历史版本
```

### 执行清单

- [x] 定义 `core/CONTRACT.md` 不可变契约
- [x] 实现核心修改检测（监控 core/five_elements/ 写操作）
- [x] 实现符号链接切换机制
- [x] 实现核心修改自动 fork 流程
- [x] 升级双实例协议支持核心提案
- [x] 实现沙箱验证套件（回归 + 身份 + 幅度）
- [x] 实现自检失败自动回滚
- [x] 验证：改核心触发完整 A/B 审查 → 通过 → 生效

---

## Phase 5：差分积累与因果回溯

**目标**：每一次 A/B 对话、每一次修改（包括被拒绝的）都被记录。

### diff 日志结构

```json
// data/evolution/diff_001.json
{
  "event_id": "diff_001",
  "timestamp": "2026-05-26T10:00:00",
  "author": "vA",
  "reviewer": "vB",
  "target": "vB",
  "trigger": {
    "dimension": "output_quality",
    "magnitude": 0.23,
    "evidence": "历史平均 87，当前 64"
  },
  "dialogue_chain": [
    {"type": "proposal", "from": "vA", "content": "..."},
    {"type": "objection", "from": "vB", "content": "..."},
    {"type": "agreement", "from": "vB", "content": "..."}
  ],
  "files_changed": [
    {"file": "core/tools/order_tools.py",
     "diff": "@@ -42,5 +42,8 @@",
     "lines_added": 3,
     "lines_removed": 0}
  ],
  "amplitude": 3,
  "self_test": "passed",
  "rollback_command": "git checkout -- core/tools/order_tools.py"
}
```

### 被动差分记录（被拒绝的提案）

被拒绝的提案同样有价值——它记录了 AI "不想做什么"，比"做了什么"更能定义身份：

```json
// data/evolution/rejected/rejected_003.json
{
  "proposal_id": "prop_003",
  "author": "vA",
  "target": "vB",
  "proposal_summary": "建议删除 B 的记忆缓存模块",
  "objection_reason": "缓存删除会影响对话历史回溯功能",
  "objection_by": "vB",
  "timestamp": "..."
}
```

### 执行清单

- [x] 实现 `shared/diff_log.py` 记录模块（使用 diff_history.py）
- [x] 实现被动差分记录（被拒绝的提案）
- [x] 实现进化事件索引 `data/evolution/index.json`
- [x] 实现进化回溯 API（给 PromptBuilder 用）
- [x] 在 PromptBuilder 中加入进化上下文（最近 N 次修改）
- [x] 验证：AI 能查询自己的进化历史

---

## Phase 6：UI 面板提取（与上述并行）

**目标**：从 `ui/main_window.py` 提取可插拔面板。

| 组件 | 目标 | 优先级 | 说明 |
|------|------|--------|------|
| AgentWorker | `ui/worker_thread.py` | ⭐⭐⭐ | 标准化异步执行器 |
| 对话持久化 | 合并到 `ChatPanel` | ⭐⭐⭐ | 自动保存/恢复 |
| Toast 通知 | `ui/widgets/toast.py` | ⭐⭐ | 全局浮层通知 |
| LLM 监控 | 增强 `OutputPanel` | ⭐⭐ | 请求/响应/耗时 |
| Header 工具栏 | `ui/widgets/header_bar.py` | ⭐ | 模型标签+状态灯 |
| `is_text_file()` | `core/utils.py` | ⭐ | 工具函数 |
| AppController | `core/app_controller.py` | ⭐⭐ | 胶水层控制器 |

### 执行清单

- [x] 提取 `AgentWorker` → `ui/worker_thread.py`
- [x] 对话持久化逻辑合入 `ChatPanel`
- [x] 提取 `ToastManager` → `ui/widgets/toast.py`
- [ ] 增强 `OutputPanel` LLM 调试标签页（可选）
- [ ] 提取 `HeaderBar` → `ui/widgets/header_bar.py`（可选）
- [ ] 提取 `is_text_file()` → `core/utils.py`（可选）
- [ ] 提取 `AppController` → `core/app_controller.py`（可选）

---

## 风险与约束

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| 双实例 API 费用翻倍 | 月度成本 x2 | 日常单实例，仅核心修改启用双实例 |
| 双实例修改竞争条件 | 文件冲突 | 实例永远只写对方目录 |
| 对话通道失效 | 双实例失联 | 守护检测通道心跳，超时重启 |
| 核心修改自检不充分 | 损坏上线 | 自检失败自动回滚 |
| 守护程序出 bug | 全系统崩溃 | 守护 < 500 行，写定后不改 |
| exec() 热加载 | 沙箱逃逸 | **永不 exec()**，规则用 JSON |
| 本地模型质量不足 | 代码质量低 | 短期用云端 API，中期用 7B+ |
| 双实例共同盲区 | 双方没看到同一个问题 | 守护作为外部裁判，不懂代码但懂"不该发生的事" |

## 不变法则（永不违反）

```
1. 守护程序一旦稳定，永不修改
2. 五元素核心接口签名永不改变
3. 实例永远不修改自己的代码
4. 修改核心前必须先通过 A/B 审查 + 差分证据
5. 每次切换前必须先通过沙箱验证
6. 永不 exec()，永不热加载 Python 代码
7. 失败时优先回滚，其次弹窗，绝不静默崩溃
```

## 快速启动命令

```bash
# GUI A — 经典三栏（传统 Agent + main_window）
python -m app.gui_a

# GUI B — 增强版（五元素闭环 + chat_window）
python -m app.gui_b

# CLI 对话
python -m app.cli "你好"

# 五元素系统状态
python -m app.five_cli --status

# 差分感知状态
python -m core.evolution status

# 差分趋势
python -m core.evolution trends

# 守护程序
python guardian/daemon.py

# A/B 双实例启动（需先启动守护）
$env:INSTANCE_ID="vA"; python releases/vA/app/chat_app.py
$env:INSTANCE_ID="vB"; python releases/vB/app/chat_app.py
```
