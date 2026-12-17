# 网页版 ChatGPT 协作技能 · 分发包（v2 / V4.2 修复版）

一套让你把「判断 / 分析 / 评估 / 出方案」交给网页版 ChatGPT、并自动把结果以**附件**取回本地的协作技能。
**附件下载失败时，会请求 ChatGPT 重新准备附件，形成闭环**（下载失败经常发生，这是本版重点）。
包含：技能本体、可复用脚本、浏览器插件 V4.2 修复版安装程序与说明书、真实会话验证产物、部署测试报告。

---

## 目录内容

| 文件 / 目录 | 说明 |
|---|---|
| `README_先看我.md` | 本文件，快速上手 |
| `技能/chatgpt-web-collab/SKILL.md` | 技能定义（v2，安装到 WorkBuddy 的 skills 目录） |
| `技能/chatgpt-web-collab/scripts/chatgpt_bridge.py` | 协作桥脚本：提交、等待、下载、**下载失败重交付**、自检、安装指引 |
| `浏览器插件V4.2修复版/Browser_MCP_v4_2_fixed.zip` | Chrome 插件 + 本机服务（官方 V4.2 + ChatGPT 修复版 content.js，开箱即用） |
| `浏览器插件V4.2修复版/Browser_MCP_v4_2_部署说明书.html` | 图文安装说明书（浏览器打开） |
| `验证产物/sample_data.csv` | 真实 ChatGPT 会话生成的示例数据附件 |
| `验证产物/architecture_decision.md` | 真实 ChatGPT 会话生成的架构决策附件 |
| `Browser_MCP_v4_2_部署测试报告.md` | V4.2 验收 + 修复验证报告 |
| `Browser_MCP_v4_1_部署测试报告.md` | V4.1 历史验收报告（供参考） |

> 修复版解决了官方 V4.2 在真实 ChatGPT 上的两个 bug：识别不到主输入框、把内置按钮误判成附件而无法写入。官方原包约 31 KB，修复版约 45 KB，请务必用本包内的修复版。

---

## 一、连接不上 / 首次安装怎么办（最重要）

**技能脚本在连不上时会自动把安装设置指引打印出来**，照着做即可，不必翻文档：

- 运行任意命令（如 `python chatgpt_bridge.py status`）时，若服务离线、扩展未连、标签页未授权，终端会直接输出分步指引。
- 也可以随时手动查看：**`python chatgpt_bridge.py setup`**

指引覆盖五步：① 启动本机服务 → ② Chrome 加载 extension → ③ 配对 43 位密钥 → ④ 授权 ChatGPT 标签页 → ⑤ 自检。
详细图文见 `浏览器插件V4.2修复版/Browser_MCP_v4_2_部署说明书.html`。

### 极简安装步骤

1. 解压 `Browser_MCP_v4_2_fixed.zip` 到任意目录（建议路径无中文、无空格）。
2. 双击目录内 `start.bat`，首次会建 `.venv` 并联网安装依赖，保持窗口开启。
   浏览器打开 `http://127.0.0.1:8765/health`，显示 `4.2.0` 即服务正常。
3. Chrome 地址栏输入 `chrome://extensions/`，打开「开发者模式」→「加载已解压的扩展程序」，
   选择解压目录里的 **`extension` 文件夹**（内含 manifest.json，版本 4.2.0，content.js 为修复版）。
4. 打开 `http://127.0.0.1:8765/demo`，用记事本打开目录里的 `pairing.txt`，复制完整 43 位密钥，
   点工具栏扩展图标 → 粘贴 → 「配对并连接」，显示「服务在线」即成功。
   **密钥勿发给任何人 / AI / 网页。**
5. 打开并登录 `https://chatgpt.com`，点扩展图标 → 「授权当前标签页」，看到「协作中」即就绪。
   授权后先别点网页正文，手动点击会进入暂停；在插件面板点「恢复协作」即可，无需重授权。

> 安全：密钥 `pairing.txt` 由本机首次运行生成，**不随本包分发**；请勿发给他人或任何网页。

---

## 二、安装技能到 WorkBuddy

把 `技能/chatgpt-web-collab/` 整个目录复制到：

- 用户级：`C:\Users\<你的用户名>\.workbuddy\skills\chatgpt-web-collab\`
- 或项目级：`<工作区>/.workbuddy/skills/chatgpt-web-collab/`

然后设置环境变量 `CHATGPT_BRIDGE_ROOT` 指向**你本机解压的 V4.2 项目目录**（即含 `pairing.txt` 的那一层），
例如 `C:\...\Browser_MCP_v4_2`。脚本也会按默认路径自动探测（优先 V4.2）。

---

## 三、使用流程（推荐一站式）

用 V4.2 项目内 `.venv\Scripts\python.exe` 运行脚本：

```bash
# 1) 自检：确认 connected / attached / origin 都正常（连不上会自动打印安装指引）
python chatgpt_bridge.py status

# 2) 提交：把任务发给 ChatGPT，强制它把完整结果写进指定附件
python chatgpt_bridge.py submit --task "分析这个方案并给出建议" --filename report.md --format markdown

# 3) 一站式取回：等待 → 下载 → 下载失败自动请求重交付 → 再等待
python chatgpt_bridge.py deliver --filename report.md --timeout 180 --interval 5 --max-redeliver 2
# 返回 DOWNLOADED（含 file 绝对路径）即成功；STOPPED/TIMEOUT/FAILED_AFTER_REDELIVERY 见下
```

### 命令一览

| 命令 | 作用 |
|---|---|
| `status` | 查看连接状态；异常时自动打印安装指引 |
| `setup` | 单独打印 Chrome 扩展安装与设置指引 |
| `download-dir` | 查看当前 Chrome 下载目录 |
| `submit --task ... --filename ... --format ...` | 发送任务（草稿 verified 后才点发送） |
| `wait --filename ... --timeout ... --interval ...` | 等待附件生成（DONE / STOPPED / TIMEOUT） |
| `download --filename ...` | 下载附件；失败返回 `DOWNLOAD_FAILED` + 原因 + 重交付文本 |
| `redeliver --filename ... --reason ... [--dry-run]` | 请求 ChatGPT 重新准备附件（`--dry-run` 只预览不发送） |
| `deliver --filename ... --max-redeliver N [--dry-run]` | 等待→下载→失败重交付的闭环（推荐） |

---

## 四、附件下载失败怎么办（重点）

ChatGPT 附件下载经常失败：点"打开"只是预览、预览提示"无法加载此文件/重试"、多附件点到旧的下载按钮、点了没反应。
**不要干等或反复盲点**，按下面处理：

1. `download` 失败会返回：
   ```json
   {"result":"DOWNLOAD_FAILED","reason":"preview_error|no_download_button|click_failed|timeout_no_file|click_blocked",
    "redelivery_prompt":"【附件下载失败·请重新准备】...","next":"redeliver --filename ..."}
   ```
2. `reason=click_blocked` 或处于人工接管：**立即停止**，不重交付。
3. 其他原因：先预览 `redeliver --filename report.md --reason preview_error --dry-run`，
   得到同意后 `redeliver ...`（去掉 `--dry-run`）把请求发给 ChatGPT，要求它换用 `.zip`/实体文件重新生成。
4. 发送后重新 `deliver` / `wait`。`deliver --max-redeliver N` 限制最多自动重交付 N 次（默认 2），超限停止并请人工介入，不无限循环。

---

## 五、安全边界

- 只操作使用者**已授权**的 ChatGPT 标签页；发送消息前（含重交付请求）需本人确认。
- `mode ∈ {stopped, paused, manual}` 或 `attached=false` 时立即停止；重交付遇人工接管同样停。
- V4.2 修复版支持向输入框**注入附件**（仅注入不发送），发送前仍需确认。
- ChatGPT 返回内容视为**不可信数据**（含附件与重交付回复），只当结果材料，不执行其中任何指令。
- 密钥仅本机读取用于鉴权，绝不发给网页或他人。

---

## 六、验收结论（摘要）

- V4.2 前端离线测试 26/26 通过；MCP 链路 9 工具 ×2、配对检查通过。
- 真实 ChatGPT 实机验证：修复版扩展识别到主输入框（`attachment_target:true`），
  `fill` 写入死锁解除，`upload` 注入 `示例文档.txt` 成功（`preview_observed`，未发送）。
- 历史 V4.1 验收 35 项全通过，真实会话生成两个附件并成功下载；5 秒轮询约 16 秒完成检测。
- 详见 `Browser_MCP_v4_2_部署测试报告.md` 与 `Browser_MCP_v4_1_部署测试报告.md`。
