#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""系统状态面板 - 显示本地时间、系统信息、硬盘、网络、CPU状态等"""

import sys
import os
import platform
import socket
import psutil
from datetime import datetime
from typing import Dict, Any

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QGridLayout, QGroupBox, QProgressBar, QPushButton,
    QScrollArea, QSizePolicy
)
from PySide6.QtCore import Qt, QTimer, Signal, Slot
from PySide6.QtGui import QFont, QColor
from core.five_elements.prompt_builder import LocalSystemStatus


class SystemStatusPanel(QWidget):
    """系统状态面板"""

    time_sync_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
        self._init_timer()

    def _init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # 滚动区域
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll_content = QWidget()
        self._scroll_layout = QVBoxLayout(scroll_content)
        self._scroll_layout.setSpacing(8)
        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)

        # 时间信息组
        self._create_time_group()

        # 系统信息组
        self._create_system_info_group()

        # CPU信息组
        self._create_cpu_group()

        # 内存信息组
        self._create_memory_group()

        # 硬盘信息组
        self._create_disk_group()

        # 网络信息组
        self._create_network_group()

        self._scroll_layout.addStretch()

        # 更新样式
        self._update_style()

    def _update_style(self):
        """更新样式 - 适配浅色背景"""
        self.setStyleSheet("""
            SystemStatusPanel {
                background-color: #ffffff;
            }
            QGroupBox {
                color: #1e1e2e;
                font-size: 14px;
                font-weight: bold;
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                margin-top: 10px;
                padding-top: 10px;
                background-color: #fafafa;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 8px 0 8px;
                color: #1e1e2e;
                background-color: #fafafa;
            }
            QLabel {
                color: #1e1e2e;
                font-size: 13px;
            }
            QLabel#status_label {
                color: #22c55e;
                font-size: 13px;
                font-weight: bold;
            }
            QLabel#title_label {
                color: #1e1e2e;
                font-size: 13px;
                font-weight: 600;
            }
            QLabel#value_label {
                color: #3b82f6;
                font-size: 13px;
                font-weight: bold;
            }
            QProgressBar {
                border: 2px solid #e0e0e0;
                border-radius: 4px;
                text-align: center;
                background-color: #f0f0f0;
                height: 20px;
                color: #1e1e2e;
                font-weight: bold;
                font-size: 12px;
            }
            QProgressBar::chunk {
                background-color: #3b82f6;
                border-radius: 2px;
            }
            QPushButton {
                background-color: #3b82f6;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 6px 16px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #2563eb;
            }
        """)

    def _create_time_group(self):
        """创建时间信息组"""
        group = QGroupBox("🕐 时间信息")
        layout = QVBoxLayout(group)
        layout.setSpacing(4)

        # 本地时间
        time_row = QHBoxLayout()
        time_row.addWidget(QLabel("本地时间:", objectName="title_label"))
        self._local_time_label = QLabel("--:--:--", objectName="value_label")
        time_row.addWidget(self._local_time_label)
        time_row.addStretch()
        layout.addLayout(time_row)

        # 日期
        date_row = QHBoxLayout()
        date_row.addWidget(QLabel("当前日期:", objectName="title_label"))
        self._local_date_label = QLabel("----年--月--日", objectName="value_label")
        date_row.addWidget(self._local_date_label)
        date_row.addStretch()
        layout.addLayout(date_row)

        # 同步状态（换行显示）
        status_row = QHBoxLayout()
        status_row.addWidget(QLabel("同步状态:", objectName="title_label"))
        self._sync_status_label = QLabel("未同步", objectName="status_label")
        self._sync_status_label.setStyleSheet("color: #ef4444; font-size: 13px; font-weight: bold;")
        self._sync_status_label.setWordWrap(True)
        status_row.addWidget(self._sync_status_label)
        status_row.addStretch()
        layout.addLayout(status_row)

        # 同步按钮（单独一行）
        btn_row = QHBoxLayout()
        self._sync_btn = QPushButton("同步网络时间")
        self._sync_btn.setStyleSheet("""
            QPushButton {
                background-color: #ef4444;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 6px 16px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #dc2626;
            }
        """)
        self._sync_btn.clicked.connect(self.time_sync_requested.emit)
        btn_row.addWidget(self._sync_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self._scroll_layout.addWidget(group)

    def _create_system_info_group(self):
        """创建系统信息组"""
        group = QGroupBox("💻 系统信息")
        layout = QGridLayout(group)
        layout.setSpacing(4)
        layout.setHorizontalSpacing(16)

        # 操作系统
        layout.addWidget(QLabel("操作系统:", objectName="title_label"), 0, 0)
        self._os_label = QLabel(self._get_os_info(), objectName="value_label")
        layout.addWidget(self._os_label, 0, 1)

        # 主机名
        layout.addWidget(QLabel("主机名:", objectName="title_label"), 1, 0)
        self._hostname_label = QLabel(socket.gethostname(), objectName="value_label")
        layout.addWidget(self._hostname_label, 1, 1)

        # Python版本
        layout.addWidget(QLabel("Python版本:", objectName="title_label"), 2, 0)
        self._python_label = QLabel(f"Python {platform.python_version()}", objectName="value_label")
        layout.addWidget(self._python_label, 2, 1)

        # 架构
        layout.addWidget(QLabel("系统架构:", objectName="title_label"), 3, 0)
        self._arch_label = QLabel(platform.machine(), objectName="value_label")
        layout.addWidget(self._arch_label, 3, 1)

        self._scroll_layout.addWidget(group)

    def _create_cpu_group(self):
        """创建CPU信息组"""
        group = QGroupBox("⚡ CPU状态")
        layout = QVBoxLayout(group)
        layout.setSpacing(4)

        # CPU使用率
        cpu_row = QHBoxLayout()
        cpu_row.addWidget(QLabel("总使用率:", objectName="title_label"))
        self._cpu_usage_label = QLabel("0%", objectName="value_label")
        cpu_row.addWidget(self._cpu_usage_label)
        cpu_row.addStretch()
        layout.addLayout(cpu_row)

        self._cpu_progress = QProgressBar()
        self._cpu_progress.setMaximum(100)
        self._cpu_progress.setValue(0)
        layout.addWidget(self._cpu_progress)

        # CPU核心数
        cores_row = QHBoxLayout()
        cores_row.addWidget(QLabel("核心数:", objectName="title_label"))
        self._cores_label = QLabel(f"{psutil.cpu_count(logical=True)} 线程", objectName="value_label")
        cores_row.addWidget(self._cores_label)
        cores_row.addStretch()
        layout.addLayout(cores_row)

        self._scroll_layout.addWidget(group)

    def _create_memory_group(self):
        """创建内存信息组"""
        group = QGroupBox("🧠 内存状态")
        layout = QVBoxLayout(group)
        layout.setSpacing(4)

        # 内存使用率
        mem_row = QHBoxLayout()
        mem_row.addWidget(QLabel("内存使用率:", objectName="title_label"))
        self._mem_usage_label = QLabel("0%", objectName="value_label")
        mem_row.addWidget(self._mem_usage_label)
        mem_row.addStretch()
        layout.addLayout(mem_row)

        self._mem_progress = QProgressBar()
        self._mem_progress.setMaximum(100)
        self._mem_progress.setValue(0)
        layout.addWidget(self._mem_progress)

        # 内存详细信息
        mem_detail_row = QHBoxLayout()
        mem_detail_row.addWidget(QLabel("已用/总计:", objectName="title_label"))
        self._mem_detail_label = QLabel("0 GB / 0 GB", objectName="value_label")
        mem_detail_row.addWidget(self._mem_detail_label)
        mem_detail_row.addStretch()
        layout.addLayout(mem_detail_row)

        self._scroll_layout.addWidget(group)

    def _create_disk_group(self):
        """创建硬盘信息组"""
        group = QGroupBox("💾 硬盘状态")
        layout = QVBoxLayout(group)
        layout.setSpacing(4)

        # 创建磁盘容器
        self._disk_container = QWidget()
        self._disk_layout = QVBoxLayout(self._disk_container)
        self._disk_layout.setSpacing(6)
        self._disk_layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._disk_container)

        self._scroll_layout.addWidget(group)

    def _create_network_group(self):
        """创建网络信息组"""
        group = QGroupBox("🌐 网络状态")
        layout = QVBoxLayout(group)
        layout.setSpacing(4)

        # 网络连接状态
        net_row = QHBoxLayout()
        net_row.addWidget(QLabel("网络状态:", objectName="title_label"))
        self._network_status_label = QLabel("检测中...", objectName="value_label")
        net_row.addWidget(self._network_status_label)
        net_row.addStretch()
        layout.addLayout(net_row)

        # IP地址
        ip_row = QHBoxLayout()
        ip_row.addWidget(QLabel("本机IP:", objectName="title_label"))
        self._ip_label = QLabel(self._get_local_ip(), objectName="value_label")
        ip_row.addWidget(self._ip_label)
        ip_row.addStretch()
        layout.addLayout(ip_row)

        # 网络流量
        flow_row = QHBoxLayout()
        flow_row.addWidget(QLabel("上行/下行:", objectName="title_label"))
        self._flow_label = QLabel("0 KB / 0 KB", objectName="value_label")
        flow_row.addWidget(self._flow_label)
        flow_row.addStretch()
        layout.addLayout(flow_row)

        self._scroll_layout.addWidget(group)

    def _get_os_info(self) -> str:
        """获取操作系统信息"""
        try:
            if platform.system() == "Windows":
                return f"Windows {platform.release()}"
            elif platform.system() == "Darwin":
                return f"macOS {platform.mac_ver()[0]}"
            elif platform.system() == "Linux":
                try:
                    import distro
                    return distro.name(pretty=True)
                except ImportError:
                    return f"Linux {platform.release()}"
            else:
                return platform.system()
        except:
            return platform.system()

    def _get_local_ip(self) -> str:
        """获取本机IP地址"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "127.0.0.1"

    def _init_timer(self):
        """初始化定时器"""
        # 快速刷新（1秒）
        self._fast_timer = QTimer()
        self._fast_timer.timeout.connect(self._update_fast)
        self._fast_timer.start(1000)

        # 慢速刷新（5秒）
        self._slow_timer = QTimer()
        self._slow_timer.timeout.connect(self._update_slow)
        self._slow_timer.start(5000)

        # 上一次的网络流量
        self._last_net_io = psutil.net_io_counters()
        self._last_net_time = datetime.now()

        # 立即更新
        self._update_fast()
        self._update_slow()

    @Slot()
    def _update_fast(self):
        """快速更新（时间、CPU等）"""
        now = datetime.now()
        self._local_time_label.setText(now.strftime("%H:%M:%S"))
        self._local_date_label.setText(now.strftime("%Y年%m月%d日"))

        cpu_percent = psutil.cpu_percent(interval=None)
        self._cpu_usage_label.setText(f"{cpu_percent:.1f}%")
        self._cpu_progress.setValue(int(cpu_percent))

        mem = psutil.virtual_memory()
        self._mem_usage_label.setText(f"{mem.percent:.1f}%")
        self._mem_progress.setValue(int(mem.percent))
        used_gb = mem.used / (1024**3)
        total_gb = mem.total / (1024**3)
        self._mem_detail_label.setText(f"{used_gb:.1f} GB / {total_gb:.1f} GB")

        self._update_network_flow()

        LocalSystemStatus.get_instance().update({
            "cpu_percent": cpu_percent,
            "memory_percent": mem.percent,
            "memory_used_gb": used_gb,
            "memory_total_gb": total_gb,
            "last_update": now.strftime("%Y-%m-%d %H:%M:%S")
        })

    @Slot()
    def _update_slow(self):
        """慢速更新（硬盘、网络状态等）"""
        self._update_disks()
        self._update_network_status()

        try:
            partitions = psutil.disk_partitions()
            total_disk_used_tb = 0.0
            total_disk_total_tb = 0.0
            max_disk_percent = 0.0

            for part in partitions:
                if 'cdrom' in part.opts or part.fstype == '':
                    continue
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                    used_tb = usage.used / (1024**4)
                    total_tb = usage.total / (1024**4)
                    total_disk_used_tb += used_tb
                    total_disk_total_tb += total_tb
                    if usage.percent > max_disk_percent:
                        max_disk_percent = usage.percent
                except:
                    continue

            network_status_text = self._network_status_label.text()
            local_ip = self._ip_label.text() if hasattr(self, '_ip_label') else "127.0.0.1"
            flow_text = self._flow_label.text() if hasattr(self, '_flow_label') else "0 KB / 0 KB"

            upload_kb = 0.0
            download_kb = 0.0
            try:
                current = psutil.net_io_counters()
                delta_sent = current.bytes_sent - self._last_net_io.bytes_sent
                delta_recv = current.bytes_recv - self._last_net_io.bytes_recv
                delta_seconds = (datetime.now() - self._last_net_time).total_seconds()
                if delta_seconds > 0:
                    upload_kb = delta_sent / delta_seconds / 1024
                    download_kb = delta_recv / delta_seconds / 1024
            except:
                pass

            status = LocalSystemStatus.get_instance()
            status.update({
                "disk_percent": max_disk_percent,
                "disk_used_tb": total_disk_used_tb,
                "disk_total_tb": total_disk_total_tb,
                "network_status": "已连接" if "✅" in network_status_text else "未连接",
                "local_ip": local_ip,
                "upload_speed_kb": upload_kb,
                "download_speed_kb": download_kb,
                "os_info": self._get_os_info(),
                "hostname": platform.node()
            })
        except Exception as e:
            pass

    def _update_disks(self):
        """更新磁盘信息"""
        # 清空现有磁盘控件
        while self._disk_layout.count():
            item = self._disk_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # 获取磁盘分区
        try:
            partitions = psutil.disk_partitions()
            for part in partitions:
                if 'cdrom' in part.opts or part.fstype == '':
                    continue

                try:
                    usage = psutil.disk_usage(part.mountpoint)
                except:
                    continue

                # 创建磁盘行
                disk_row = QWidget()
                disk_layout = QVBoxLayout(disk_row)
                disk_layout.setContentsMargins(0, 4, 0, 4)
                disk_layout.setSpacing(2)

                # 磁盘名称和使用率
                name_row = QHBoxLayout()
                name_row.addWidget(QLabel(f"{part.device} ({part.mountpoint}):", objectName="title_label"))
                usage_label = QLabel(f"{usage.percent:.1f}%", objectName="value_label")
                name_row.addWidget(usage_label)
                name_row.addStretch()
                disk_layout.addLayout(name_row)

                # 进度条
                progress = QProgressBar()
                progress.setMaximum(100)
                progress.setValue(int(usage.percent))
                progress.setStyleSheet("""
                    QProgressBar {
                        border: 2px solid #e0e0e0;
                        border-radius: 4px;
                        text-align: center;
                        background-color: #f0f0f0;
                        height: 16px;
                        color: #1e1e2e;
                        font-weight: bold;
                        font-size: 11px;
                    }
                    QProgressBar::chunk {
                        background-color: #3b82f6;
                        border-radius: 2px;
                    }
                """)
                disk_layout.addWidget(progress)

                # 详细信息
                used_gb = usage.used / (1024**3)
                total_gb = usage.total / (1024**3)
                detail_label = QLabel(f"已用: {used_gb:.1f} GB / 总计: {total_gb:.1f} GB")
                detail_label.setStyleSheet("color: #666666; font-size: 12px;")
                disk_layout.addWidget(detail_label)

                self._disk_layout.addWidget(disk_row)
        except:
            pass

    def _update_network_status(self):
        """更新网络状态"""
        try:
            # 测试网络连接
            sock = socket.create_connection(("8.8.8.8", 53), timeout=2)
            sock.close()
            self._network_status_label.setText("✅ 已连接")
            self._network_status_label.setStyleSheet("color: #22c55e; font-size: 13px; font-weight: bold;")
        except:
            self._network_status_label.setText("❌ 未连接")
            self._network_status_label.setStyleSheet("color: #ef4444; font-size: 13px; font-weight: bold;")

    def _update_network_flow(self):
        """更新网络流量"""
        try:
            current = psutil.net_io_counters()
            current_time = datetime.now()

            delta_bytes_sent = current.bytes_sent - self._last_net_io.bytes_sent
            delta_bytes_recv = current.bytes_recv - self._last_net_io.bytes_recv
            delta_seconds = (current_time - self._last_net_time).total_seconds()

            if delta_seconds > 0:
                sent_kb_s = delta_bytes_sent / delta_seconds / 1024
                recv_kb_s = delta_bytes_recv / delta_seconds / 1024

                if sent_kb_s >= 1024:
                    sent_str = f"{sent_kb_s / 1024:.2f} MB/s"
                else:
                    sent_str = f"{sent_kb_s:.2f} KB/s"

                if recv_kb_s >= 1024:
                    recv_str = f"{recv_kb_s / 1024:.2f} MB/s"
                else:
                    recv_str = f"{recv_kb_s:.2f} KB/s"

                self._flow_label.setText(f"↑ {sent_str} / ↓ {recv_str}")

            self._last_net_io = current
            self._last_net_time = current_time
        except:
            pass

    def set_time_sync_status(self, status: str, success: bool = False):
        """设置时间同步状态"""
        self._sync_status_label.setText(status)
        LocalSystemStatus.get_instance().update({"time_synced": success})

        if success:
            # 同步成功：绿色
            self._sync_status_label.setStyleSheet("color: #22c55e; font-size: 13px; font-weight: bold;")
            self._sync_btn.setStyleSheet("""
                QPushButton {
                    background-color: #22c55e;
                    color: white;
                    border: none;
                    border-radius: 6px;
                    padding: 6px 16px;
                    font-size: 12px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #16a34a;
                }
            """)
        else:
            # 同步失败或未同步：红色
            self._sync_status_label.setStyleSheet("color: #ef4444; font-size: 13px; font-weight: bold;")
            self._sync_btn.setStyleSheet("""
                QPushButton {
                    background-color: #ef4444;
                    color: white;
                    border: none;
                    border-radius: 6px;
                    padding: 6px 16px;
                    font-size: 12px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #dc2626;
                }
            """)