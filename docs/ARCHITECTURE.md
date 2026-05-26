# 轻衡系统（LightBalance-Core）架构与运行指南

---

## 一、系统架构总览

```
┌──────────────────────────────────────────────────────────┐
│                    light.pyw  (唯一入口)                    │
│             双击运行 · .pyw 无控制台窗口                    │
└────────────────────────┬─────────────────────────────────┘
                         │
┌────────────────────────▼─────────────────────────────────┐
│              轻衡守护程序  guardian/                        │
│  ┌─────────────┬──────────────┬──────────────────────┐   │
│  │  tray.py     │ launcher.py  │ error_channel.py     │   │
│  │ 托盘+悬浮球  │ 进程生命周期  │ 统一错误总线          │   │
│  │ 右键菜单管理  │ 崩溃恢复     │ + 日志查看器          │   │
│  │ 看门狗心跳   │             │ + 常见方案知识库      │   │
│  └──────┬──────┴──────┬───────┴──────────┬───────────┘   │
│         │             │                  │               │
│     daemon.pyw    daemon.py          error_dialog.py     │
│    双击进托盘      终端调试          启动期弹窗           │
└──────────────────────────────────────────────────────────┘
                         │
            ┌────────────┼────────────┐
            ▼            ▼            ▼
      ┌─────────┐  ┌─────────┐  ┌──────────┐
      │ gui_a   │  │ gui_b   │  │ vA / vB  │
      │ A面经典 │  │ B面增强 │  │ 双实例   │
      │ 三栏布局 │  │ 五元素  │  │ 自我进化 │
      └─────────┘  └─────────┘  └──────────┘
```

### 三层架构

| 层 | 内容 | 原则 |
|----|------|------|
| **Layer 1** 外部架构 | 守护程序 + 双界面 + A/B 双实例 | 可靠编排、崩溃恢复 |
| **Layer 2** 进化引擎 | 差分感知 + 变异 + 审查 + 沙箱 | 自我改进、双生审查 |
| **Layer 3** 安全围栏 | 7条不可变法则 + 6174 卡普雷卡尔锚定 | 永不 exec()、不改自己、回滚优先 |

---

## 二、目录结构

```
lightbalance-core/
│
├── light.pyw              ★ 唯一入口（双击启动）
├── config.py              兼容转发 → app/config.py
│
├── guardian/              守护程序（稳定后永不修改）
│   ├── tray.py            托盘核心（悬浮球 + 进程管理 + 心跳）
│   ├── daemon.pyw         双击进托盘（无控制台）
│   ├── daemon.py          终端调试入口
│   ├── launcher.py        进程生命周期管理
│   ├── error_channel.py   统一错误总线 + 日志查看器
│   ├── error_dialog.py    启动期错误弹窗
│   ├── resources/icon.py  圆形图标生成
│   ├── state.json         运行状态持久化
│   ├── config.json        守护配置
│   └── guardian.log       运行日志
│
├── app/                   应用入口
│   ├── gui_a.py           A 面 — 经典三栏布局（传统 Agent）
│   ├── gui_b.py           B 面 — 增强版（五元素闭环）
│   ├── cli.py             命令行入口
│   ├── five_cli.py        五元素命令行
│   ├── causal_agent.py    因果链 Agent
│   └── config.py          主配置
│
├── core/                  核心模块
│   ├── five_elements/     五元素闭环（神经架构核心）
│   │   ├── coordinator.py    主协调器
│   │   ├── input_layer.py    输入层
│   │   ├── center_layer.py   中枢层
│   │   ├── action_layer.py   执行层
│   │   ├── output_layer.py   输出层
│   │   ├── archive_layer.py  归档层
│   │   ├── llm_router.py     LLM 路由
│   │   └── kaprekar_anchor.py 身份锚定
│   ├── evolution/         进化引擎
│   │   ├── diff_sensor.py    差分感知器（4维度）
│   │   ├── diff_history.py   差分历史 + 因果回溯
│   │   ├── tools.py          进化工具集
│   │   └── __main__.py       CLI: py -m core.evolution status
│   ├── agent/              Agent 基础
│   ├── base_tools/         基础工具集
│   ├── state_bus/          状态总线（Flask :5173）
│   └── llm.py              LLM 接口
│
├── shared/                共享模块
│   ├── identity.py         A/B 双生身份
│   ├── dialogue.py         TCP 对话通道
│   ├── code_review.py      代码审查器
│   ├── sandbox.py          沙箱自检
│   ├── constants.py        7条不可变法则
│   └── causal_engine.py    因果引擎
│
├── ui/                    界面组件
│   ├── main_window.py      经典主窗口
│   ├── chat_window.py      增强版聊天窗口
│   ├── panels/             可插拔面板
│   └── widgets/            可复用控件（WorkerThread、Toast 等）
│
└── config.py              兼容层（指向 app/config.py）
```

---

## 三、启动方式

### 日常使用（推荐）

```bash
# 唯一入口 —— 双击即可
light.pyw
```

效果：守护进托盘 → 自动启动 GUI B → 右下角悬浮球常亮

### 命令行管理

```bash
# 查看所有运行的子进程
py light.pyw

# 终端调试守护（有控制台输出）
py guardian/daemon.py

# 直接启动某个界面（跳过守护）
py -m app.gui_a        # A 面经典版
py -m app.gui_b        # B 面增强版
py -m app.cli          # 命令行模式
py -m app.five_cli     # 五元素命令行

# 进化引擎
py -m core.evolution status    # 查看差分感知状态
py -m core.evolution trends    # 查看趋势
py -m core.evolution watch     # 实时监控
```

---

## 四、守护程序功能

### 托盘菜单

| 菜单项 | 功能 |
|--------|------|
| 🟦 启动 GUI A（经典版） | 启动三栏布局主窗口 |
| 🟩 启动 GUI B（增强版） | 启动五元素闭环窗口 |
| 🔴 启动 vA / vB 实例 | 启动 A/B 自进化实例 |
| 🔴 启动 A/B 双实例 | 同时启动两个实例，互相对话 |
| ⏹ 停止所有 | 停止所有子进程 |
| 📋 错误日志中心 | 打开统一错误查看器 |
| 🚪 退出守护 | 退出整个守护程序 |

### 桌面悬浮球（右下角）

- **左键单击** → 展开浮动控制条（启动 A/B、停止、退出）
- **右键** → 迷你菜单（错误日志中心、退出守护）
- **拖拽** → 可移动位置
- **滚轮** → 临时隐藏
- **启动时闪烁** → 提醒用户点击

### 颜色含义

| 颜色 | 状态 |
|------|------|
| 🟢 绿色 | 运行中（2个及以上进程） |
| 🟡 黄色 | 仅1个进程在运行 |
| ⚪ 灰色 | 空闲（无进程运行） |
| 🔴 红色 | 错误 / 崩溃 |

---

## 五、统一错误通道

所有模块的异常都走同一通道：

```
任何子进程 stderr
    ↓ 实时捕获
ErrorChannel.emit(source, level, message, detail)
    ├── 写入 error_channel.jsonl（持久化）
    ├── 内存缓冲区（最新200条）
    ├── 自动匹配常见解决方案
    └── 通知监听器
        ↓
托盘菜单 "错误日志中心" → 完整日志查看器
```

### 内置常见方案

| 错误 | 自动提示 |
|------|----------|
| `ModuleNotFoundError: PySide6` | `pip install pyside6` |
| `ModuleNotFoundError: openai` | `pip install openai` |
| `Address already in use` | 杀占用进程 / 换端口 |
| `Connection refused` | 先启动服务端 |
| `Timeout/timed out` | 检查网络 |
| `MemoryError` | 关窗口 / 重启 |
| `SyntaxError` | 检查最近修改 |

---

## 六、A/B 双实例自进化

```
守护程序
  ├── 启动 vA（端口 9001）
  ├── 启动 vB（端口 9002）
  │
  ├── vA 修改 vB 的代码 → 重启 vB
  ├── vB 修改 vA 的代码 → 重启 vA
  │
  ├── 对话通道（TCP JSON 行协议）
  │   ├── proposal / objection / evidence / agreement
  │   └── result / switch_req / heartbeat
  │
  └── 安全围栏
      ├── 代码审查（幅度检查、核心契约、自我修改）
      ├── 沙箱测试（语法、导入、回归）
      └── 7条不可变法则
```

---

## 七、核心原则

| 原则 | 说明 |
|------|------|
| **形神分离** | 规则本体（rules/）与执行载体（运行时内核）分离 |
| **五元素闭环** | 输入 → 中枢 → 执行 → 输出 → 归档，形成自指回路 |
| **差分进化** | 4维度量化感知偏差 → 主动触发进化 |
| **双生审查** | A 改 B、B 改 A，解决照镜子悖论 |
| **守护兜底** | 守护程序是信任锚点，一旦稳定永不修改 |
| **7条不可变法则** | 永不 exec()、不改自己、失败回滚等 |
