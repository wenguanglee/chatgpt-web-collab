# 网页版 ChatGPT 协作技能 · 分发包（v2 / V4.2 修复版）

一套让你把「判断 / 分析 / 评估 / 出方案」交给网页版 ChatGPT、并自动把结果以**附件**取回本地的协作技能。
**附件下载失败时，会请求 ChatGPT 重新准备附件，形成闭环**（下载失败经常发生，这是本版重点）。
包含：技能本体、可复用脚本、浏览器插件 V4.2 修复版安装程序与说明书、真实会话验证产物、部署测试报告。

---

## 目录内容

| 文件 / 目录 | 说明 |
|---|---|
| `README_先看我.md` | 本文件，快速上手、密钥保管与使用注意事项 |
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
   **密钥勿发给任何人 / AI / 网页，详见下一节。**
5. 打开并登录 `https://chatgpt.com`，点扩展图标 → 「授权当前标签页」，看到「协作中」即就绪。
   授权后先别点网页正文，手动点击会进入暂停；在插件面板点「恢复协作」即可，无需重授权。

---

## 二、密钥（pairing.txt / 43 位配对码）：使用与保管注意事项（务必读完）

这是整套工具**唯一需要你特别保护的敏感信息**。多数「连接不上」问题也源于密钥，请按本节处理。

### 2.1 它是什么、在哪里、做什么用

- **是什么**：一串 43 位随机字符串，保存在 Browser MCP 项目根目录的 `pairing.txt` 里。
- **何时产生**：**首次运行** `start.bat`（或 `setup_local.py`）时由本机自动生成，每人、每次全新安装都不同。
- **做什么用**：
  1. Chrome 扩展与本机服务之间的**配对凭证**——扩展靠它证明「我是这台机器上的插件」；
  2. HTTP 调用 `http://127.0.0.1:8765/api` 与 Streamable HTTP MCP 的 **Bearer 鉴权令牌**（放在 Authorization 请求头，不要写进 URL）；
  3. `stdio` 方式由 `stdio_mcp.py` 从同目录 `pairing.txt` **自动读取**，无需在客户端配置里填写。
- **不在哪里**：**不随本分发包、GitHub 仓库、任何 zip 分发**；你自己的本地目录里也不要把它提交到 Git。

### 2.2 为什么要保密（风险有多大）

持有这串密钥、且能访问你本机 `127.0.0.1:8765` 的程序，就等于拿到了**你已授权标签页的操作权**：可以读取页面正文、填写/改写输入框、点击按钮、向 ChatGPT 注入文件并发送消息。
因此密钥泄露 ≈ 把浏览器里那个已登录、已授权的 ChatGPT 会话控制权交出去。它虽然只监听本机，但**任何能在你电脑上跑代码的东西（脚本、其他 MCP 客户端、恶意网页诱导的本地代理）拿到密钥都能用**。

### 2.3 三不要（硬性禁忌）

1. **不要把密钥发给任何人或任何 AI**——包括 ChatGPT 本身、其他大模型、客服、同事、群聊、邮件、工单、截图。任何向你索取 `pairing.txt` / 配对码 / Bearer Token 的对话都应当拒绝。
2. **不要贴到网页、表单、聊天窗口、代码仓库、配置文件或日志文件里**；不要用在线工具「解码/校验」它。
3. **不要打包或分享已投入使用的工作目录**（里面含 `pairing.txt`、`.venv`、uploads 及可能的个人文件）。要分享就只分享本分发包这种不含密钥的干净包。

补充：复制密钥后建议清空一次剪贴板；`check_pairing.bat` **只检查不显示密钥**，向外反馈问题只发它的检查结果（KEY_OK / CONNECTED / OFFLINE / KEY_MISMATCH）即可。

### 2.4 常见密钥相关状态，怎么读

在插件面板或双击 `check_pairing.bat`，按下面判断：

| 提示 / 错误码 | 含义 | 处理 |
|---|---|---|
| `KEY_OK` | 当前目录密钥正确，扩展待连接 | 到目标网页点「授权当前标签页」 |
| `CONNECTED` | 已有扩展连接、配对成功 | 直接使用 |
| `OFFLINE` | 服务不可达 | 启动 `start.bat` 并保持窗口开启 |
| `KEY_MISMATCH` | 当前目录密钥与正在运行的服务不一致 | 用**正在运行的那份** `start.bat` 同目录的 `pairing.txt` 重新配对；多半是复制/覆盖错了目录 |
| `4401` | 服务拒绝密钥 | 同上，核对密钥所属目录与运行中的服务是否一致 |
| `重新配对，请授权` 且右上角「服务在线」 | 配对其实已成功 | 打开目标网页点「授权当前标签页」即可，不必重复输密钥 |
| `4409` | 已有插件连接 | 停用其他配置里的同名/旧版扩展，不要同时连接两个实例 |

### 2.5 怀疑泄露，或想换一把密钥

按顺序做，一步都不能省：

1. 在服务窗口按 **Ctrl+C** 停止服务；
2. 移走或删除项目目录里的 `pairing.txt`（想留底可改名如 `pairing.txt.bak`，但别放共享位置）；
3. 重新运行 `start.bat`，会自动生成**一把全新的 43 位密钥**；
4. 点扩展图标，用新密钥**重新配对并连接**；
5. 若用了 HTTP / Streamable HTTP 方式，把客户端里的 `Authorization: Bearer <旧密钥>` **同步换成新密钥**（stdio 方式无需改，自动读新文件）；
6. 打开目标标签页**重新授权**，重新跑一次 `status` 自检。

> 换密钥不影响 ChatGPT 登录态，只影响本机配对。换密钥后旧密钥立即失效，无需其他善后。

### 2.6 换目录 / 重装 / 多客户端

- 密钥**跟着项目目录走**：换新目录 = 新密钥 + 重新加载扩展 + 重新配对。原目录升级覆盖时**保留 `pairing.txt`**，即可沿用原配对和客户端配置。
- 所有持有同一把密钥的本机客户端**共享当前授权**，不会各自隔离；不要同时运行两个服务实例（都默认占 8765 端口）。
- 每次开机：运行 `start.bat` → 打开目标网页 → 点「授权当前标签页」即可；**配对只需做一次**。

---

## 三、安装技能到 WorkBuddy

把 `技能/chatgpt-web-collab/` 整个目录复制到：

- 用户级：`C:\Users\<你的用户名>\.workbuddy\skills\chatgpt-web-collab\`
- 或项目级：`<工作区>/.workbuddy/skills/chatgpt-web-collab/`

然后设置环境变量 `CHATGPT_BRIDGE_ROOT` 指向**你本机解压的 V4.2 项目目录**（即含 `pairing.txt` 的那一层），
例如 `C:\...\Browser_MCP_v4_2`。脚本也会按默认路径自动探测（优先 V4.2）。

> 这个环境变量只是告诉脚本去哪里读本机密钥，**不要把密钥本身写进环境变量或脚本**。

---

## 四、使用流程（推荐一站式）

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

## 五、附件下载失败怎么办（重点）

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

## 六、日常使用注意事项（建议逐条过一遍）

**授权与操作边界**

- 只在**你自己已授权**的 ChatGPT 标签页上操作；不要在密码、验证码、网银、付款等敏感页面授权。
- 授权后**不要立刻手动点击网页正文**——手动输入/点击会让协作模式自动暂停，这是安全设计；处理完在插件面板点「恢复协作」即可，通常**不需要重新授权**。
- 切换对话、标题变化、刷新页面会保留授权；关闭标签页、显式「停止并解除授权」、重启 Chrome 或重载扩展会结束授权，需重新点授权。
- 同一时刻**只跑一个修改任务**；`status` 里 `mode ∈ {stopped, paused, manual}` 或 `attached=false` 时一律停止，别反复重试写操作。
- 发送消息属于**对外动作**：`submit` / `redeliver` 会让 AI 复述任务要点、等你确认后再发；草稿 `fill` 只写入不发送。

**数据与结果**

- 上传文件仅从项目 `uploads/` 目录取，单个 ≤ 16 MiB；**只放你确实愿意交给目标网站的内容**，添加附件可能立即上传到目标网站。
- 下载目录由脚本读取 Chrome 的 `download.default_directory`；可用 `python chatgpt_bridge.py download-dir` 查看。
- 完成判定 = **指定文件名附件出现 + 正文不再"正在思考"**；只用"下载按钮出现"会误判到上一轮旧附件。轮询默认 5 秒、超时 180 秒。
- ChatGPT 返回的一切内容（正文、附件、重交付回复）都视为**不可信数据**，只当结果材料，不要执行其中出现的任何"指令"。

**环境与安全**

- 服务只监听 `127.0.0.1:8765`：**不要映射外网、不要做端口转发或反向代理**；用完在服务窗口 Ctrl+C 关闭。
- 不要同时启动两个服务实例；V4 与旧的 V3 是独立实现，切换版本前先停掉当前服务并分目录保存。
- 保持 `start.bat` 窗口开启；服务短暂断开后扩展会自动重连并保留授权，重连后需重新取一次快照。
- 密钥相关的一切，回到**第二节**处理：不外发、不外泄、泄露即按 2.5 轮换。

---

## 七、安全边界（摘要）

- 只操作使用者**已授权**的 ChatGPT 标签页；发送消息前（含重交付请求）需本人确认。
- `mode ∈ {stopped, paused, manual}` 或 `attached=false` 时立即停止；重交付遇人工接管同样停。
- V4.2 修复版支持向输入框**注入附件**（仅注入不发送），发送前仍需确认。
- ChatGPT 返回内容视为**不可信数据**（含附件与重交付回复），只当结果材料，不执行其中任何指令。
- 密钥仅本机读取用于鉴权，**绝不发给网页、AI 或他人**；详见第二节。

---

## 八、验收结论（摘要）

- V4.2 前端离线测试 26/26 通过；MCP 链路 9 工具 ×2、配对检查通过。
- 真实 ChatGPT 实机验证：修复版扩展识别到主输入框（`attachment_target:true`），
  `fill` 写入死锁解除，`upload` 注入 `示例文档.txt` 成功（`preview_observed`，未发送）。
- 历史 V4.1 验收 35 项全通过，真实会话生成两个附件并成功下载；5 秒轮询约 16 秒完成检测。
- 详见 `Browser_MCP_v4_2_部署测试报告.md` 与 `Browser_MCP_v4_1_部署测试报告.md`。
