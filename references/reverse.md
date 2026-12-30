> 分发版参考：保留源文档的章节、流程与实例；内部地址、人员、服务标识和本机路径已替换为示例别名。所有 `.example.invalid` 地址均不可执行，不证明接收方已有服务。正文历史成功、权限与部署记录不是当前环境事实；以 environment.md 和当前任务授权为准。

# Reverse 资源接入指南

本指南负责需要预生成 Cookie / 请求身份的站点。Akamai 与普通站点在 Ares 流程中的主要差异，集中在 Reverse 的生产实现；Executor、Bundle、项目登记、发布与验收仍遵循 [公共开发指南](./development.md)。

不需要预生成 Cookie 的站点直接接入 Executor/Bundle，不为其创建空 Cookie 生产项目。需要 Reverse 的站点应先证明资源能够由独立新会话消费，再进入正式平台链路。

## 是否需要 Reverse：判断阶梯

按单个任务而不是按站点判断，依据是本地 MVP 的实测证据：

1. 用浏览器确认页面数据位置（HTML 内嵌 JSON 或 XHR），并按 [反爬类型识别](./antibot-identification.md) 取证、判断类型。
2. 用计划上线的传输库、指纹和代理直连抓取，保存原始响应。
3. 核对页面事实（商品身份、标题、结构）。拿到真实业务页则不需要 Reverse；拿到挑战/拦截页（小体积 200、403、依赖反爬脚本生成的 Cookie）则需要。HTTP 200 不是成功判据。
4. robots、sitemap XML 等文件类任务通常可直连，不因同站商品页需要 Cookie 就沿用 Reverse。
5. 确定需要后，先本地证明导出的 cookies 连同原 headers、TLS 预设、代理放入独立新会话仍能访问真实页面，再实现 Reverse 站点。

## 接入顺序与边界

1. 确定资源契约：cookies、headers、tls、proxy 的结构，消费者需要哪些字段，哪些身份属性必须绑定。
2. 验证本地生产 MVP：正确代理、传输指纹、实际业务页面及独立新会话消费；不能仅检查 HTTP 200。
3. 明确 Profile 来源和生命周期。需要 JS 执行的生产实现才使用 JS Executor；不能假设所有 Reverse 站点都需要它。
4. 在 Reverse 新增站点实现并注册，复用框架代理、请求和资源接口；不在站点内另写 Redis 队列或租约实现。
5. 在目标环境准备依赖、provider、全局和站点配置。保存会触发加载与生产，需核对额度和环境。
6. Executor 领取完整资源，在本次请求中保持身份，成功更新最新 Cookie，失败淘汰；直接生成与池租约验收分开。
7. 回到公共发布流程完成 TEST 闭环、main 推进与 LIVE 验收。服务器与地址统一查 [环境手册](./architecture.md)。

## 框架契约与站点策略的区别

- Reverse 框架管理资源池、租约、更新、反馈、限额及热更新；Payload 四个身份字段支持可序列化 JSON，不强制使用 Cookie 名值 map。
- 生产站点负责获取资源及有效性验证；哪些 Cookie、Profile、页面和请求头有效必须按本站真实样例确定。
- 消费站点负责业务页面识别与资源反馈；不能把失败挑战页交给 Parser 作为正常商品。
- DICK’S 的 Chrome 154 队列、US 代理、页面选择、XHR 流程及 50/3/2000 容量是本站实例，不是新站点默认常量。

## 配置与 Akamai 生产实例

以下完整承接 Akamai 指南的配置、Profile、生产与消费章节，明确其中以 DICK’S 为名的段落均为实例。独立的 [Akamai 完整文档](./akamai-case.md) 继续保留，供复现整个开发过程；通用资源契约以后在本指南维护，实例保留其日期和事实。

## 3. 配置分别放在哪里

| 配置内容 | 保存位置 | 维护方式 |
|---|---|---|
| Reverse 监听、Redis、服务 Consul、代理 Consul、日志 | Reverse 各环境 YAML | 部署配置；不通过站点 params 设置 |
| Profile Hub / JS Executor 地址、生产总预算、领取租约 | Consul `reverse_service/config` | 全局 JSON，影响全部站点；修改时合并字段，不覆盖已有其他设置 |
| DICK’S 队列、生产并发、日额度、站点参数 | Consul `reverse_service/dicks` | 优先通过对应环境 Reverse 控制台保存，会热更新 |
| 代理供应商连接与凭据 | Consul `ares/proxies/v1/providers/oxylabs-direct` | 对应环境 Consul；站点只引用 provider ID |
| Executor 的 Reverse 服务地址 | Executor 各环境 YAML 的 `reverse_service.url` | 进程级设置，可由环境变量覆盖 |
| 项目并发、重试、存储、custom、下发开关 | 对应环境 Ares 项目详情 | 内置浏览器配置并重新读取确认 |
| Parser / Delivery 与下游环境 | Bundle 代码、构建环境与版本 | 按 TEST/LIVE 分别构建发布，不能把 TEST 制品直接用于 LIVE |

本地现有配置入口是 `ares-crawler-go-executor/configs/ares-crawler-go-executor.{test,live}.yaml` 和 `reverse-service-develop/configs/reverse-service.{test,live}.yaml`。其中可能包含凭据：只在对应受授权环境使用，不抄进文档、截图、MR 或聊天。读取时只输出指定的非敏感字段。

Consul Token 有作用域：Executor Token 可读 Ares 配置，Reverse 服务 Token 可读 `reverse_service/`，代理 SDK 还有独立 `ares_proxy.consul.token`。UI 看不到目录或返回 404，先核对 Token 权限；不要据此新建空目录或覆盖原配置。2026-11-03 已分别使用本地 LIVE Token 登录核查，未改动凭据。

## 4. Profile：登记、领取与原生复用

1. 在 Profile Hub 中登记消费方 `site`、允许的队列、反爬类型和额度；确认对应库存非空。
2. 使用当前部署有效接口 `POST /profile-hub/api/v1/profiles/acquire`，不要使用旧文档中的 `/v1/projects/{projectId}/profiles`。
3. DICK’S 当前只用 cloakbrowser、macOS Chrome 154；这属于 DICK’S 站点约定，新站点需独立验证。

```json
{"site":"dicks","queue":"macos_cloakbrowser_chrome_154","anti_crawler_type":"akamai"}
```

`reverse_service/config` 的 `profile.base_url` 填**根地址** `http://profile-hub.internal.example.invalid:8080`，客户端自动追加领取路径。JS Executor 的根地址为 `http://js-executor.internal.example.invalid:8080`。TEST/LIVE 共用这两个依赖，但各自保存配置。不要在每个站点 params 重复设置它们。

DICK’S 在站点 `New()` 中调用 `utils.NewProfileClient(ctx).Acquire(...)` 一次，把结果作为只读 JSON 保存在实例内存；后续 `Execute()` 独立复制后使用。这是框架实例生命周期复用，不是额外缓存池，也不是整个集群只领取一次。

- 每节点每实例分别领取；重启或配置热更新导致实例重建时会再领取。
- 单次执行失败不会自动换 Profile；没有失败刷新、自动归还或定时轮换。
- 构造时领取失败会导致启动失败，或热更新失败并保留原实例。
- Profile Hub 的 Acquire 是一次消费，超时也可能已消费；不能盲目重试。
- Profile Hub 额度 0 表示禁止领取；Reverse `daily_quota=0` 表示不限，含义不同。
- 浏览器事实用于 rv8；headersProfile 和 tlsProfile 用于生产/消费请求。Cookie、页面 URL 和代理会话是每次执行的独立状态，不写回共享 Profile。

完整契约见 Reverse Profile 文档（工作区路径：`reverse-service-develop/docs/profile.md`）。不要再使用固定 `/etc/reverse-service/dicks/browser-facts.json` 文件或混用其他平台队列作为当前流程。

## 5. Reverse 与代理资源配置

### 5.1 全局配置

在 Consul `reverse_service/config` 中保留原配置并核对以下字段。2026-11-03 LIVE 页面实测值如下；TEST 的两个依赖地址已确认，其余全局数值发布前应在 TEST 单独读取，不默认等同 LIVE。

```json
{
  "process_production_concurrency": 200,
  "production_timeout": "3m",
  "feedback_timeout": "30m",
  "replenish_interval": "3s",
  "replenish_max_interval": "15s",
  "direct_capacity": 50,
  "profile": {"base_url": "http://profile-hub.internal.example.invalid:8080"},
  "js_executor": {"base_url": "http://js-executor.internal.example.invalid:8080"}
}
```

这是现状记录，不是新环境必须照搬的容量推荐。`process_production_concurrency` 限制本进程所有站点后台/direct 的实际执行数；`production_timeout` 覆盖排队和完整生产；`feedback_timeout` 是领取后的租约，不是 Cookie 的有效期。源码默认生产预算 10 秒、租约 30 秒，不能误认为已部署环境也使用默认值。全局生产预算需覆盖多次页面、脚本、XHR 和独立会话验证。

### 5.2 DICK’S 站点配置（TEST / LIVE）

两个环境都在各自 Reverse 控制台选择 `dicks`，保存以下四字段结构。TEST 已使用，LIVE 已于 2026-11-03 保存并显示已加载。

```json
{
  "queue_capacity": 50,
  "production_concurrency": 3,
  "daily_quota": 2000,
  "params": {
    "proxy": {"country":"US","provider_id":"oxylabs-direct","scheme":"http"},
    "timezone": "America/Chicago",
    "url": "https://www.dickssportinggoods.com/p/adidas-womens-samba-og-shoes-24adiwsmbgblckgrnftw/24adiwsmbgblckgrnftw/"
  }
}
```

容量 50 是“待领取资源 + 生产预留”的补池阈值，不包含借出的租约；归还后队列可能暂时超过 50。并发 3 是跨节点后台生产上限，不限制 direct。日额度 2000 只计北京时间当日成功后台入池；失败不计，update/feedback 归还不重复计数。

站点 Key 只支持上述四字段。不要加入 `enabled`、`production_paused`、`options`、`max_total` 或站点级服务连接。保存后自动尝试加载和补池，**不是仅保存一个未启用草稿**。仓库示例中的 1/1/5 只是小容量样例，不是当前 TEST/LIVE 配额。

### 5.3 代理配置检查

1. 目标环境必须有 `ares/proxies/v1/providers/oxylabs-direct`；不能放在同级 `ares/proxies/v1/oxylabs-direct`。
2. 解析 Value 为 JSON，并按 SDK 核对 `adapter=oxylabs`、`config.scheme`、host、port、username/password 字段。LIVE 已核对为 HTTP、`pr.oxylabs.io:7777`，凭据不在本文记录。
3. 确认错误的同级 Key 不存在；保存后重新读取，而不是只看目录里有名字。
4. Reverse YAML 的 `ares_proxy.consul.addr/token/prefix` 与 `consul.address/token/config_prefix` 是两套配置。前者读代理，后者读 Reverse 运行策略，不自动回退。
5. 每次生产选择 US 粘性代理，生成固定会话的实际账号；资源交付原 proxy，Executor 不重新选择 provider 或生成新 sticky key。

同账号/会话字符串不等于已经证明跨机器出口 IP 永远不变。真实复用失败时，应对比生产节点和消费节点的实际出口、会话有效时长及网络请求特征；不要直接认定 Cookie 老化。

## 6. 开发顺序与生产请求契约

先建立本地 MVP，确认生产、独立消费、Parser 输出和原始页面事实，再修改正式实现。新站点的 README 应先写清：允许域名/URL、脚本入口、业务请求数量、超时、重试、代理、页面成功与下架判据，以及是否追加评论等请求。

DICK’S 当前流程：

1. 用同一身份 GET 商品 URL。真实商品页可跳过挑战；挑战页只接受有合法入口的 200/403。
2. 从当前 HTML 解析同源 HTTPS 挑战脚本地址并下载 JS；不硬编码动态 URL。DICK’S 用带 `v` 查询参数的首个匹配外部 script，新站点不能直接照抄。
3. 把本次 HTML、JS、页面/脚本 URL、时区、非 HttpOnly Cookie 和 browser facts 交给 JS Executor 的 `external_http` 模式。
4. rv8 执行脚本，Reverse 根据等待事件代发 HTTP，回填状态、响应头和正文；同 requestId 不重复发送，失败取消 Isolate。
5. 完成后重新 GET 商品页，验证商品身份、标题和页面结构。
6. 导出 Cookie，与原 headers/TLS/proxy 一起放入**独立新会话**再次访问商品页；通过后返回该验证会话的最新 Cookie。

挑战路径业务请求数为 `4 + 实际不同 XHR 数`，已是商品页时为 2 次；重定向会增加实际网络请求。历史观察到 3 条 XHR，不代表协议固定要求 3 条。轨迹/事件和请求触发来自所运行的脚本及 rv8 环境，不能在 Reverse 写死循环三次代替事件协议；排查时记录实际脚本版本、输入 Profile、事件和 requestId。JS Executor 本身关闭真实目标网络，目标请求由 Reverse 的 gorequests 代发。

DICK’S 当前单次目标请求预算 25 秒，JS 执行及代发回填共享 30 秒预算，同时受框架总生产预算限制；响应上限 8 MiB，提交引擎的挑战 HTML 上限 1 MiB。详细实现见 Reverse 站点 README（工作区路径：`reverse-service-develop/internal/sites/dicks/README.md`）。

**HTTP 200 不是成功判据。** 约 2.5 KB 的 Akamai 挑战页也可能返回 200；必须验证 URL 商品身份、H1 和结构化状态。404/410 也要确认真实下架页面，不能把拦截页作为商品下架结果投递。

## 7. 消费资源、TLS 和 Cookie 更新

### 7.1 领取的内容

`POST <对应环境根路径>/api/v1/resources/acquire`，请求 `{"site":"dicks"}`。检查 HTTP、`status`、`code` 和 data，不只检查 200。成功 data 平铺包含 `resource_id`、`create_timestamp`、`cookies`、`headers`、`tls`、`proxy`。

DICK’S 至少要求 `_abck` 和 `bm_sz`，但存在这两个字段也不能替代页面验证。

| 身份部分 | 当前行为与约束 |
|---|---|
| TLS | Reverse 和 Executor 均使用 gorequests v0.1.1 的 `chrome-154` 预设；Profile Hub TLS 描述映射到预设，不是完整重放采集到的原始 TLS 参数 |
| 固定身份请求头 | 同份 User-Agent、Accept-Language、Sec-CH-UA、Sec-CH-UA-Mobile、Sec-CH-UA-Platform；页面 Accept 随资源交付 |
| 请求场景头 | 页面 GET 与 XHR 的 Content-Type、Origin、Referer、Sec-Fetch-* 应各按场景定义；不能盲目复制 XHR 全部请求头到商品页 |
| Cookie | 由 CookieJar 发送和接收 Set-Cookie；不能固定拼接领取时的旧 Cookie 字符串 |
| 代理 | 使用领取资源的完整 proxy，保持粘性会话；不重新分配代理 |

当前已传递同一 TLS 预设及身份头，但完整网络 TLS/HTTP2 特征、请求头顺序和跨机器出口未完成对照测量；Executor 对 UA/Client Hints/平台的交叉校验仍有限，不能写成“已证明网络身份完全一致”。

DICK’S 当前 cookies 是名称/值 map，丢失完整 Domain/Path/Expires 属性；Executor 按目标域和 `/` 路径重建 Jar。同名不同路径 Cookie 不能由这个 map 完整表达。框架 Payload 支持任意 JSON，这个限制来自 DICK’S 生产与消费契约，不是 Reverse 必须只支持 map。

### 7.2 资源生命周期

```text
队列 rs:{site}:resources
  → acquire 出队
  → rs:{site}:lease:<resource_id>（有 TTL 的领取租约）
     ├─ update：顶层合并 Payload，归还队尾，结束租约
     ├─ feedback(true)：原样归还，结束租约
     ├─ feedback(false)：丢弃，结束租约
     └─ 租约过期：删除，不自动归还
```

资源本身没有自动过期时间，队列数量不是“当前有效 Cookie 数量”。当前 DICK’S 不按 `create_timestamp` 自动淘汰旧资源，也没有周期复验所有队列 Cookie。

成功抓取（包括可靠识别的下架页）调用同目录 `/update`：

```json
{"site":"dicks","resource_id":"<本次领取ID>","cookies":{"<cookie-name>":"<当前Jar中的值>"}}
```

发送适用于最终 URL 的完整最新 Cookie 快照，包含新值、轮换并排除已删除/过期项。只更新 cookies，保留原 headers/tls/proxy；cookies 是整体替换，不是按单个名称合并。失败调用 `/feedback`，`result=false`。成功后的 update 失败只记录警告，不丢弃已获取的有效业务结果，不再用 feedback(true) 归还旧 Cookie，也不重新抓页面；未归还租约按原 TTL 到期。

`acquire` 空池返回 404 `POOL_EMPTY`，不会自动实时生产。`generate` 是独立的 direct 生成接口，响应在 `data.resource`，不创建可反馈/更新的池租约；不要把 generate 当成完整池领取验收。协议细节见 Reverse HTTP 文档（工作区路径：`reverse-service-develop/docs/api.md`）。


## 源码契约

- Reverse HTTP API（工作区路径：`reverse-service-develop/docs/api.md`）：响应、池领取、direct、租约、更新和反馈。
- 运行配置（工作区路径：`reverse-service-develop/docs/consul-configuration.md`）：全局与站点字段、热更新、配额语义。
- Profile 工具（工作区路径：`reverse-service-develop/docs/profile.md`）：原生实例复用、消费错误与额度。
- DICK’S 生产 README（工作区路径：`reverse-service-develop/internal/sites/dicks/README.md`）：站点请求与验证契约。
- [Akamai / DICK’S 完整实例](./akamai-case.md)：服务器快照、全部页面操作、TEST/LIVE 和历史验收。
