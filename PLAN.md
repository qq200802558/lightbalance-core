# Plaw 开发计划

## 已完成

| Phase | 内容 | 状态 |
|:-----:|------|:----:|
| Phase 1-5 | 技能契约、解压器、状态注入、固化、错误处理 | ✅ |
| 修复轮 | reasoning_content 回传、重复气泡、LLM 多轮优化 | ✅ |
| 模板自学习 | save_template 工具 + LLM 自行判断保存 | ✅ |
| 参数化技能 | {city} 变量替换 + execute_skill 支持输入 | ✅ |
| HTML 预览壳 | QWebEngineView 面板 + __HTML__ 标记 | ✅ |

## 核心方向（铁律：一切符合 AI 工作特长）

### 优先级 1：CLI 模式 ✅ 已完成
- `python plaw.py "查天气"` → 流式文本输出
- `python plaw.py --json "查天气"` → 结构化 JSON
- `python plaw.py list-tools / list-skills / clear` → 管理命令
- 无 PySide6 依赖，纯 Python 标准库运行

### 优先级 2：技能自进化体系
- AI 通过 write_file / edit_file 独立管理所有技能文件
- 固化流程：LLM 判断 → 写 .skill.json → 下次 run_skill
- 模板积累：LLM 判断 → 调 save_template → 下次 0 token 命中
- 界面组件：LLM 写 skills/ui/*.html → 可选的展示壳加载

### 优先级 3：界面壳（可替换）
- 当前 PySide6 壳保留，但作为可选项
- CLI 是主力交互方式
- 后续可加 Web 壳、小程序壳、App 壳
- 核心逻辑与界面完全解耦

### 优先级 4：多设备适配
- 核心在 Windows / Linux / Mac 上一致运行
- 无界面模式：服务器 / NAS / 树莓派
- 轻量模式：手机 Termux
