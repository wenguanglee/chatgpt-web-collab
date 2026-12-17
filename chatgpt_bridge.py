#!/usr/bin/env python3
"""网页版 ChatGPT 协作桥：通过本机 Browser MCP 服务提交任务、等待附件、取回结果。

核心设计（真实 ChatGPT 实战验证）：
- 交付契约：在 prompt 中强制 ChatGPT 把完整结果写入「指定文件名 + 指定格式」的单个附件，
  对话正文只写一句说明。机器从附件取结果，不从对话正文取（正文分散、含思考、会折叠）。
- 完成信号：快照里出现「名为目标文件的附件卡片」且正文不再含“正在思考”。轮询默认 5 秒。
  注意旧会话的旧附件会造成误判，故必须校验文件名 + 检查思考状态。
- 下载失败闭环（v2 新增，重点）：ChatGPT 附件下载经常失败（“打开”只是预览、
  预览“无法加载此文件”、下载按钮点到旧附件、点后无新文件）。download 命令返回结构化
  DOWNLOAD_FAILED + 原因 + 重交付请求文本；redeliver 把「请重新准备附件」发回 ChatGPT；
  deliver 把 等待→下载→失败重交付 串成闭环（重试次数由 SKILL 约束）。
- 下载：ChatGPT 的下载是 <button>（非 <a download>），用 click 触发；多附件时先按文件名
  定位“文件操作”旁的“下载”，必要时先“打开目标文件”切换查看器。
- 安全：mode ∈ {stopped,paused,manual} 或 attached=false 立即停止；写操作失败不自动重试
  （唯一的例外是使用者已授权的“重交付请求”，且受 max-redeliver 限制）。

用法（先设环境变量 CHATGPT_BRIDGE_ROOT 指向含 pairing.txt 的 Browser MCP 项目目录）：
  python chatgpt_bridge.py status
  python chatgpt_bridge.py download-dir
  python chatgpt_bridge.py submit    --task "..." [--filename report.md] [--format markdown]
  python chatgpt_bridge.py wait      [--filename report.md] [--timeout 180] [--interval 5]
  python chatgpt_bridge.py download  [--filename report.md]
  python chatgpt_bridge.py redeliver [--filename report.md] [--reason preview_error] [--dry-run]
  python chatgpt_bridge.py deliver   --task "..." [--filename report.md] [--timeout 180]
                                     [--interval 5] [--max-redeliver 2] [--dry-run]
  python chatgpt_bridge.py setup     # 打印 Chrome 扩展安装与设置指引
连接不上时：status / submit 等命令会自动把「安装与设置指引」打到 stderr。
"""
from __future__ import annotations
import argparse, json, os, re, sys, time, urllib.request, urllib.error
from pathlib import Path

ENV_ROOT = "CHATGPT_BRIDGE_ROOT"
DEFAULT_ROOT_HINTS = [
    "$WB_WS/Browser_MCP_v4_2",
    "~/WorkBuddy/2026-12-17-11-04-10/Browser_MCP_v4_2",
    "$WB_WS/Browser_MCP_v4_1",
    "~/WorkBuddy/2026-12-17-11-04-10/Browser_MCP_v4_1",
]


def resolve_root() -> Path:
    env = os.environ.get(ENV_ROOT)
    if env and (Path(env) / "pairing.txt").exists():
        return Path(env)
    for h in DEFAULT_ROOT_HINTS:
        p = Path(os.path.expandvars(os.path.expanduser(h)))
        if (p / "pairing.txt").exists():
            return p
    # 最后探测脚本上级目录
    p = Path(__file__).resolve().parents[2]
    if (p / "pairing.txt").exists():
        return p
    print(f"ERROR: 找不到含 pairing.txt 的项目目录，请设置 {ENV_ROOT}", file=sys.stderr)
    sys.exit(1)


ROOT = resolve_root()
KEY = (ROOT / "pairing.txt").read_text(encoding="utf-8").strip()
API = "http://127.0.0.1:8765/api"

DELIVERY_RULES = """\
【交付要求 · 必须严格遵守】
1. 把完整结果写入一个附件文件，文件名严格为「{filename}」，格式为 {fmt}。
2. 结果自包含、结构化：包含「结论摘要」「分析依据」「建议/方案」三部分。
3. 对话正文只写一句简短说明（如「已按要求生成附件」），不要重复完整内容。
4. 只生成这一个附件，生成后即完成，不要追加内容。
5. 附件必须是“可下载”的实体文件，不要用纯代码块或预览卡片代替；若内容较长优先打包成 .zip。
"""

# 下载失败时，发回 ChatGPT 的“重新准备附件”请求模板
REDELIVERY_TEMPLATE = """\
【附件下载失败 · 请重新准备】
你上次生成的附件「{filename}」在我这边下载失败（原因：{reason}）。请重新准备并生成一个同名附件「{filename}」，并遵守：
1. 文件名严格为「{filename}」，格式为 {fmt}；只生成这一个附件，正文只写一句简短说明。
2. 换一种更可靠的方式交付：优先打包成 .zip，或直接生成可下载的实体文件；请勿只用代码块/预览卡片（预览可能“无法加载此文件”导致无法下载）。
3. 生成后请确认该附件在对话里显示为可下载文件（带“下载”按钮），再结束回复。
4. 结果仍自包含、结构化，包含「结论摘要」「分析依据」「建议/方案」三部分。
（这是同一任务的附件重交付，请直接重新生成，不要改变任务结论。）
"""

REASON_TEXT = {
    "preview_error": "附件预览无法显示（页面提示“无法加载此文件/重试”）",
    "no_download_button": "找不到该附件的下载按钮",
    "click_failed": "点击下载按钮被扩展拒绝",
    "timeout_no_file": "点击下载后 30 秒内下载目录未出现新文件",
    "click_blocked": "下载按钮点击被人工接管/暂停拦截",
    "unknown": "未知下载失败",
}

# 连接不上时给使用者的可执行安装/设置指引
SETUP_GUIDE = """\
====== 浏览器扩展连不上？安装与设置指引（Browser MCP V4.2 修复版） ======
本技能依赖【本机 V4.2 服务】+【Chrome 扩展】+【已授权的 ChatGPT 标签页】三者同时就绪。
按顺序检查：

1) 启动本机服务
   - 进入 V4.2 项目目录，双击 start.bat（首次会建 .venv 并联网装依赖），保持窗口开启。
   - 浏览器打开 http://127.0.0.1:8765/health ，应显示 4.2.0。
   - 也可手动：.venv\\Scripts\\python.exe server.py

2) 在 Chrome 加载扩展（仅需一次）
   - 地址栏输入 chrome://extensions/ 回车，打开右上角「开发者模式」。
   - 点「加载已解压的扩展程序」，选择 V4.2 项目里的 extension 文件夹
     （该目录内应直接有 manifest.json，版本 4.2.0）。
   - 分发包内为修复版 content.js（已修复 ChatGPT 主输入框识别与内置按钮误判），请直接用它。
   - 建议把「同页 · Browser MCP」固定到工具栏。
   - 老版本升级：在扩展页点「重新加载」，刷新目标网页再授权一次。

3) 配对（仅需一次）
   - 打开 http://127.0.0.1:8765/demo 本机测试台。
   - 用记事本打开项目里的 pairing.txt，复制完整 43 位密钥。
   - 点扩展图标 → 粘贴 → 点「配对并连接」，面板显示「服务在线」即成功。
   - 密钥不要发给 AI / 其他人 / 网页，用完清空剪贴板。

4) 授权目标 ChatGPT 标签页
   - 在 Chrome 打开并登录 https://chatgpt.com。
   - 点扩展图标 → 点「授权当前标签页」，看到「协作中」+ http://127.0.0.1:8765 即成功。
   - 授权后先别点网页正文，手动点击/打字会进入暂停；在插件面板点「恢复协作」即可，无需重授权。
   - V4.2 下切对话、标题变化、刷新、同源跳转都会自动续授权。

5) 自检
   - python chatgpt_bridge.py status
   - 期望 connected=true、attached=true、origin=https://chatgpt.com。

常见故障：
   - 插件一直「连接中断」：确认 start.bat 仍开着、/health 能访问；勿同时连两个实例；必要时重新配对。
   - 无法授权：切到加载完成的普通 https://chatgpt.com 页面再点插件；chrome:// 内部页/扩展商店/本地文件页不适用。
   - mode 为 stopped/paused/manual：由本人在插件面板「恢复协作」或重新授权，脚本会立即停止且不重试。
   - 输入框写不进字/找不到附件目标：说明扩展不是修复版，请用分发包内的修复版 content.js，重载扩展并刷新页面。
============================================================
"""


def print_setup_guide(reason: str = ""):
    if reason:
        print(f"[连接诊断] {reason}", file=sys.stderr)
    print(SETUP_GUIDE, file=sys.stderr)


def call(action: str, **params):
    req = urllib.request.Request(
        API, data=json.dumps({"action": action, **params}).encode("utf-8"),
        headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=30).read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read())
    except urllib.error.URLError as e:
        print_setup_guide(f"连不上本机服务 {API}：{e}")
        return {"ok": False, "error": "SERVICE_OFFLINE", "message": str(e)}


def elements():
    r = call("snapshot", limit=100)
    return r.get("data", {}).get("elements", []) if r.get("ok") else []


def status():
    return call("status").get("data", {})


def chrome_download_dir() -> Path:
    pref = Path(os.path.expanduser("~")) / "AppData/Local/Google/Chrome/User Data/Default/Preferences"
    try:
        d = json.loads(pref.read_text(encoding="utf-8")).get("download", {}).get("default_directory")
        if d and Path(d).is_dir():
            return Path(d)
    except Exception:
        pass
    return Path(os.path.expanduser("~/Downloads"))


def attachment_names():
    names = []
    for e in elements():
        lab = e.get("label") or ""
        for pat in (r"打开\s+(.+?)\s+的预览", r"(.+?)\s+的文件操作", r"下载\s+(.+?\.\w+)"):
            m = re.search(pat, lab)
            if m:
                names.append(m.group(1).strip())
    return names


def is_thinking():
    t = call("text", limit=20000).get("data", {}).get("text", "")
    return any(k in t[-300:] for k in ("正在思考", "正在生成", "thinking", "Generating"))


def page_has_preview_error() -> bool:
    t = call("text", limit=20000).get("data", {}).get("text", "")
    return any(k in t[-1200:] for k in ("无法加载此文件", "无法加载文件", "重试"))


def download_button(stem: str = ""):
    """按文件名精准定位下载按钮；找不到再退回任意“下载”按钮。"""
    els = elements()
    # 1) label 形如 "下载 <file.ext>" 且命中目标 stem
    for e in els:
        lab = e.get("label") or ""
        if e.get("tag") == "button" and lab.startswith("下载") and stem and stem in lab.lower():
            return e["ref"]
    # 2) "<file> 的文件操作" 之后的第一个“下载”按钮
    for i, e in enumerate(els):
        lab = e.get("label") or ""
        if stem and "文件操作" in lab and stem in lab.lower():
            for nxt in els[i + 1:i + 5]:
                if (nxt.get("label") or "") == "下载" and nxt.get("tag") == "button":
                    return nxt["ref"]
    # 3) 任意“下载”按钮（兜底）
    for e in els:
        if (e.get("label") or "") == "下载" and e.get("tag") == "button":
            return e["ref"]
    return None


def opener_button(stem: str):
    for e in elements():
        lab = e.get("label") or ""
        if "打开" in lab and stem in lab.lower() and e.get("tag") == "button":
            return e["ref"]
    return None


def redelivery_prompt(filename: str, fmt: str, reason: str) -> str:
    return REDELIVERY_TEMPLATE.format(
        filename=filename, fmt=fmt, reason=REASON_TEXT.get(reason, REASON_TEXT["unknown"]))


def cmd_status(_):
    r = call("status")
    print(json.dumps(r, ensure_ascii=False, indent=2))
    st = r.get("data", {})
    if r.get("error") == "SERVICE_OFFLINE":
        return  # call() 已打印指引
    if not st.get("connected"):
        print_setup_guide("本机服务在线，但 Chrome 扩展未连接：检查扩展是否已加载/配对、start.bat 是否仍开启。")
    elif not st.get("attached"):
        print_setup_guide("扩展已连接，但当前标签页未授权：在目标 ChatGPT 标签页点插件「授权当前标签页」。")


def cmd_download_dir(_):
    print(chrome_download_dir())


def cmd_setup(_):
    print(SETUP_GUIDE)


def _send_message(text: str) -> dict:
    """把文本写入 ChatGPT 输入框并点击发送。返回结果 dict。"""
    st = status()
    if st.get("mode") in ("stopped", "paused", "manual") or not st.get("attached"):
        return {"sent": False, "result": "STOPPED", "mode": st.get("mode"),
                "note": "人工接管/掉线，停止，不自动重试"}
    box = next((e["ref"] for e in elements()
                if e.get("role") == "textbox" or e.get("tag") in ("textarea", "input")), None)
    if not box:
        return {"sent": False, "result": "NO_COMPOSER", "note": "快照里找不到输入框"}
    fr = call("fill", ref=box, text=text)
    if not fr.get("ok") or not fr.get("data", {}).get("verified"):
        return {"sent": False, "result": "FILL_FAILED", "detail": fr}
    time.sleep(0.5)
    send = next((e["ref"] for e in elements()
                 if (e.get("label") or "") == "发送" and not e.get("disabled")), None)
    if not send:
        return {"sent": False, "result": "NO_SEND_BUTTON", "note": "草稿已写入但未发送"}
    ok = call("click", ref=send).get("ok")
    return {"sent": bool(ok), "result": "SENT" if ok else "SEND_FAILED"}


def cmd_submit(a):
    full = a.task.strip() + "\n\n" + DELIVERY_RULES.format(filename=a.filename, fmt=a.format)
    res = _send_message(full)
    if not res.get("sent"):
        print(json.dumps(res, ensure_ascii=False)); sys.exit(4)
    print(json.dumps({"submitted": True, "filename": a.filename,
                      "next": f"deliver --filename {a.filename}"}, ensure_ascii=False))


def wait_for_attachment(filename: str, timeout: int, interval: int, quiet: bool = False) -> dict:
    deadline, waited = time.time() + timeout, 0
    stem = Path(filename).stem.lower()
    while time.time() < deadline:
        st = status(); m = st.get("mode")
        if m in ("stopped", "paused", "manual") or not st.get("attached"):
            return {"result": "STOPPED", "mode": m, "note": "人工接管/掉线，停止，不自动重试"}
        names = attachment_names()
        matched = any(stem in n.lower() or n.lower() in stem for n in names)
        thinking = is_thinking()
        if matched and not thinking:
            return {"result": "DONE", "attachments": names, "waited_sec": waited}
        time.sleep(interval); waited += interval
        if not quiet:
            print(f"waiting... {waited}s (mode={m}, thinking={thinking}, attachments={names})", file=sys.stderr)
    return {"result": "TIMEOUT", "waited_sec": waited}


def cmd_wait(a):
    r = wait_for_attachment(a.filename, a.timeout, a.interval)
    if r["result"] == "DONE":
        r["next"] = "download"
    print(json.dumps(r, ensure_ascii=False))
    if r["result"] in ("STOPPED", "TIMEOUT"):
        sys.exit(6)


def do_download(filename: str, fmt: str, wait_sec: int = 30) -> dict:
    """下载目标附件；失败返回结构化 DOWNLOAD_FAILED + 重交付请求文本。"""
    stem = Path(filename).stem.lower()
    # 人工接管优先判定
    st = status()
    if st.get("mode") in ("stopped", "paused", "manual") or not st.get("attached"):
        return {"result": "DOWNLOAD_FAILED", "reason": "click_blocked",
                "filename": filename, "redelivery_prompt": None,
                "note": "人工接管/掉线，停止，不自动重试"}
    # 预览加载失败是 download 失败的高发原因，先检测
    if page_has_preview_error():
        return {"result": "DOWNLOAD_FAILED", "reason": "preview_error",
                "filename": filename, "redelivery_prompt": redelivery_prompt(filename, fmt, "preview_error"),
                "note": "页面显示附件预览无法加载，请让 ChatGPT 重新准备"}
    # 若目标附件存在“打开”入口，先点它以把查看器切到目标附件
    op = opener_button(stem)
    if op:
        call("click", ref=op); time.sleep(1.2)
    dl = download_button(stem)
    if not dl:
        return {"result": "DOWNLOAD_FAILED", "reason": "no_download_button",
                "filename": filename, "redelivery_prompt": redelivery_prompt(filename, fmt, "no_download_button"),
                "note": "找不到该附件的下载按钮"}
    ddir = chrome_download_dir()
    before = set(p.name for p in ddir.iterdir()) if ddir.exists() else set()
    if not call("click", ref=dl).get("ok"):
        return {"result": "DOWNLOAD_FAILED", "reason": "click_failed",
                "filename": filename, "redelivery_prompt": redelivery_prompt(filename, fmt, "click_failed"),
                "note": "点击下载按钮被扩展拒绝"}
    deadline, target = time.time() + wait_sec, None
    while time.time() < deadline:
        time.sleep(1)
        if ddir.exists():
            new = set(p.name for p in ddir.iterdir()) - before
            cands = [ddir / n for n in new if not n.endswith(".crdownload")]
            cands = [c for c in cands if stem in c.name.lower()] or cands
            if cands:
                target = max(cands, key=lambda p: p.stat().st_mtime); break
    if not target:
        return {"result": "DOWNLOAD_FAILED", "reason": "timeout_no_file",
                "filename": filename, "download_dir": str(ddir),
                "redelivery_prompt": redelivery_prompt(filename, fmt, "timeout_no_file"),
                "note": f"点击下载后 {wait_sec} 秒内下载目录未出现新文件"}
    return {"result": "DOWNLOADED", "file": str(target), "filename": filename,
            "download_dir": str(ddir)}


def cmd_download(a):
    r = do_download(a.filename, a.format)
    if r["result"] == "DOWNLOADED":
        r["next"] = "读取附件并汇报"
    else:
        r["next"] = f"redeliver --filename {a.filename}" + ("" if a.dry_run else "")
    print(json.dumps(r, ensure_ascii=False))
    if r["result"] == "DOWNLOAD_FAILED":
        sys.exit(10)


def cmd_redeliver(a):
    prompt = redelivery_prompt(a.filename, a.format, a.reason)
    if a.dry_run:
        print(json.dumps({"result": "DRY_RUN", "filename": a.filename,
                          "reason": a.reason, "message": prompt}, ensure_ascii=False))
        return
    res = _send_message(prompt)
    res.update({"filename": a.filename, "reason": a.reason,
                "next": f"deliver --filename {a.filename}" if res.get("sent") else "检查连接/人工接管状态"})
    print(json.dumps(res, ensure_ascii=False))
    if not res.get("sent"):
        sys.exit(11)


def cmd_deliver(a):
    """等待→下载→失败则请求重交付，形成闭环；重试次数受限。"""
    for attempt in range(a.max_redeliver + 1):
        print(f"=== 第 {attempt + 1}/{a.max_redeliver + 1} 轮 ===", file=sys.stderr)
        w = wait_for_attachment(a.filename, a.timeout, a.interval, quiet=(attempt > 0))
        if w["result"] != "DONE":
            w["attempt"] = attempt + 1
            print(json.dumps(w, ensure_ascii=False)); sys.exit(12)
        d = do_download(a.filename, a.format)
        if d["result"] == "DOWNLOADED":
            d["attempt"] = attempt + 1
            print(json.dumps(d, ensure_ascii=False)); return
        print(f"下载失败：{d.get('reason')} —— {d.get('note')}", file=sys.stderr)
        if attempt >= a.max_redeliver:
            d.update({"attempt": attempt + 1, "result": "FAILED_AFTER_REDELIVERY",
                      "note": "已达最大重交付次数，请人工介入"})
            print(json.dumps(d, ensure_ascii=False)); sys.exit(13)
        if a.dry_run:
            d.update({"attempt": attempt + 1, "result": "WOULD_REDELIVER",
                      "message": d.get("redelivery_prompt")})
            print(json.dumps(d, ensure_ascii=False)); return
        res = _send_message(d["redelivery_prompt"])
        if not res.get("sent"):
            d.update({"attempt": attempt + 1, "result": "REDELIVERY_SEND_FAILED", "send": res})
            print(json.dumps(d, ensure_ascii=False)); sys.exit(14)
        print(f"已请求 ChatGPT 重新准备附件，等待第 {attempt + 2} 轮…", file=sys.stderr)
    print(json.dumps({"result": "FAILED_AFTER_REDELIVERY"}, ensure_ascii=False)); sys.exit(13)


def main():
    ap = argparse.ArgumentParser(description="网页版 ChatGPT 协作桥（附件交付契约 + 下载失败重交付闭环）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status").set_defaults(func=cmd_status)
    sub.add_parser("download-dir").set_defaults(func=cmd_download_dir)
    sub.add_parser("setup").set_defaults(func=cmd_setup)
    p = sub.add_parser("submit"); p.add_argument("--task", required=True)
    p.add_argument("--filename", default="report.md"); p.add_argument("--format", default="markdown")
    p.set_defaults(func=cmd_submit)
    p = sub.add_parser("wait"); p.add_argument("--filename", default="report.md")
    p.add_argument("--timeout", type=int, default=180); p.add_argument("--interval", type=int, default=5)
    p.set_defaults(func=cmd_wait)
    p = sub.add_parser("download"); p.add_argument("--filename", default="report.md")
    p.add_argument("--format", default="markdown"); p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_download)
    p = sub.add_parser("redeliver"); p.add_argument("--filename", default="report.md")
    p.add_argument("--format", default="markdown")
    p.add_argument("--reason", default="unknown", choices=list(REASON_TEXT.keys()))
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_redeliver)
    p = sub.add_parser("deliver"); p.add_argument("--task", required=False, default="")
    p.add_argument("--filename", default="report.md"); p.add_argument("--format", default="markdown")
    p.add_argument("--timeout", type=int, default=180); p.add_argument("--interval", type=int, default=5)
    p.add_argument("--max-redeliver", type=int, default=2); p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_deliver)
    a = ap.parse_args(); a.func(a)


if __name__ == "__main__":
    main()
