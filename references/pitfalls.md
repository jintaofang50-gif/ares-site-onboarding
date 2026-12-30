# 实战踩坑速查

来自多个站点（SPU、商品发现、sitemap）TEST/LIVE 接入与修复的经验。每条给出症状、原因和做法；具体命令和平台以接收方环境为准。

## 平台登记与发布顺序

| 症状 | 原因 | 做法 |
|---|---|---|
| Executor 部署后启动失败，健康检查不过，日志出现 `invalid public entry` | 代码注册了项目，但目标环境的 Ares Manager 里没有对应项目 | 先登记项目再发布 Executor；不要"先发布、失败再补" |
| 新建项目立刻开始下发任务 | `create` 接口不能设置下发开关，默认开启 | `create` 后立即调用 `manager/update` 设 `dispatch_enabled=false`，读回核对；何时开启由各环境验收决定 |
| LIVE 缺项目，上线时再补来不及 | 只登记了 TEST | 新项目 TEST 与 LIVE 一起登记，使用同一配置，结果存储按环境选择并以同站现有项目读回为准 |
| 更新自定义配置后字段丢失 | 平台 custom 是全量替换，不做深合并 | 更新前读回完整配置，保留 `fetch_attempts` 等仍需要的字段 |

## Bundle 构建与发布

| 症状 | 原因 | 做法 |
|---|---|---|
| 发布被卡，所有 Bundle 都发不出去 | 部署任务会先跑全仓格式检查，任何一个文件格式不过都会拦住所有人 | 提 MR 前跑根项目 `spotlessCheck`，不过就 `spotlessApply` 再提交 |
| 部署任务因无关站点的测试失败而中断 | 部署任务默认依赖全仓 `check`；个别模块测试依赖作者本机文件，在其他机器必挂 | 先单独跑目标模块 test、打包与 `spotlessCheck`，确认只剩无关失败，再用预构建 jar 入口（`-Pares.bundle.jar=<jar>`）发布；无关测试修复后无需绕开 |
| 打包被环境校验拦截 | jar 的目标环境与部署环境不一致 | 分别以 `-Pbundle.env=<env>` 构建并部署 TEST/LIVE |
| 发布了带本地改动的包 | 在有未提交改动的工作区构建 | 从干净的 `origin/main` worktree 构建 |
| 同一环境重复上传被拒 | `bundleVersionCode` 已登记 | 修改 Bundle 后先递增版本号；TEST、LIVE 版本登记彼此独立 |
| LIVE 漏部署 | 合并后只部署了 TEST | Bundle 合并后 TEST 与 LIVE 一起部署（同一提交），分别读回全实例加载 |
| 分支来源搞错 | Bundles 仓库已改为 main 为唯一来源，Executor 仍用 develop | Bundles 从 `origin/main` 拉分支、MR 提给 main、经代码审查；Executor 走 develop。以仓库现行规范为准，每次操作前核对 |

## 是否接 Reverse

- 判断粒度是单个任务，不是站点。robots、sitemap XML 等文件类任务，能用浏览器指纹直连拿到就直连。
- 只有实测必须 Cookie 的页面（列表页、内部接口）才复用 Reverse 身份。
- 不要因为同站 SPU 或参考站点用了 Reverse 就沿用。反例：某站 sitemap 首版照搬 SPU 的 Reverse，TEST 池为空，文件任务全部失败。
- "代理与某站保持一致"指代理厂商和地区（从该站 Reverse 配置读 provider），不是复用其 Reverse 身份。

## 代码规范

- 团队规范禁止正则：Go `regexp`、Java `Pattern`/`Matcher`，以及按正则解释参数的 `String.split`、`matches`、`replaceAll`、`replaceFirst`。
- 改用 `net/url`、`strings`、`strconv`、标准格式解析器、逐字符判断；Java 用 `indexOf`、`String.lines()`、commons-lang `StringUtils`。
- 修改存量代码时一并替换，并补边界测试保证接受的输入与原正则一致。违反会被代码审计判为阻断项。
- MR 不修改线上仓库的规范文件（AGENTS.md / README 等），由仓库维护者统一维护；本地约定写在本地工作区文件里。

## 提 MR 与汇报

- 提 MR 或汇报完成前，列"已确认方案要点 → 代码位置 → 是否一致"的核对表。
- 任何偏离，包括自认为的简化或统一，都要单独说明，由用户决定。
- 反例：已确认"跳转到新款时直接用跳转后的页面解析、不重抓"，却为了和另一分支统一，实现成"旧款标记移除并派生新任务"，文档也跟着写错，汇报时没提。
- 文档与代码同时修改时，再核对一遍文档内部是否自洽。

## 联调环境

- 各站点实时测试里默认的共享 JS Executor 地址可能已失效（只剩健康检查，`/execute` 返回 404，表现为 JS Executor 拒绝）。以环境配置的当前入口为准，并用测试的环境变量覆盖。
- 逆向时用到的 Chrome 实例属于用户：不要用会杀掉全部 Chrome 进程的停止命令；结束进程按 PID，并先确认。
- 平台上有 SOP 的实际操作（如资产转移），取到 SOP 原文逐步执行，不用自认为等效的捷径；把原文步骤和停止条件写进委派任务。

## 测试里的陷阱

- 真实页面测试若依赖开发者本机保存的 HTML，在 CI 或他人机器上必然失败；fixture 应随仓库提交，或明确标注为本地专用。
- 只证明正则/解析器能匹配 fixture 不够，要证明字段属于正确的商品、SKU、卖家或页面区域。
