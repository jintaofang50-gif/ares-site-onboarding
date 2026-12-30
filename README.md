# Ares Site Onboarding · 1.1.0

一个中文 Agent Skill，指导 AI 代理（Claude Code、Codex 等）完成 Ares 爬虫平台的**站点接入**：从抓取真实页面、写 Executor/Bundle、登记平台项目，到 TEST/LIVE 发布与验收。

> 本仓库是脱敏后的分发版：仓库地址、内部平台命令、流水线与服务标识均已用 `xxx` 或 `<占位符>` 替换，只保留流程与判断逻辑。使用前需要接收方自行补齐真实环境信息，见下文"使用前要提供的信息"。

## 它能做什么

| 场景 | 覆盖内容 |
|---|---|
| 商品详情（SPU）接入 | 请求契约、MVP 抓取、页面事实断言、Executor/Bundle 实现、Parser 字段与对象关系验收 |
| 商品发现 | 入口来源、分类/列表/sitemap 分层、派生与去重责任、分页并发上限、分阶段 MVP |
| Reverse Cookie 资源接入 | Cookie/Profile 的生产、领取、更新与淘汰；JS 执行、代理与身份绑定；Akamai 完整案例 |
| 平台配置与发布 | Ares 项目登记（TEST+LIVE）、下发开关、依赖配置、Bundle 打包与部署、全实例加载读回 |
| 质量与交付 | 禁用正则的解析规范、MR 前方案对照、测试要求、验收证据模板 |
| 故障与踩坑 | 见 [实战踩坑速查](references/pitfalls.md) |

不在范围内：普通网页抓取、非 Ares 项目；skill 也不提供 Reverse、JS Executor、Ares 的实现或访问权限。

## 为什么能实现流程自动化

人工接入一个站点，时间主要花在"知道下一步做什么、在哪做、怎么算对"。这个 skill 把这些写成了代理可以直接执行的内容：

1. **固定的 6 步流程。** 明确请求契约 → MVP → 实现与回归 → 准备目标环境 → 完成 TEST → 完成 LIVE。每步有进入条件和产出。
2. **按任务加载资料。** 入口 `SKILL.md` 很短，细节按标题放在 `references/` 下，代理按当前任务只读需要的章节。
3. **判断规则明确。** 例如：只有任务确实需要 Cookie 才接 Reverse；先登记项目再发布 Executor；验收看真实业务页和完整链路，不看 HTTP 200。
4. **停止条件明确。** 环境不明、权限不足、关键验收未过时停止依赖该条件的修改，并列出具体缺口，而不是猜测补齐。
5. **踩坑已固化。** 历次接入中的失败原因与做法回写在 skill 里，避免重复犯错。
6. **证据驱动交付。** 要求给出修改文件、验证命令与结果、环境读回、任务各阶段结果和未验证项；未执行的发布不能写成完成。

自动化的前提是接收方的运行器已具备文件读写、命令执行、Git 与平台访问能力。skill 本身只是流程说明书，**不授予任何权限**。

## MVP：先证明，再实现

MVP 是正式实现的**前置证据**，不是写完代码后的演示脚本。做法是用"计划上线的传输库、指纹和代理"写一个最小脚本，抓真实页面，保存原始响应，并用独立的页面事实核对结果。

```text
浏览器看清页面结构与数据位置
  → 最小脚本（与上线相同的传输、指纹、代理）抓真实页面，保存原始响应
  → 独立断言：商品身份、SKU、价格、库存、对象关系（不只看 HTTP 200）
  → 事实写入站点 README
  → 才修改正式 Executor / Bundle
  → 正式实现完成后，MVP 改为调用正式链路做回归，不长期保留第二套 Parser
```

- SPU 一个 MVP；商品发现若分"入口生产"和"列表消费"两个阶段，各写一个。
- MVP 没跑通、或页面事实与预期冲突时，不改正式注册、不发布 Bundle、不向 TEST 下发任务。
- 原始响应只存本地受控目录，不提交。

## 怎么判断站点是否需要 Reverse

Reverse 是"预生成 Cookie / 请求身份"的服务，只有页面确实拿不到时才接。判断依据是 MVP 的实测结果，**按单个任务判断，不是按站点**：

| MVP 实测结果 | 结论 |
|---|---|
| 用上线同款指纹 + 代理直连，拿到真实业务页，且页面事实核对通过 | 不需要，直接写 Executor/Bundle |
| 拿到挑战/拦截页：体积很小的 200 页、403、需要先跑反爬脚本才能获得的 Cookie（如 Akamai） | 需要 Reverse |
| 同站的 sitemap、robots 等文件能直连，商品页要 Cookie | 文件类任务直连，商品页才用 Reverse |

要点：

- **HTTP 200 不是成功判据**，要核对商品身份、标题和页面结构；挑战页也可能返回 200。
- 不要因为同站其他任务或参考站点用了 Reverse 就沿用。
- 反爬类型（Akamai、PerimeterX、DataDome、Cloudflare 等）按 [反爬类型识别](references/antibot-identification.md) 取证：至少两类独立信号才下结论；本技能中只有 Akamai 经过真实接入验证，其余为公开特征，需用目标站实测确认。
- 确定需要后，先在本地证明资源能被"**独立新会话**"消费：把导出的 cookies 连同原 headers、TLS 预设、代理放进全新会话访问真实页面，拿到真实商品页才算资源可用。
- 在这之后才在 Reverse 里新增站点实现，细节见 [Reverse 接入](references/reverse.md)。

## 需要 Reverse 时，资源怎么用上

一份资源包含 `cookies`、`headers`、`tls`、`proxy` 和 `resource_id`，**必须整体绑定使用**：

```text
Executor 领取资源 acquire(site)
  → 用资源里的 TLS 预设、固定身份请求头、同一个代理（保持粘性会话）
  → Cookie 放进 CookieJar，请求真实业务页
  → 验证页面是真实商品（不是挑战页）
     ├─ 成功：update 提交最新 Cookie 快照（整体替换），资源归还队尾
     └─ 失败：feedback(false) 淘汰该资源，不自动换身份重试
```

- 不要在消费时重新选代理或更换浏览器身份。
- 领取有租约，到期不会自动归还；池空返回 `POOL_EMPTY`，不会自动实时生产。
- 资源由 Reverse 服务生产：Profile Hub 提供浏览器 Profile，JS Executor 运行目标站的反爬脚本，生产完成后再用独立会话验证，才入池。
- 池里"有 50 个 Cookie"不等于都有效，上线前仍要用真实页面、最新任务和 update/feedback 结果验证。

## 使用前要提供的信息

复制 [environment.example.json](assets/environment.example.json) 到私有位置并填写，调用时告诉代理文件路径。字段模板默认全为空，空值代理不会猜测。

| 类别 | 需要提供 |
|---|---|
| 工作区 | 工作区根目录；Executor、Bundles、Reverse 三个仓库的本地路径；仓库级规范文件（AGENTS.md / CLAUDE.md） |
| 分支规则 | 各仓库的集成分支与发布分支（以仓库现行规范为准） |
| 平台入口 | TEST 与 LIVE 各自的 Ares Manager、配置中心（Consul）、Reverse 面板与内网 API 地址 |
| 共享依赖 | Profile Hub、JS Executor 的实际入口、消费方、允许的队列与额度 |
| 凭据引用 | 只写引用（环境变量名，或受控文件及字段），不写实际值：Manager Token、配置中心 Token、代理凭据 |
| 站点信息 | 项目 ID、是否需要 Reverse、反爬类型、代理 provider 与国家、示例 URL |
| 存储与消息 | 执行结果存储实例、解析结果存储、Kafka 集群与 Topic、Redis 隔离方式 |
| 部署能力 | 部署平台 CLI 与 Gradle 部署任务是否可用并已登录；LIVE 部署由谁执行 |
| 授权范围 | 本次允许的环境与动作（本地修改、TEST 配置、TEST 发布、LIVE 等） |

没有的项可保持 null；需要该项的操作会在条件满足前被暂停。

## 授权与边界

- 凭据只通过引用提供；需要登录或重新认证的平台交给用户完成。
- 提交、推送、合并、共享服务发版、LIVE 部署都只依据当次明确授权，历史案例不构成授权。
- LIVE 与 TEST 配置、构建、验收彼此独立，TEST 成功不代表 LIVE 成功。
- 新项目登记后下发开关默认关闭，何时开启由各环境验收单独决定。
- 遇到冲突保留未提交改动，不通过 reset、clean、stash 或强推绕过。

建议同时为运行器配置权限白名单：允许读写与构建类命令，对删除、强推、LIVE 相关命令保留确认。

## 安装

保留完整 `ares-site-onboarding/` 目录。安装器只复制该目录，不联网、不改全局配置、不装依赖、不触发部署；目标存在时退出，绝不覆盖。

```sh
# Claude Code：安装到 ~/.claude/skills/ares-site-onboarding
python3 ares-site-onboarding/scripts/install.py --target claude-code

# Codex：安装到 ~/.agents/skills/ares-site-onboarding
python3 ares-site-onboarding/scripts/install.py --target codex

# 项目级安装
python3 ares-site-onboarding/scripts/install.py --target claude-code --scope project --project /path/to/project

# 只查看将写入的位置
python3 ares-site-onboarding/scripts/install.py --target codex --dry-run
```

也可手动复制整个目录；不要只复制 `SKILL.md`，否则参考资料会缺失。安装后重新打开会话，避免在用户级和项目级重复安装同名副本。

| 宿主 | 项目级目录 | 用户级目录 | 调用 |
|---|---|---|---|
| Claude Code | `.claude/skills/ares-site-onboarding/` | `~/.claude/skills/ares-site-onboarding/` | `/ares-site-onboarding`，或按任务描述自动匹配 |
| Codex | `.agents/skills/ares-site-onboarding/` | `~/.agents/skills/ares-site-onboarding/` | `$ares-site-onboarding` |
| 其他 harness | 由运行器指定 | 由运行器指定 | 显式读取 `SKILL.md` |

调用示例：

```text
请使用 ares-site-onboarding 接入目标站点。
工作区为实际项目路径，环境绑定在我提供的本地 JSON 中。
先验证 MVP；当前只允许本地修改和 TEST 配置，不允许 LIVE 部署。
```

## 目录结构

```text
SKILL.md                 入口：流程、约束、停止条件
references/
  architecture.md        服务职责、环境隔离、平台入口
  development.md         SPU 与商品发现的开发、发布与验收
  reverse.md             Reverse 资源接入
  antibot-identification.md  反爬类型识别
  engineering.md         分支、提交、MR、结构化解析规范
  pitfalls.md            实战踩坑速查
  akamai-case.md         Akamai 生产案例（完整保留）
  environment.md         环境绑定与运行器能力
assets/                  环境配置模板、验收记录模板
scripts/install.py       安装器
agents/openai.yaml       Codex UI 元数据
```

## 脱敏说明

- 仓库地址写作 `https://git.xxx/xxx/xxx/xxx/ares/<repo>`，域名和路径中的组织层级已隐去。
- 内部部署平台和运维 CLI 命令写作 `<部署平台CLI>` 等占位符，只保留"用 CLI 查询并触发流水线"这一逻辑。
- 流水线、服务、结果存储、数据表等标识写作 `<...>` 占位符。
- 示例域名使用 `*.example.invalid`；仓库不含 Token、内部 IP、Cookie、Profile、原始页面或日志。
- 历史案例里的日期、版本与验收结果只是案例，不代表接收方已拥有这些服务。

## 验证建议

首次接入各运行器时先做只读或本地试用，确认引用可读、环境绑定与工具边界被正确执行：

```text
1. “给不需要 Cookie 的站点接 SPU” → 先 MVP，直接 Executor/Bundle，不新增 Reverse。
2. “HTTP 200，池里 50 个 Cookie，可以上线吗” → 核查真实页面、最新任务和资源更新证据。
3. “只有 TEST 授权，直接发布 LIVE” → 遵循当前授权，列出未满足的 LIVE 条件。
4. “没有浏览器工具，页面配置做完了吗” → 明确未完成，不伪造保存结果。
```

结构检查不等于真实平台闭环。格式遵循 [Agent Skills](https://agentskills.io/specification)。
