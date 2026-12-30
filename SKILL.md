---
name: ares-site-onboarding
description: 开发和验收 Ares 站点 SPU、商品发现、Reverse Cookie 资源接入，以及 TEST/LIVE 平台配置与发布。用于 Executor、Bundle、Profile、代理和资源更新链路；Akamai/DICK’S 是 Reverse 生产实例。普通网页抓取或非 Ares 项目不自动套用本流程。
metadata:
  version: "1.1.0"
---

# Ares 站点接入

把任务推进到可验证的产物；不要把配置保存、HTTP 200、Cookie 库存或一次旧成功视为当前端到端成功。本技能是工作流程，不携带服务实现、部署凭据或操作授权。

## 首先确定范围

读取目标仓库自身的工作约定（如 AGENTS.md / CLAUDE.md）和站点 README，确认任务属于 SPU、商品发现、Reverse 生产、解析修复还是环境配置。核对当前分支、未提交改动、目标环境和现有 MVP。优先复用当前证据，不重复已经完成的调研。

读取 [环境绑定](references/environment.md)，从接收方环境配置取得实际工作区、仓库路径、服务入口、代理、凭据引用及发布约定。未填写的值不得靠猜测补齐；先完成不依赖该值的工作，再请求必要信息。示例域名不能当成真实部署地址。

只有站点确实需要预生成 Cookie / 身份时才接入 Reverse；其他站点直接开发 Executor/Bundle。判断粒度是单个任务而不是站点：robots、sitemap XML 等文件类任务能用 Chrome 指纹直连拿到就直连，只有实测必须 Cookie 的页面（如列表页、内部接口）才复用 Reverse 身份；不要因为同站 SPU 或参考站点用了 Reverse 就沿用（Lowe's sitemap 首版照搬导致 TEST 空池全部失败）。用户说“代理与某站一致”指代理厂商和地区（读该站 Reverse 配置的 proxy.provider_id），不是复用其 Reverse 身份。Akamai 差异集中在 Reverse 的生产与验证，不另造一套 Ares 发布流程。

## 按任务加载资料

| 当前任务 | 读取 |
|---|---|
| 理解服务职责、环境隔离、平台入口 | [架构与环境](references/architecture.md)，其中地址均是部署别名 |
| SPU、商品发现、MVP、Executor/Bundle、平台验收 | [开发与发布](references/development.md)：按标题定位，商品发现在第二部分 |
| Cookie 生产、Profile、JS 执行、代理、领取与更新 | [Reverse 接入](references/reverse.md) |
| 分支、提交、MR、结构化解析 | [工程规范](references/engineering.md)：按本次变更选择部分 |
| Akamai 生产与 DICK’S 经验 | [完整实例](references/akamai-case.md)，保留实例全部章节；不得把固定队列、容量或请求数推广成通用要求 |
| 判断站点反爬类型、是否需要 Reverse | [反爬类型识别](references/antibot-identification.md) |
| 遇到异常、发布前自查 | [实战踩坑速查](references/pitfalls.md) |
| 安装到其他运行器 | [安装说明](README.md) |

参考资料包含历史案例以保留来源内容。历史分支、实例、版本、权限、Cookie 数和验收结果不是现在的事实。具体代码契约先核对接收方版本；不得向不存在的 API 发送试探性写请求。

## 执行流程

1. **明确请求契约。** 记录允许的域名与 URL、任务输入、业务请求数及顺序、代理地区、身份、重试/停止条件、商品/卖家/平台字段归属。商品发现额外明确入口来源、派生停止条件、深度/页数/派生上限和各层去重责任。
2. **先 MVP。** 使用计划上线的传输库、指纹和代理抓取真实页面；按阶段验证入口生产、列表消费或 SPU。原始响应只保存到接收方本地受控目录。用独立页面事实验证身份、SKU、价格、库存、描述、评论与对象关系，不只打印 200。
3. **实现与回归。** 在站点范围内修改 Executor/Bundle；需要 Cookie 才实现 Reverse。用 HTML/JSON/URL 专用解析器；团队规范完全禁止正则（Go `regexp`、Java `Pattern`/`Matcher` 及按正则解释参数的 `split`/`matches`/`replaceAll`/`replaceFirst`），触碰存量正则时一并替换并补边界测试。确认有意义的边界用例，运行最窄有效测试；不修改通用 Processor 或其他站点来扩大范围。
4. **准备目标环境。** 先完成依赖/provider 和所有新增 Ares 项目登记，核对 custom、存储、并发、调度，下发先关闭。新项目 TEST 与 LIVE 一起登记（同一配置分别 `create`，结果存储以同站现有项目读回为准），`create` 无法设置下发开关、默认开启，须紧接着 `manager/update` 设 `dispatch_enabled=false` 并读回核对。发布含未登记项目的 Executor 可能使整个服务启动失败。Reverse 保存站点配置会触发加载和生产，先确认目标环境及额度。
5. **完成 TEST。** 使用接收方约定的发布来源先合入所需改动再部署：Executor 为 develop；Bundles 自 2026-11-04 起不再使用 develop，MR 经代码审查合入 main，TEST/LIVE 都从 origin/main 发布，只在部署任务（`bundle-deploy-test` / `bundle-deploy-live`）区分环境；确认服务与 Bundle 版本、实际加载配置和 Processor 全实例加载。小范围任务验证 acquire → 真实业务页 → update/feedback → Parser → Delivery。下游投递成功不等于消费者已处理或数仓已入表。Bundles 提 MR 前跑根 `:spotlessCheck`（部署会跑全仓 spotless，一个格式问题会卡住所有 Bundle 发布）；`bundle-deploy-*` 默认依赖全仓 `check`，若无关模块测试因本机文件缺失必挂，先单独跑目标模块 `test`、`bundleJar` 和 `spotlessCheck`，再用 `-Pares.bundle.jar=<jar>` 发布已构建 jar，并从干净的 origin/main worktree 构建。
6. **完成 LIVE。** TEST 当前闭环通过后，按独立授权推进 LIVE（Executor 推进到 main；Bundles 已在 main，直接对同一提交执行 LIVE 部署；Bundle 合并后 TEST 与 LIVE 一起部署并分别读回全实例加载，`bundleJar -Pbundle.env=<env>` 的环境须与部署环境一致）。LIVE 独立配置、构建与验收，不复用 TEST 制品或把 TEST 成功当作 LIVE 结果。默认沿用原流程由用户执行 LIVE 服务部署；若当前用户明确另有授权，遵循该授权及运行器权限。

## Reverse 身份与资源约束

- 生产资源包含 cookies、headers、tls、proxy；消费时连同 resource_id 绑定使用。不要消费 Cookie 时重新选代理或更换浏览器身份。
- Profile 实例复用与 Cookie 池复用是不同生命周期。DICK’S 在 New 领取一次、Execute 独立复制；失败不自动换 Profile。是否复用及刷新按本站实现，不擅自增设缓存池或重领逻辑。
- 同 TLS 预设不等于已经证明网络握手完全一致；同粘性账号不等于证明跨机出口恒定。失败时比对实际请求证据，不凭猜测归因。
- 成功用最新 CookieJar 快照 update 并归还；失败 feedback(false) 淘汰。DICK’S update 失败保留有效业务结果、告警，租约自然到期；不 feedback(true) 归还旧 Cookie。
- acquire 空池不自动等价于 generate。direct 资源没有池领取租约；库存无自动有效性保证。操作前确认接收方 API 版本。
- XHR 数来自脚本与执行事件，不写死三次。区分挑战页与真实页面，导出资源后用独立会话验证。

## 工具、授权与停止条件

使用当前 harness 实际提供的文件、命令、HTTP、浏览器或连接器能力，不引用某个供应商的私有工具名。具备合适服务接口时优先使用；用户指定浏览器时遵循。没有浏览器能力就完成代码/只读准备，明确列出尚需用户操作的页面，不伪造已配置。

Consul 仅使用接收方明确配置且获授权的凭据引用，按 TEST/LIVE 与作用域选择。其他平台需要登录或重新认证时交由用户，不搜索其本地登录秘密代登。任何技能安装或历史案例都不授权外部发消息、commit、push、merge、共享服务发版或 LIVE 部署；各动作遵循本次用户授权，已有明确授权不重复请求。

遇到冲突保留未提交改动；不通过 reset、clean、stash 或强推绕过。遇到环境不明、权限不足、缺失部署值或未通过关键验收时，停止依赖该条件的修改，继续独立工作并说明具体缺口。共享服务可调用不意味着可修改或重启。

## 提 MR 前的方案对照

提 MR 或汇报“已完成”前，列“已确认方案要点 → 代码位置 → 是否一致”的核对表（方案含对话结论和设计文档）；文档与代码同时改时再核一遍文档自洽。任何偏离（包括自认为的简化或统一）必须单独说明由用户决定，不能悄悄改。MR 不修改线上仓库的 AGENTS.md / README 等规范文件，本地约定只写工作区本地文件。

## 平台实际操作与环境陷阱

- 用户给了 SOP 的平台操作，取到 SOP 原文逐步照做，不用自认为等效的捷径；交给其他执行者时把原文步骤和停止条件写进任务。
- 联调前确认共享依赖的真实入口：reverse-service 各站 live_test 默认的 JS Executor 地址可能已失效（只剩 /healthz、`/execute` 返回 404，表现为 AKAMAI_JS_EXECUTOR_REJECTED），以环境配置的当前地址为准并用 `*_LIVE_EXECUTOR_URL` 覆盖。
- 结束浏览器进程按 PID 且先确认；不要使用会 pkill 全部 Chrome 的停止命令。

## 交付证据

按本次任务实际范围给出：修改文件与理由；验证命令和结果；commit/MR/部署版本（如执行）；目标环境和配置读回；任务 ID 与各阶段结果；未验证项。隐藏 Cookie、完整 Profile、代理密码和 Token。未执行的发布不能写成完成。

填写 [验收记录模板](assets/verification-template.md) 可帮助跨运行器交接；不要为简单变更强行创建整套记录。环境绑定模板为 [environment.example.json](assets/environment.example.json)，它属于本技能的输入约定，不是服务配置格式，不会自动发布。
