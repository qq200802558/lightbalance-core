"""HTTP 服务器 — 提供 REST API 给前端面板消费"""
import os
import json
import threading
from flask import Flask, jsonify, request, send_from_directory

from .store import StateStore
from .tasks import TaskManager
from .events import EventBuffer
from .panels import PanelRegistry
from .models import Panel, to_dict

UI_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "skills", "ui")
os.makedirs(UI_DIR, exist_ok=True)

app = Flask(__name__, static_folder=UI_DIR, static_url_path="")

# 单例
_store = StateStore()
_tasks = TaskManager(_store)
_events = EventBuffer(_store)
_panels = PanelRegistry(_store)


# ── API: 状态摘要（供 LLM context 注入用） ──

def get_state_summary() -> str:
    """生成当前状态的文本摘要，供每轮 LLM 调用注入"""
    tasks = _tasks.list_all()
    events = _events.recent(5)
    panels = _panels.list_all()

    lines = []
    if tasks:
        for t in tasks:
            step_info = ""
            steps = getattr(t, "steps", [])
            if steps:
                running = [s for s in steps if s.get("status") == "running"]
                done = [s for s in steps if s.get("status") == "done"]
                if running:
                    step_info = f" → 当前: {running[0].get('name', '?')}"
                elif done:
                    step_info = f" ({len(done)}/{len(steps)} 步完成)"
            lines.append(f"  [{t.status}] {t.goal} ({t.progress}%){step_info}")
    else:
        lines.append("  (无活动任务)")

    if events:
        lines.append("  最近事件:")
        for e in events:
            lines.append(f"    {e.time} {e.type}: {e.detail}")

    active_panels = [p for p in panels if p.visible]
    if active_panels:
        lines.append("  活动面板: " + ", ".join(p.name for p in active_panels))

    return "\n".join(lines)


# ── API: Tasks ──

@app.route("/api/tasks", methods=["GET"])
def api_list_tasks():
    return jsonify([to_dict(t) for t in _tasks.list_all()])


@app.route("/api/tasks", methods=["POST"])
def api_create_task():
    data = request.get_json(force=True)
    t = _tasks.create(data.get("goal", ""), data.get("steps"))
    _events.push("task_create", t.goal, f"新任务开始")
    return jsonify(to_dict(t)), 201


@app.route("/api/tasks/<task_id>/advance", methods=["POST"])
def api_advance_task(task_id):
    data = request.get_json(force=True) or {}
    t = _tasks.advance_step(task_id, data.get("summary", ""))
    if not t:
        return jsonify({"error": "任务不存在"}), 404
    _events.push("step_done", t.goal, data.get("summary", ""))
    return jsonify(to_dict(t))


# ── API: Events ──

@app.route("/api/tasks/<task_id>/cancel", methods=["POST"])
def api_cancel_task(task_id):
    t = _tasks.cancel(task_id)
    if not t:
        return jsonify({"error": "任务不存在"}), 404
    _events.push("task_cancel", t.goal, "任务已取消")
    return jsonify(to_dict(t))


@app.route("/api/tasks/<task_id>", methods=["DELETE"])
def api_remove_task(task_id):
    ok = _tasks.remove(task_id)
    if not ok:
        return jsonify({"error": "任务不存在"}), 404
    _events.push("task_remove", task_id, "任务已删除")
    return jsonify({"ok": True})


@app.route("/api/tasks/clear", methods=["POST"])
def api_clear_tasks():
    count = _tasks.clear_all()
    _events.push("tasks_clear", "", f"已清除 {count} 个任务")
    return jsonify({"count": count})


@app.route("/api/events")
def api_list_events():
    return jsonify([to_dict(e) for e in _events.recent()])


# ── API: Panels ──

@app.route("/api/panels", methods=["GET"])
def api_list_panels():
    return jsonify([to_dict(p) for p in _panels.list_all()])


@app.route("/api/panels", methods=["POST"])
def api_register_panel():
    data = request.get_json(force=True)
    _panels.register(Panel(**data))
    return jsonify(data), 201


@app.route("/api/panels/<panel_id>/show", methods=["POST"])
def api_show_panel(panel_id):
    _panels.set_visible(panel_id, True)
    return jsonify({"ok": True})


@app.route("/api/panels/<panel_id>/hide", methods=["POST"])
def api_hide_panel(panel_id):
    _panels.set_visible(panel_id, False)
    return jsonify({"ok": True})


# ── API: 状态摘要（LLM 轮询用） ──

@app.route("/api/status")
def api_status():
    return jsonify({
        "summary": get_state_summary(),
        "tasks": [to_dict(t) for t in _tasks.list_all()],
        "events": [to_dict(e) for e in _events.recent(10)],
        "panels": [to_dict(p) for p in _panels.list_all()],
    })


# ── 静态文件 ──

@app.route("/")
def index():
    return send_from_directory(UI_DIR, "layout.html")


# ── 启动 ──

def start_server(host="127.0.0.1", port=5173, debug=False):
    """在后台线程启动 Flask"""
    _events.push("system", "状态总线", "HTTP 服务器启动")
    thread = threading.Thread(
        target=app.run,
        kwargs={"host": host, "port": port, "debug": debug, "use_reloader": False},
        daemon=True,
    )
    thread.start()
    return thread
