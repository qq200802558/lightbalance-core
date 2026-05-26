"""单例进程控制 — 防重复启动工具

提供跨平台的进程唯一性保证：
1. Windows: 使用内核级 Named Mutex（最可靠）
2. Unix: 使用文件锁 + PID 检查
"""

import os
import sys
import ctypes

# 全局变量，用于保存 SingleInstance 对象，防止被垃圾回收
_active_instances = {}

class SingleInstance:
    """单例进程控制类"""

    def __init__(self, instance_name: str, lock_dir: str = None):
        """
        :param instance_name: 实例名称，用于标识不同的程序实例
        :param lock_dir: 锁文件目录（仅用于 Unix 平台）
        """
        self._instance_name = instance_name
        self._lock_dir = lock_dir or os.path.join(os.path.expanduser("~"), ".lightbalance", "locks")
        self._mutex_handle = None
        self._acquired = False

        if sys.platform != "win32":
            os.makedirs(self._lock_dir, exist_ok=True)

    def _get_lock_path(self):
        """获取锁文件路径（仅 Unix）"""
        return os.path.join(self._lock_dir, f"{self._instance_name}.lock")

    def _get_pid_file_path(self):
        """获取PID文件路径"""
        return os.path.join(self._lock_dir, f"{self._instance_name}.pid")

    def _read_pid(self):
        """读取PID文件中的进程ID"""
        pid_path = self._get_pid_file_path()
        try:
            with open(pid_path, "r") as f:
                return int(f.read().strip())
        except (FileNotFoundError, ValueError):
            return None

    def _write_pid(self):
        """写入当前进程ID到PID文件"""
        pid_path = self._get_pid_file_path()
        with open(pid_path, "w") as f:
            f.write(str(os.getpid()))

    def _is_process_running(self, pid: int) -> bool:
        """检查指定PID的进程是否正在运行"""
        if sys.platform == "win32":
            return self._is_process_running_windows(pid)
        else:
            return self._is_process_running_unix(pid)

    def _is_process_running_windows(self, pid: int) -> bool:
        """Windows平台检查进程是否运行"""
        try:
            kernel32 = ctypes.windll.kernel32
            snapshot = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)

            if snapshot == ctypes.c_void_p(-1).value:
                return False

            class PROCESSENTRY32(ctypes.Structure):
                _fields_ = [
                    ("dwSize", ctypes.c_uint32),
                    ("cntUsage", ctypes.c_uint32),
                    ("th32ProcessID", ctypes.c_uint32),
                    ("th32DefaultHeapID", ctypes.c_uint32),
                    ("th32ModuleID", ctypes.c_uint32),
                    ("cntThreads", ctypes.c_uint32),
                    ("th32ParentProcessID", ctypes.c_uint32),
                    ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", ctypes.c_uint32),
                    ("szExeFile", ctypes.c_char * 260)
                ]

            pe = PROCESSENTRY32()
            pe.dwSize = ctypes.sizeof(PROCESSENTRY32)

            if kernel32.Process32First(snapshot, ctypes.byref(pe)):
                while True:
                    if pe.th32ProcessID == pid:
                        kernel32.CloseHandle(snapshot)
                        return True
                    if not kernel32.Process32Next(snapshot, ctypes.byref(pe)):
                        break

            kernel32.CloseHandle(snapshot)
            return False
        except Exception:
            return False

    def _is_process_running_unix(self, pid: int) -> bool:
        """Unix平台检查进程是否运行"""
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False

    def _acquire_mutex_windows(self) -> bool:
        """Windows平台：使用 Named Mutex 获取互斥锁"""
        WAIT_OBJECT_0 = 0
        WAIT_ABANDONED = 0x80
        WAIT_FAILED = 0xFFFFFFFF

        try:
            mutex_name = f"LightBalance_{self._instance_name}"

            handle = ctypes.windll.kernel32.CreateMutexW(
                None,
                False,
                mutex_name
            )

            if handle == 0 or handle is None:
                return False

            wait_result = ctypes.windll.kernel32.WaitForSingleObject(handle, 0)

            if wait_result == WAIT_FAILED:
                ctypes.windll.kernel32.CloseHandle(handle)
                return False

            if wait_result == WAIT_OBJECT_0:
                self._mutex_handle = handle
                self._acquired = True
                return True

            if wait_result == WAIT_ABANDONED:
                self._mutex_handle = handle
                self._acquired = True
                return True

            ctypes.windll.kernel32.CloseHandle(handle)
            return False

        except Exception:
            if self._mutex_handle:
                try:
                    ctypes.windll.kernel32.CloseHandle(self._mutex_handle)
                except Exception:
                    pass
                self._mutex_handle = None
            return False

    def _release_mutex_windows(self):
        """Windows平台：释放互斥体"""
        if self._mutex_handle:
            try:
                ctypes.windll.kernel32.ReleaseMutex(self._mutex_handle)
                ctypes.windll.kernel32.CloseHandle(self._mutex_handle)
            except Exception:
                pass
            self._mutex_handle = None
            self._acquired = False

    def acquire(self) -> bool:
        """
        获取单例锁，检查是否已有实例在运行

        :return: True - 成功获取锁（无其他实例），False - 已有实例运行
        """
        if sys.platform == "win32":
            return self._acquire_mutex_windows()
        else:
            return self._acquire_lock_unix() is not None

    def release(self):
        """释放锁"""
        if sys.platform == "win32":
            self._release_mutex_windows()
        else:
            self._release_lock_unix()


def check_single_instance(instance_name: str, lock_dir: str = None) -> bool:
    """
    检查并获取单例锁

    :param instance_name: 实例名称
    :param lock_dir: 锁文件目录
    :return: True - 可以启动（无重复），False - 已有实例运行
    """
    instance = SingleInstance(instance_name, lock_dir)
    result = instance.acquire()
    if result:
        # 保存实例引用，防止被垃圾回收释放互斥体
        _active_instances[instance_name] = instance
    return result


def ensure_single_instance(instance_name: str, lock_dir: str = None):
    """
    确保单例运行，如果已有实例则退出当前进程

    :param instance_name: 实例名称
    :param lock_dir: 锁文件目录
    """
    if not check_single_instance(instance_name, lock_dir):
        print(f"错误：{instance_name} 已在运行中！")
        sys.exit(1)