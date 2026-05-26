"""进程管理器 — 子进程生命周期管理 + 心跳检测"""

import os
import sys
import json
import time
import subprocess
import signal
from datetime import datetime

GUARDIAN_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(GUARDIAN_DIR)
STATE_FILE = os.path.join(GUARDIAN_DIR, "state.json")
REQUEST_FILE = os.path.join(GUARDIAN_DIR, "request.json")


def load_config():
    with open(os.path.join(GUARDIAN_DIR, "config.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def save_state(state: dict):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def load_state() -> dict:
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"instances": {}, "crash_count": 0, "switch_count": 0}


def read_request() -> dict:
    """读取主应用发送的请求，读完即删"""
    try:
        with open(REQUEST_FILE, "r", encoding="utf-8") as f:
            req = json.load(f)
        os.remove(REQUEST_FILE)
        return req
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def write_request(data: dict):
    """写入请求（供主应用调用）"""
    os.makedirs(os.path.dirname(REQUEST_FILE), exist_ok=True)
    with open(REQUEST_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


class ProcessManager:
    """进程生命周期管理"""

    def __init__(self):
        self.cfg = load_config()
        self.processes: dict[str, subprocess.Popen] = {}
        self.crash_count = load_state().get("crash_count", 0)
        self.max_crash = self.cfg.get("max_crash_count", 3)

    def launch(self, version_id: str) -> bool:
        """启动指定版本的子进程"""
        entry = os.path.join(ROOT, "releases", version_id, "app", "chat_app.py")
        if not os.path.isfile(entry):
            entry = os.path.join(ROOT, "app", "chat_app.py")

        env = os.environ.copy()
        env["INSTANCE_ID"] = version_id
        env["PEER_PORT"] = str(self.cfg.get("dialogue_port", 9001))

        try:
            proc = subprocess.Popen(
                [sys.executable, entry, "--instance", version_id],
                cwd=ROOT,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            self.processes[version_id] = proc
            return True
        except Exception as e:
            print(f"[guardian] 启动 {version_id} 失败: {e}")
            return False

    def check_heartbeat(self, version_id: str) -> bool:
        """检查实例是否存活"""
        state = load_state()
        instances = state.get("instances", {})
        info = instances.get(version_id, {})
        last_hb = info.get("last_heartbeat", 0)

        proc = self.processes.get(version_id)
        if proc and proc.poll() is not None:
            return False

        timeout = self.cfg.get("heartbeat_timeout_seconds", 30)
        if time.time() - last_hb > timeout:
            return False

        return True

    def terminate(self, version_id: str):
        """终止实例"""
        proc = self.processes.get(version_id)
        if proc and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        self.processes.pop(version_id, None)

    def terminate_all(self):
        """终止所有实例"""
        for vid in list(self.processes.keys()):
            self.terminate(vid)

    def recover(self, failed_version: str) -> str:
        """崩溃恢复策略"""
        self.crash_count += 1
        state = load_state()
        state["crash_count"] = self.crash_count
        save_state(state)

        if self.crash_count >= self.max_crash:
            return "need_intervention"

        other = "vB" if failed_version == "vA" else "vA"
        cfg = load_config()
        instances = cfg.get("instances", ["vA", "vB"])

        # 尝试重启失败的实例
        print(f"[guardian] 尝试重启 {failed_version}...")
        if self.launch(failed_version):
            time.sleep(3)
            if self.check_heartbeat(failed_version):
                self.crash_count = 0
                state = load_state()
                state["crash_count"] = 0
                save_state(state)
                return "restarted"

        # 尝试切换到另一个版本
        for alt in instances:
            if alt != failed_version:
                print(f"[guardian] 尝试切换到 {alt}...")
                if self.launch(alt):
                    time.sleep(3)
                    if self.check_heartbeat(alt):
                        cfg["active_version"] = alt
                        with open(os.path.join(GUARDIAN_DIR, "config.json"), "w", encoding="utf-8") as f:
                            json.dump(cfg, f, indent=2)
                        self.crash_count = 0
                        state = load_state()
                        state["crash_count"] = 0
                        save_state(state)
                        return "switched"

        return "all_failed"
