# 主窗口重构计划

## 目标
将 1097 行的单体 main_window.py 拆分为"骨架主窗口 + 独立面板"架构

## 具体任务

### 任务 1: 完善 ChatPanel（已有框架）
- [ ] 补全 ChatPanel 缺失的方法（_insert_bubble, _append_message, _rebuild_display, 流式渲染等）
- [ ] 添加 WorkerThread 管理能力
- [ ] 添加 EventFilter 支持 Enter 发送

### 任务 2: 完善 OutputPanel（已有框架）
- [ ] 补全 WorkflowProgressPanel 缺失部分
- [ ] 添加 ToolCallPanel（工具调用日志）

### 任务 3: 重写 MainWindow（骨架化）
- [ ] 使用 QSplitter 三栏布局：左侧文件浏览器 | 中间聊天 | 右侧输出面板
- [ ] 移除内联的聊天、设置、历史逻辑，委托给面板
- [ ] 保留：配置管理、agent 初始化、自动保存/恢复、欢迎语

### 任务 4: 测试验证
- [ ] 检查语法
- [ ] 确认所有功能完整
