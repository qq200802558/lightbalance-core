"""自检沙箱 — 修改后自动验证 + 回滚"""

import os
import sys
import importlib
import traceback


class SandboxTestResult:
    """单条测试结果"""

    def __init__(self, name: str, passed: bool, detail: str = ""):
        self.name = name
        self.passed = passed
        self.detail = detail

    def to_dict(self):
        return {"name": self.name, "passed": self.passed, "detail": self.detail}


class Sandbox:
    """沙箱验证器 — 用于修改后的自检"""

    def __init__(self):
        self.results: list[SandboxTestResult] = []

    def test_import(self, module: str) -> SandboxTestResult:
        """验证模块可导入"""
        try:
            importlib.reload(importlib.import_module(module))
            result = SandboxTestResult(f"import:{module}", True)
        except Exception as e:
            result = SandboxTestResult(
                f"import:{module}", False,
                traceback.format_exc(),
            )
        self.results.append(result)
        return result

    def test_syntax(self, filepath: str) -> SandboxTestResult:
        """验证文件语法"""
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                source = f.read()
            compile(source, filepath, "exec")
            result = SandboxTestResult(f"syntax:{os.path.basename(filepath)}", True)
        except SyntaxError as e:
            result = SandboxTestResult(
                f"syntax:{os.path.basename(filepath)}", False,
                f"行 {e.lineno}: {e.msg}\n{e.text}",
            )
        except Exception as e:
            result = SandboxTestResult(
                f"syntax:{os.path.basename(filepath)}", False,
                str(e),
            )
        self.results.append(result)
        return result

    def test_core_imports(self) -> list[SandboxTestResult]:
        """验证所有核心模块"""
        core = ["core.llm", "core.agent", "core.tools", "core.five_elements"]
        for mod in core:
            self.test_import(mod)
        return [r for r in self.results if r.name.startswith("import:core")]

    def summary(self) -> dict:
        """汇总结果"""
        passed = sum(1 for r in self.results if r.passed)
        failed = sum(1 for r in self.results if not r.passed)
        return {
            "total": len(self.results),
            "passed": passed,
            "failed": failed,
            "all_passed": failed == 0,
            "results": [r.to_dict() for r in self.results],
        }

    def print_summary(self):
        """打印人类可读的摘要"""
        s = self.summary()
        print(f"\n{'='*50}")
        print(f"沙箱自检结果: {s['passed']}/{s['total']} 通过")
        for r in self.results:
            icon = "✓" if r.passed else "✗"
            print(f"  {icon} {r.name}")
            if not r.passed and r.detail:
                for line in r.detail.split("\n")[:3]:
                    print(f"    {line}")
        print(f"{'='*50}\n")
        return s["all_passed"]
