"""远程操作工具 — SSH/SCP 远程操控 + WSL2 本地子系统"""

import subprocess
import os
import re
from core.tools import register_tool


def _ssh_cmd(host: str, username: str = None, port: int = 22) -> list:
    """构建 SSH 基础命令"""
    cmd = ["ssh", "-o", "ConnectTimeout=10", "-o", "StrictHostKeyChecking=no"]
    if port != 22:
        cmd += ["-p", str(port)]
    target = f"{username}@{host}" if username else host
    cmd.append(target)
    return cmd


def _decode_wsl_output(data: bytes) -> str:
    """WSL 输出可能是 UTF-16-LE 编码（Windows 特性），自动检测解码"""
    if len(data) >= 2 and data[:2] == b"\xff\xfe":
        # UTF-16 LE BOM
        return data.decode("utf-16-le", errors="replace")
    # 检查是否包含大量 \x00（UTF-16-LE 无 BOM 的特征）
    if len(data) > 4 and data.count(b"\x00") > len(data) * 0.3:
        try:
            return data.decode("utf-16-le", errors="replace")
        except Exception:
            pass
    return data.decode("utf-8", errors="replace")


def _get_wsl_distro() -> str:
    """自动检测默认 WSL 发行版名称（处理 UTF-16 输出）"""
    try:
        result = subprocess.run(
            ["wsl", "--list", "--verbose"],
            capture_output=True, timeout=10,
        )
        text = _decode_wsl_output(result.stdout)
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("NAME"):
                continue
            parts = line.split()
            if parts:
                name = parts[0].replace("*", "").strip()
                if name:
                    return name
    except Exception:
        pass
    return "Ubuntu-22.04"


def run_wsl_command(command: str, distro: str = None) -> str:
    """在 WSL2 Linux 子系统中执行命令（无需 SSH）

    WSL2 是 Windows 内置的 Linux 子系统，本机即可直接操作。
    文件路径映射：Windows 的 C:\\Users\\xxx\\Desktop → /mnt/c/Users/xxx/Desktop

    参数:
        command: 要在 WSL 中执行的 Linux shell 命令
        distro: WSL 发行版名称（如 Ubuntu-22.04），不填则自动检测
    """
    distro = distro or _get_wsl_distro()
    cmd = ["wsl", "-d", distro, "bash", "-c", command]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=300)
        stdout = _decode_wsl_output(result.stdout)
        stderr = _decode_wsl_output(result.stderr)
        output_parts = []
        if stdout.strip():
            output_parts.append(stdout.strip())
        if stderr.strip():
            output_parts.append(f"[stderr]\n{stderr.strip()}")
        if result.returncode != 0:
            output_parts.insert(0, f"❌ WSL 退出码: {result.returncode}")
        return "\n".join(output_parts) if output_parts else "(无输出)"
    except subprocess.TimeoutExpired:
        return "❌ WSL 命令超时（300 秒）"
    except FileNotFoundError:
        return "❌ 未找到 wsl 命令，请安装 WSL (wsl --install)"
    except Exception as e:
        return f"❌ WSL 执行失败: {e}"


def wsl_copy_to(source: str, target: str, distro: str = None) -> str:
    """将 Windows 本机文件/目录复制到 WSL2 Linux 子系统中

    WSL2 自动挂载 Windows 盘符到 /mnt/ 目录。
    例如 C:\\Users\\logg\\Desktop 在 WSL 中为 /mnt/c/Users/logg/Desktop

    参数:
        source: Windows 本机路径
        target: WSL 中的目标路径（如 ~/plaw）
        distro: WSL 发行版名称，不填则自动检测
    """
    if not os.path.exists(source):
        return f"❌ 本地路径不存在: {source}"

    distro = distro or _get_wsl_distro()
    abs_source = os.path.abspath(source)
    drive = abs_source[0].lower()
    wsl_path = "/mnt/" + drive + abs_source[2:].replace("\\", "/")

    bash_cmd = f"cp -r '{wsl_path}' '{target}'"
    cmd = ["wsl", "-d", distro, "bash", "-c", bash_cmd]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=300)
        stderr = _decode_wsl_output(result.stderr)
        if result.returncode == 0:
            return f"✅ 已复制: {source} → WSL:{target}"
        return f"❌ 复制失败: {stderr.strip() or '未知错误'}"
    except subprocess.TimeoutExpired:
        return "❌ 复制超时（300 秒）"
    except FileNotFoundError:
        return "❌ 未找到 wsl 命令"
    except Exception as e:
        return f"❌ 复制失败: {e}"


def run_remote_command(host: str, command: str, username: str = None, port: int = 22) -> str:
    """在远程主机上执行命令（通过 SSH），返回命令输出

    参数:
        host: 远程主机 IP 或域名
        command: 要执行的命令
        username: SSH 用户名，不填则使用当前系统用户名
        port: SSH 端口，默认 22
    """
    cmd = _ssh_cmd(host, username, port) + [command]
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=120,
        )
        output_parts = []
        if result.stdout.strip():
            output_parts.append(result.stdout.strip())
        if result.stderr.strip():
            output_parts.append(f"[stderr]\n{result.stderr.strip()}")
        if result.returncode != 0:
            output_parts.insert(0, f"❌ 退出码: {result.returncode}")
        return "\n".join(output_parts) if output_parts else "(无输出)"
    except subprocess.TimeoutExpired:
        return "❌ SSH 连接超时（120 秒）"
    except FileNotFoundError:
        return "❌ 未找到 ssh 命令，请安装 OpenSSH Client"
    except Exception as e:
        return f"❌ SSH 执行失败: {e}"


def scp_file(host: str, source: str, target: str, username: str = None, port: int = 22) -> str:
    """通过 SCP 传输文件到远程主机

    参数:
        host: 远程主机 IP 或域名
        source: 本地文件路径
        target: 远程目标路径
        username: SSH 用户名，不填则使用当前系统用户名
        port: SSH 端口，默认 22
    """
    if not os.path.isfile(source) and not os.path.isdir(source):
        return f"❌ 本地路径不存在: {source}"

    cmd = ["scp", "-o", "ConnectTimeout=10", "-o", "StrictHostKeyChecking=no"]
    if port != 22:
        cmd += ["-P", str(port)]

    target_host = f"{username}@{host}" if username else host
    cmd += [source, f"{target_host}:{target}"]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode == 0:
            return f"✅ 已传输: {source} → {host}:{target}"
        error_msg = result.stderr.strip() or result.stdout.strip() or "未知错误"
        return f"❌ SCP 传输失败: {error_msg}"
    except subprocess.TimeoutExpired:
        return "❌ SCP 传输超时（300 秒）"
    except FileNotFoundError:
        return "❌ 未找到 scp 命令，请安装 OpenSSH Client"
    except Exception as e:
        return f"❌ SCP 传输失败: {e}"


# ── 注册工具 ──

register_tool("run_wsl_command",
    "在 Windows WSL2 Linux 子系统中执行 Linux shell 命令。"
    "无需 SSH，本机直接执行。WSL 中 Windows 路径映射为 /mnt/c/xxx。"
    "适合在 Windows 上需要执行 Linux 命令的场景。",
    {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "要在 WSL Linux 中执行的 shell 命令",
            },
            "distro": {
                "type": "string",
                "description": "WSL 发行版名称，不填则自动检测（如 Ubuntu-22.04）",
            },
        },
        "required": ["command"],
    },
)

register_tool("wsl_copy_to",
    "将 Windows 本机文件/目录复制到 WSL2 Linux 子系统中。"
    "利用 WSL 的 /mnt/c/ 自动挂载机制，无需 SSH 即可传文件。",
    {
        "type": "object",
        "properties": {
            "source": {
                "type": "string",
                "description": "Windows 本机文件或目录路径",
            },
            "target": {
                "type": "string",
                "description": "WSL 中的目标路径，如 ~/plaw",
            },
            "distro": {
                "type": "string",
                "description": "WSL 发行版名称，不填则自动检测",
            },
        },
        "required": ["source", "target"],
    },
)

register_tool("run_remote_command",
    "在远程 Linux 主机上执行命令（通过 SSH）。支持任意 shell 命令，"
    "返回标准输出和错误输出。需要目标主机已配置 SSH 服务。"
    "认证优先使用 SSH 密钥（~/.ssh/id_rsa），也可用密码（需系统交互）。",
    {
        "type": "object",
        "properties": {
            "host": {
                "type": "string",
                "description": "远程主机的 IP 地址或域名",
            },
            "command": {
                "type": "string",
                "description": "要远程执行的 shell 命令",
            },
            "username": {
                "type": "string",
                "description": "SSH 登录用户名，不填则使用当前系统用户名",
            },
            "port": {
                "type": "integer",
                "description": "SSH 端口号，默认 22",
                "default": 22,
            },
        },
        "required": ["host", "command"],
    },
)

register_tool("scp_file",
    "通过 SCP 将本地文件或目录传输到远程主机。支持单个文件和整个目录。"
    "适合用于部署代码、传输资源等场景。",
    {
        "type": "object",
        "properties": {
            "host": {
                "type": "string",
                "description": "远程主机的 IP 地址或域名",
            },
            "source": {
                "type": "string",
                "description": "本地文件或目录的路径",
            },
            "target": {
                "type": "string",
                "description": "远程目标路径",
            },
            "username": {
                "type": "string",
                "description": "SSH 登录用户名，不填则使用当前系统用户名",
            },
            "port": {
                "type": "integer",
                "description": "SSH 端口号，默认 22",
                "default": 22,
            },
        },
        "required": ["host", "source", "target"],
    },
)
