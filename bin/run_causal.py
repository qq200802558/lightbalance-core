"""
因果系统 日常操作入口
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
每日运转循环：
  ① 记录 → 把当日与 "秩序" 对话的关键洞察写入因果链
  ② 演化 → AI 自动阅读链、思考、生长新节点
  ③ 同步 → git 提交，因果链在远端备份
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import json
import os
import sys
import subprocess
from datetime import datetime

_project_root = os.path.dirname(os.path.abspath(__file__))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import causal_engine as ce


def show_header():
    chain = ce.load_chain()
    print()
    print("╔══════════════════════════════════════════╗")
    print("║       因果系统 · 今日操作中心            ║")
    print("╚══════════════════════════════════════════╝")
    print()
    print(f"  因果链文件: {ce.CAUSAL_FILE}")
    print(f"  节点总数:   {len(chain['nodes'])}")
    types = {}
    for n in chain["nodes"]:
        types[n["type"]] = types.get(n["type"], 0) + 1
    print(f"  类型分布:   {types}")
    if chain["nodes"]:
        last = chain["nodes"][-1]
        print(f"  末端节点:   {last['id']} [{last['type']}]")
        data_str = json.dumps(last["data"], ensure_ascii=False)
        print(f"  最后内容:   {data_str[:80]}")
    print()


def show_menu():
    print("  ┌─── 操作 ──────────────────────────────────┐")
    print("  │                                           │")
    print("  │  1  记录洞察    写入一段今日思考/发现      │")
    print("  │  2  快速演化    自动跑 N 轮思考迭代        │")
    print("  │  3  查看链条    回溯最近节点               │")
    print("  │  4  导出链      打印完整因果链             │")
    print("  │  5  git 同步    提交并推送到远端           │")
    print("  │  6  全流程      记录→演化→同步 一步完成   │")
    print("  │  0  退出                                  │")
    print("  └───────────────────────────────────────────┘")
    print()


def cmd_record():
    print("\n── 记录洞察 ──")
    print("（把你今天跟秩序对话中得到的核心发现写下来）")
    text = input(">> ").strip()
    if not text:
        print("  取消。")
        return
    chain = ce.load_chain()
    last_id = chain["nodes"][-1]["id"] if chain["nodes"] else None
    ce.new_node(chain, "input",
                {"insight": text, "source": "用户记录"},
                cause_id=last_id,
                context={"轮次": len(chain["nodes"]), "date": datetime.now().strftime("%Y-%m-%d")})
    print(f"  ✅ 已写入因果链（节点 {chain['meta']['last_id']:03d}）")


def cmd_evolve():
    print("\n── 快速演化 ──")
    try:
        n = int(input("  运行轮数（默认 3）: ").strip() or "3")
    except:
        n = 3
    from causal_agent import CausalAgent
    agent = CausalAgent()
    agent.evolve(rounds=n)


def cmd_view():
    chain = ce.load_chain()
    ce.cmd_list(chain, ["15"])


def cmd_export():
    chain = ce.load_chain()
    if not chain["nodes"]:
        print("  因果链为空。")
        return
    last = chain["nodes"][-1]["id"]
    ce.cmd_export(chain, [last])


def cmd_git():
    print("\n── git 同步 ──")
    msg = input("  提交说明（默认：因果链更新）: ").strip() or "因果链更新"
    cmds = [
        ["git", "add", "causal_chain.json", "causal_engine.py", "causal_agent.py", "run_causal.py"],
        ["git", "commit", "-m", f"因果链: {msg}"],
        ["git", "push", "origin", "master"],
    ]
    for cmd in cmds:
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=_project_root)
        if result.returncode != 0 and "nothing to commit" not in result.stdout and "Everything up-to-date" not in result.stderr:
            err = result.stderr.strip()
            if err and "nothing to commit" not in err and "up-to-date" not in err:
                print(f"  ⚠️  {err[:100]}")
        else:
            out = result.stdout.strip()
            if out:
                print(f"  {out}")
    print("  ✅ git 同步完成")


def cmd_full():
    print("\n══════════ 全流程 ══════════")
    cmd_record()
    cmd_evolve()
    cmd_git()
    print("  🎉 全流程完成")


def main():
    while True:
        show_header()
        show_menu()
        try:
            choice = input("  选择操作 [0-6]: ").strip()
        except KeyboardInterrupt:
            print("\n  退出。")
            break
        print()
        if choice == "1":
            cmd_record()
        elif choice == "2":
            cmd_evolve()
        elif choice == "3":
            cmd_view()
        elif choice == "4":
            cmd_export()
        elif choice == "5":
            cmd_git()
        elif choice == "6":
            cmd_full()
        elif choice == "0":
            break
        else:
            print("  无效选择，请输入 0-6")
        input("\n  按 Enter 继续...")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        if cmd == "record":
            cmd_record()
        elif cmd == "evolve":
            from causal_agent import CausalAgent
            n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
            CausalAgent().evolve(rounds=n)
        elif cmd == "status":
            show_header()
        elif cmd == "git":
            cmd_git()
        elif cmd == "full":
            cmd_record()
            from causal_agent import CausalAgent
            CausalAgent().evolve(rounds=3)
            cmd_git()
        else:
            main()
    else:
        main()
