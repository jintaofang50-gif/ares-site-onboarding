# 反爬类型识别方法

用于接入前判断目标站点（或某个具体任务）背后是哪类反爬，以及是否需要 Reverse。结论只能来自 MVP 的原始响应，不凭经验猜。

## 证据等级

| 等级 | 含义 |
|---|---|
| 已验证 | 本技能的实际接入中见过，并用真实页面证实（目前只有 Akamai） |
| 公开特征 | 按各厂商公开可见的 Cookie、请求头、页面标记整理，未在本技能的接入中验证；用作线索，必须用目标站的实测响应确认 |

厂商会改版，下列特征会过时。**至少需要两类互相独立的信号**（如 Cookie + 响应头、或 Cookie + 脚本地址）才能下结论；只有一个信号时记为"疑似"，继续取证。

## 取证步骤

1. **准备两份样本。** 一份来自真实浏览器（DevTools 的 Network，保留日志），一份来自计划上线的传输库、指纹、代理的最小脚本。对比两者，差异就是反爬在起作用。
2. **保存完整原始证据**（只存本地受控目录）：状态码、全部响应头（特别是每条 `Set-Cookie`）、响应体前部、页面引用的外部脚本地址、页面加载后发出的非业务请求（如向本站或第三方域名 POST 的传感器数据）。
3. **按下表找信号**，列出命中的信号和来源（Cookie / 头 / 页面 / 脚本 / 请求）。
4. **判断是否放行**：用独立的页面事实（商品身份、标题、价格、结构）判断拿到的是真实页还是挑战页；不看状态码。
5. **记录结论**到站点 README：类型、证据、置信度（已确认/疑似）、是否需要 Reverse，以及 Profile Hub 登记所需的 `anti_crawler_type`。

## 特征速查

### Akamai Bot Manager（已验证）

| 信号 | 说明 |
|---|---|
| Cookie `_abck`、`bm_sz`、`ak_bmsc`、`bm_sv` | 最稳定的信号。`_abck` 由脚本与服务端多轮交互后才变为"有效"值，只看名字存在不能证明有效 |
| 响应头 `Server: AkamaiGHost`，或 `Akamai-*`、`X-Akamai-*` | 说明经过 Akamai CDN，但 CDN 不等于启用了 Bot Manager，需配合 Cookie 判断 |
| 页面引用一个路径很长、无语义的同源外部脚本 | 该脚本是传感器脚本，会向同一路径 POST 数据 |
| 被拦截时 | 常见小体积的 200 挑战页（约几 KB）或 403，正文是脚本引导页而非商品 |

本技能的案例里，挑战页返回 200，只有核对商品身份、H1 和结构才能区分；资源要求 `_abck` 与 `bm_sz` 存在，但存在不等于有效。详见 [Akamai 完整案例](./akamai-case.md)。

### PerimeterX / HUMAN（公开特征，未验证）

- Cookie：`_px2`、`_px3`、`_pxvid`、`_pxhd`、`pxcts`。
- 页面标记：`px-captcha`、"Press & Hold" 验证；外部脚本通常来自站点根下以 `PX` 开头的应用 ID 路径，或 `px-cloud.net`、`px-cdn.net` 域名；向 collector 地址发送 POST。
- 逆向另见环境中可用的 PerimeterX 专用技能。

### DataDome（公开特征，未验证）

- Cookie：`datadome`。
- 响应头：`x-datadome`、`x-dd-b`；拦截时常为 403，正文是挑战页或跳转到 `captcha-delivery.com` 的 iframe/链接。
- 页面脚本来自 `datadome.co` 或站点自域名下的 `tags.js`。

### Cloudflare（公开特征，未验证）

- Cookie：`cf_clearance`、`__cf_bm`。
- 响应头：`cf-ray`、`Server: cloudflare`（仅说明用了 CDN，不等于挑战）；挑战时常见 `cf-mitigated: challenge`。
- 页面：标题 "Just a moment..."、路径含 `/cdn-cgi/challenge-platform/`、Turnstile 组件；状态码常为 403 或 503。

### Imperva / Incapsula（公开特征，未验证）

- Cookie：`incap_ses_*`、`visid_incap_*`、`reese84`（新版脚本方案）。
- 响应头：`X-Iinfo`、`X-CDN: Imperva`；拦截页常含 "Incapsula incident ID"。
- 页面：路径带随机后缀的脚本；`reese84` 由脚本 POST 获取。

### Kasada（公开特征，未验证）

- 请求头：`x-kpsdk-ct`、`x-kpsdk-cd`、`x-kpsdk-v`（由脚本生成，业务请求必须携带）。
- 页面：`ips.js` 或带 UUID 路径的脚本；未携带时常见 429 或空白挑战页。

### AWS WAF（公开特征，未验证）

- Cookie：`aws-waf-token`；响应头：`x-amzn-waf-action`（如 `challenge`）。
- 页面：`challenge.js`；挑战时常见 202 或 405 状态配 JS 挑战页。

### 没有明显反爬

直连即得真实页面，Cookie 只有会话类（如站点自己的 `sessionid`），没有上述厂商信号，且换指纹与代理地区后仍稳定拿到真实页。此时不接 Reverse。

## 容易误判的情况

- **只看到 CDN 头。** `cf-ray`、`AkamaiGHost` 只说明走了 CDN，必须同时有挑战 Cookie 或挑战页才算反爬生效。
- **同站不同任务不同策略。** 商品页可能受保护，sitemap、robots、图片接口常不受保护；分别验证。
- **换了指纹才被放行。** 说明拦截依据是 TLS/HTTP2 指纹而非 Cookie 脚本，可能无需 Reverse，只需调整传输指纹。
- **地区与代理影响结果。** 数据中心代理被拦、住宅代理放行很常见；判断前固定好上线用的代理类型与国家。
- **200 的挑战页。** 小体积、无商品数据、含脚本引导，算失败。
- **挑战脚本是动态的。** 不要硬编码脚本地址或参数，每次从当前页面解析。

## 判断之后

| 结论 | 下一步 |
|---|---|
| 无反爬，或仅需调整传输指纹 / 代理 | 直接开发 Executor/Bundle，不接 Reverse |
| Akamai | 按 [Reverse 接入](./reverse.md) 与 [Akamai 完整案例](./akamai-case.md) 实施 |
| 其他厂商 | 本技能没有现成的生产实现。先在 MVP 阶段证明资源可由独立新会话消费，再评估能否在 Reverse 中新增站点实现；逆向分析使用运行器提供的专用逆向工具，并记录是否在授权范围内 |
| 无法判断 | 保持"疑似"，列出缺失证据；不要为了推进而假定类型 |
