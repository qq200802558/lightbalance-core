#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""网络时间同步工具 - 支持 Windows 7-10 的系统时间同步"""

import sys
import os
import time
import socket
import struct
import platform
import subprocess
from datetime import datetime, timezone
from typing import Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class TimeSyncManager:
    """网络时间同步管理器"""

    NTP_SERVERS = [
        "ntp.aliyun.com",
        "ntp1.aliyun.com",
        "ntp2.aliyun.com",
        "cn.ntp.org.cn",
        "ntp.tencent.com",
        "time.windows.com",
    ]

    NTP_PORT = 123
    NTP_DELTA = 2208988800  # 1900年到1970年的秒数

    HTTP_TIME_SERVERS = [
        "https://timeapi.io/api/Time/current/zone?timeZone=Asia/Shanghai",
        "http://worldtimeapi.org/api/timezone/Asia/Shanghai",
    ]

    def __init__(self):
        self._is_windows = platform.system() == "Windows"

    def get_network_time(self, server: Optional[str] = None) -> Optional[datetime]:
        """从NTP服务器获取网络时间，失败则尝试HTTP接口"""
        servers = [server] if server else self.NTP_SERVERS

        for ntp_server in servers:
            try:
                logger.info(f"尝试从 NTP {ntp_server} 获取时间...")
                dt = self._query_ntp_server(ntp_server)
                if dt:
                    logger.info(f"从 NTP {ntp_server} 获取时间成功: {dt}")
                    return dt
            except Exception as e:
                logger.warning(f"从 NTP {ntp_server} 获取时间失败: {e}")
                continue

        logger.warning("NTP服务器全部失败，尝试HTTP时间接口...")
        return self._get_time_via_http()

    def _query_ntp_server(self, server: str) -> Optional[datetime]:
        """使用简化NTP请求查询单个服务器"""
        client = None
        try:
            client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            client.settimeout(5)

            # RFC 2030 简化请求包：48字节，模式3（客户端）
            # 第一个字节：LI=0, Version=3, Mode=3 -> 0x1b
            req_data = b'\x1b' + 47 * b'\x00'

            client.sendto(req_data, (server, self.NTP_PORT))
            resp, _ = client.recvfrom(1024)

            if len(resp) < 48:
                raise Exception(f"响应长度不足: {len(resp)} 字节")

            # 从字节40-47读取Transmit Timestamp (整数部分和小数部分)
            int_part, frac_part = struct.unpack('!II', resp[40:48])
            ntp_time = int_part - self.NTP_DELTA + frac_part / 2**32

            dt = datetime.fromtimestamp(ntp_time, tz=timezone.utc)
            return dt

        except socket.timeout:
            raise Exception("连接超时")
        except socket.gaierror:
            raise Exception("域名解析失败")
        except Exception as e:
            raise Exception(f"网络错误: {e}")
        finally:
            if client:
                client.close()

    def _get_time_via_http(self) -> Optional[datetime]:
        """通过HTTP接口获取时间（备选方案）"""
        import requests

        for url in self.HTTP_TIME_SERVERS:
            try:
                logger.info(f"尝试从 HTTP {url} 获取时间...")
                headers = {'User-Agent': 'Mozilla/5.0'}
                response = requests.get(url, timeout=5, headers=headers)
                response.raise_for_status()
                data = response.json()

                if 'dateTime' in data:
                    dt_str = data['dateTime'].replace('Z', '+00:00')
                    dt = datetime.fromisoformat(dt_str).astimezone(timezone.utc)
                    logger.info(f"从 HTTP 获取时间成功: {dt}")
                    return dt
                elif 'datetime' in data:
                    dt_str = data['datetime']
                    dt = datetime.fromisoformat(dt_str).astimezone(timezone.utc)
                    logger.info(f"从 HTTP 获取时间成功: {dt}")
                    return dt

            except Exception as e:
                logger.warning(f"从 HTTP {url} 获取时间失败: {e}")
                continue

        logger.error("所有HTTP时间接口都无法访问")
        return None

    def set_system_time(self, dt: datetime) -> Tuple[bool, str]:
        """设置系统时间"""
        if not self._is_windows:
            return False, "仅支持Windows系统"

        try:
            if dt.tzinfo is None:
                dt = dt.astimezone()
            else:
                dt = dt.astimezone()

            date_str = dt.strftime("%Y-%m-%d")
            time_str = dt.strftime("%H:%M:%S")

            logger.info(f"尝试设置系统时间: {date_str} {time_str}")

            # 方法1: Windows API
            success, msg = self._set_time_windows_api(dt)
            if success:
                return True, f"系统时间已设置为 {date_str} {time_str}"

            # 方法2: cmd命令
            success, msg = self._set_time_cmd(date_str, time_str)
            if success:
                return True, f"系统时间已设置为 {date_str} {time_str}"

            # 方法3: PowerShell
            success, msg = self._set_time_powershell(date_str, time_str)
            if success:
                return True, f"系统时间已设置为 {date_str} {time_str}"

            return False, f"设置系统时间失败，请以管理员身份运行程序: {msg}"

        except Exception as e:
            logger.error(f"设置系统时间异常: {e}")
            return False, f"设置系统时间异常: {e}"

    def _set_time_windows_api(self, dt: datetime) -> Tuple[bool, str]:
        """使用Windows API设置时间"""
        try:
            import ctypes
            from ctypes import wintypes

            class SYSTEMTIME(ctypes.Structure):
                _fields_ = [
                    ("wYear", wintypes.WORD),
                    ("wMonth", wintypes.WORD),
                    ("wDayOfWeek", wintypes.WORD),
                    ("wDay", wintypes.WORD),
                    ("wHour", wintypes.WORD),
                    ("wMinute", wintypes.WORD),
                    ("wSecond", wintypes.WORD),
                    ("wMilliseconds", wintypes.WORD)
                ]

            dt_utc = dt.astimezone(timezone.utc)
            st_utc = SYSTEMTIME()
            st_utc.wYear = dt_utc.year
            st_utc.wMonth = dt_utc.month
            st_utc.wDay = dt_utc.day
            st_utc.wDayOfWeek = dt_utc.weekday()
            st_utc.wHour = dt_utc.hour
            st_utc.wMinute = dt_utc.minute
            st_utc.wSecond = dt_utc.second
            st_utc.wMilliseconds = dt_utc.microsecond // 1000

            kernel32 = ctypes.windll.kernel32
            result = kernel32.SetSystemTime(ctypes.byref(st_utc))

            if result != 0:
                return True, "成功"
            else:
                error_code = ctypes.get_last_error()
                return False, f"Windows API错误代码: {error_code}"

        except ImportError:
            return False, "无法导入ctypes"
        except Exception as e:
            return False, str(e)

    def _set_time_cmd(self, date_str: str, time_str: str) -> Tuple[bool, str]:
        """使用cmd命令设置时间"""
        try:
            subprocess.run(f'date {date_str}', shell=True, capture_output=True, timeout=10)
            subprocess.run(f'time {time_str}', shell=True, capture_output=True, timeout=10)
            return True, "成功"
        except Exception as e:
            return False, str(e)

    def _set_time_powershell(self, date_str: str, time_str: str) -> Tuple[bool, str]:
        """使用PowerShell设置时间"""
        try:
            datetime_str = f"{date_str} {time_str}"
            cmd = ["powershell", "-Command", f"Set-Date -Date '{datetime_str}'"]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)

            if result.returncode == 0:
                return True, "成功"
            else:
                return False, result.stderr or "未知错误"
        except Exception as e:
            return False, str(e)

    def sync_time(self) -> Tuple[bool, str, Optional[datetime]]:
        """完整的时间同步流程"""
        logger.info("开始时间同步...")

        network_time = self.get_network_time()
        if not network_time:
            return False, "无法获取网络时间，请检查网络连接", None

        local_now = datetime.now().astimezone()
        network_local = network_time.astimezone()
        diff_seconds = abs((local_now - network_local).total_seconds())

        logger.info(f"本地时间: {local_now}")
        logger.info(f"网络时间: {network_local}")
        logger.info(f"时间差: {diff_seconds:.2f}秒")

        success, msg = self.set_system_time(network_time)

        if success:
            return True, f"{msg} (时间差: {diff_seconds:.2f}秒)", network_time
        else:
            return False, msg, network_time


def main():
    """测试时间同步"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    manager = TimeSyncManager()

    print("=" * 50)
    print("网络时间同步工具")
    print("=" * 50)

    print("\n正在获取网络时间...")
    network_time = manager.get_network_time()

    if network_time:
        local_time = network_time.astimezone()
        print(f"网络时间 (UTC): {network_time}")
        print(f"网络时间 (本地): {local_time}")
        print(f"本地时间: {datetime.now().astimezone()}")

        diff = abs((datetime.now().astimezone() - local_time).total_seconds())
        print(f"时间差异: {diff:.2f}秒")

        print("\n是否同步系统时间？(需要管理员权限) [y/N]: ", end="")
        choice = input().strip().lower()

        if choice == "y" or choice == "yes":
            success, msg = manager.set_system_time(network_time)
            if success:
                print(f"✅ {msg}")
            else:
                print(f"❌ {msg}")
    else:
        print("❌ 无法获取网络时间")


if __name__ == "__main__":
    main()