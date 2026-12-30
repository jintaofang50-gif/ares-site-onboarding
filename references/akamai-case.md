> 分发版参考：保留源文档的章节、流程与实例；内部地址、人员、服务标识和本机路径已替换为示例别名。所有 `.example.invalid` 地址均不可执行，不证明接收方已有服务。正文历史成功、权限与部署记录不是当前环境事实；以 environment.md 和当前任务授权为准。

# Akamai 站点开发与发布指南

> 文档定位：保留的 Akamai / DICK’S 完整实例。其原有章节、配置、步骤与验收记录全部保留；公共流程见 [站点开发与发布指南](./development.md)，当前环境清单见 [架构与环境手册](./architecture.md)，资源契约见 [Reverse 资源接入指南](./reverse.md)。实例中的日期、版本和配置为当时快照。

维护日期：2026-11-03（北京时间）。本文以 DICK’S 商品 SPU 为已实现案例，记录开发、资源配置、平台登记和发布验收的完整流程。地址与配置是当日核查快照；新增站点必须重新验证其页面、挑战和业务字段，不能把 DICK’S 的脚本入口、Profile 队列或请求次数当成所有 Akamai 站点的规则。

本文是工作区级操作手册，不包含密钥，不授权任何发布动作。分支授权遵循 [Ares 分支与提交规范](./engineering.md)，解析遵循 [结构化解析与正则使用规范](./engineering.md)，通用平台操作见 [Ares 新站点接入指南](./development.md)。

## 1. 职责、仓库与完整链路

```text
生产资源：
Profile Hub → Reverse 站点实例领取并复用 Profile
                         ↓
Reverse → gorequests + 粘性代理 → 目标页面和挑战脚本
                         ↓
JS Executor / rv8 执行脚本 → 返回待代发 HTTP 请求
                         ↓
Reverse 用同一 gorequests 会话代发、回填响应
                         ↓
真实商品页验证 → 导出资源 → 独立新会话再次验证 → Reverse 资源池

消费资源：
Ares Manager → Go Executor → Reverse acquire
                              ↓
                   Cookie + headers + TLS + proxy + resource_id
                              ↓
                   gorequests 请求商品页并识别页面
                    ├─ 成功：update 最新 Cookie 并归还
                    └─ 失败：feedback(false) 淘汰
                              ↓
原始抓取信封 → Bundle Parser → 解析结果存储 → Delivery → Kafka → 外部消费者
```

| 本地目录 | 职责与修改边界 |
|---|---|
| `reverse-service-develop/` | Reverse 的本地 develop 工作副本；站点生产逻辑在 `internal/sites/<site>/`。实施前核查分支与 worktree，不凭目录名判断版本 |
| `reverse-service/` | 同仓库的另一份工作目录，可能有未提交改动；不可用它覆盖其他工作副本 |
| `js-executor/` | 接收 JS 执行请求、管理 rv8 与 external HTTP 会话；示例 `examples/dicks_demo.py` |
| `profile-hub/` | Profile 生产、库存、消费方登记和额度管理 |
| `ares-crawler-go-executor/` | 领取 Reverse 资源、请求业务页、反馈/更新资源、生成抓取信封 |
| `ares-data-processor-bundles/` | 站点 Parser、Delivery、脱敏测试、独立验收与 Bundle 版本 |
| `ares-data-processor/` | 加载 Bundle 的通用服务；不属于站点接入代码修改范围 |

工作区根目录是 `${WORKSPACE_ROOT}`。rv8 是 JS Executor 的固定 Git revision 依赖，仓库为 `xxx/anti-crawler/rv8`；当前 JS Executor 的 `Cargo.toml` 使用 Git 依赖，不应把注释中的 `../rv8` 当成已存在的源码目录。定位本机源码用 Cargo 元数据和实际 checkout；更新 JS Executor 时同时记录 rv8 revision。

只有确实需要预生成 Cookie 的站点才新增 Reverse 生产逻辑。无需 Cookie 的站点直接实现 Executor/Bundle。需要请求目标站的 Reverse 和 DICK’S Executor 均使用进程内 **gorequests v0.1.1**；`NewTLSForward` 是 Reverse 现有兼容接口名，不代表还调用远程 TLS-forward。其他站点仍可能使用远程转发，不能顺带迁移。

DICK’S 的标识必须分清：

| 用途 | 标识 |
|---|---|
| Reverse site / Profile Hub 消费方 | `dicks` |
| Ares project / Bundle ID | `dickssportinggoods-spu` |
| 数据 website | `dickssportinggoods` |
| Ares 执行服务 ID | `ares-crawler-go-executor` |

## 2. 服务器、入口和环境隔离

### 2.1 TEST / LIVE 访问入口

| 资源 | TEST | LIVE |
|---|---|---|
| Ares 项目管理 | <https://ares.test.example.invalid/projects> | <https://ares.live.example.invalid/projects> |
| Ares Bundle 管理 | <https://ares.test.example.invalid/bundles> | <https://ares.live.example.invalid/bundles> |
| Ares Manager API 根路径 | `https://ares.test.example.invalid/ares-manager` | `https://ares.live.example.invalid/ares-manager` |
| Reverse 控制台 | <https://gateway.example.invalid/reverse-service-test/console/#overview> | <https://gateway.example.invalid/reverse-service/console/#overview> |
| Reverse 公网服务根路径 | `https://gateway.example.invalid/reverse-service-test` | `https://gateway.example.invalid/reverse-service` |
| Consul UI / API 公网入口 | <http://consul.test.example.invalid:8500> | <http://consul.live.example.invalid:8500> |
| Consul 服务端内网入口 | `http://consul.test.internal.example.invalid:8500` | `http://consul.live.internal.example.invalid:8500` |
| GCP 内 Executor 配置的 Reverse acquire | `http://reverse.test.internal.example.invalid:8080/reverse-service/api/v1/resources/acquire` | `http://gateway.live.internal.example.invalid/reverse-service/api/v1/resources/acquire` |

最后一行 TEST 地址已有实际任务证据，LIVE 地址来自本地 `configs/ares-crawler-go-executor.live.yaml`；仍须核对线上实际加载的文件及环境变量，并从 LIVE 执行节点验证路由。不要只因公网面板可访问就宣称内网领取已验证。

Reverse 的公网 IP 相同，路径不同；TEST 网关把 `/reverse-service-test` 映射到后端原生 `/reverse-service`。所以**不能只看路径判断环境，必须同时核对主机**。旧 TEST 地址 `http://legacy-reverse.test.example.invalid:8010/reverse-service` 已不作为当前公网入口。控制台的 `#overview` 不是 API 路径。

2026-11-03 已用 Consul `/v1/status/leader` 核对环境：TEST leader 为 `node-1.example.invalid:8300`，LIVE 为 `node-2.example.invalid:8300`。8300 是内部通信端口，UI/API 仍用 8500。

### 2.2 已知机器与共享依赖

| 角色 | 机器 / 位置 | 内网与公网 | 核查边界 |
|---|---|---|---|
| Reverse TEST | GCP `example-cloud-project`，`asia-southeast1-b`，`reverse-test-node` | 内网 `node-3.example.invalid`；公网 `node-4.example.invalid`；后端 8080 | systemd 单元 `reverse.service` |
| 共享 JS Executor | 同 GCP 项目与 zone，`js-executor-node` | `http://js-executor.internal.example.invalid:8080`；公网 `https://js-executor.example.invalid` | TEST 机器访问内网 `/health/ready` 已返回 ready；访问公网曾超时 |
| 共享 Profile Hub | 服务机器名未在本次核查中确认 | 内网根地址 `http://profile-hub.internal.example.invalid:8080`；公网根地址 `https://gateway.example.invalid` | 库存页面 <https://gateway.example.invalid/profile-hub/admin/#inventory> |
| Reverse LIVE | 面板先后观察到 `reverse-live-node-a` 与 `reverse-live-node-b.zone.example.invalid` | 使用上述正式网关；各节点 IP 未逐台核查 | 不能把网关地址当作唯一后端机器；配置和运行版本须逐节点确认 |

JS Executor **只有一个共享服务**，Profile Hub 同样共享；机器清单中的 `live` 标签不意味着另有 TEST 实例。允许 TEST 调用共享依赖，不等于授权重启、发版或改动共享服务。

Reverse TEST 日志已使用的路径：`<部署目录>/<reverse 服务>/test/<区域>/logs/reverse.log`。排查用有权限的 内部堡垒机/运维 CLI、按时间和 resource ID 读取有限日志；不下载整个日志文件、不打印 Cookie/Profile/代理凭据。机器和日志路径变化时以实际部署为准。

### 2.3 服务标识

| 服务 | CMDB / 部署平台服务名称 |
|---|---|
| Profile Hub | `<profile-hub-service-id>` |
| Reverse | `<reverse-service-id>` |
| JS Executor | `<js-executor-service-id>` |
| Go Executor | `<executor-pipeline-id>` |
| Java Processor | `<processor-pipeline-id>` |
| Manager | `<manager-pipeline-id>` |

这些是服务标识，不是 HTTP 地址。Executor 的 TEST SDU 为 `<executor-test-sdu-1>` / `<executor-test-sdu-2>`，LIVE 为 `<executor-live-sdu-1>` / `<executor-live-sdu-2>`；部署前重新查询实例与流水线，不凭历史实例名判断最新状态。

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

## 8. Executor 与 Bundle 实现

Executor 配置优先级为环境变量 > YAML > 默认值。`reverse_service.url` 的覆盖变量是 `ARES_CRAWLER_GO_EXECUTOR_REVERSE_SERVICE_URL`。TEST 与 LIVE 各自部署进程、各加载对应 YAML，可同时使用不同地址；同一进程当前只有一个全局 Reverse URL，通过请求的 `site` 服务多个站点。

`env` 字段不会自动探测或改写 Reverse URL。`--check-config` 只检查配置格式，不探测环境身份或业务依赖。发布时核对启动参数 `--config`、实际文件、环境变量覆盖、主机和路径，再验证请求日志；不要仅凭 YAML 文件名或公网路由认定运行值。

DICK’S Executor：`internal/sites/projects/dickssportinggoods/spu/`。成功时正常业务只 GET 一次商品页，不追加评论、政策、描述接口。一次资源消费中的请求和更新使用同一身份；重试边界在站点 README 中明确，不能叠加无上限重试。

Bundle：`dickssportinggoods/dickssportinggoods-spu/`。HTML 用 Jsoup，内嵌 JSON 用 Fastjson2，URL 用 URI；按真实页面语义处理商品组/SKU/价格/库存，不以截断 JSON-LD 覆盖完整状态。独立验收从原始页面提取事实，不用 Parser 输出自证。真实页面与凭据只存 `.local-artifacts/`；提交测试只用必要的脱敏 fixture。

本次推荐比例修复已通过 [MR !60](https://git.xxx/xxx/xxx/xxx/ares/ares-data-processor-bundles/-/merge_requests/60) 合入 develop，Bundle 版本 2。比例为推荐数 /（推荐数 + 不推荐数），0～1，8 位小数；缺失、负数、零分母为 null。该版本尚未发布。

## 9. 必须操作的页面及顺序

| 顺序 | 页面 | 要完成什么 | 成功证据 |
|---|---|---|---|
| 1 | 共享 Profile Hub | 登记消费方，核对 queue、类型、日额度和库存 | 指定队列可领取；记录 ID/队列，不保存完整 Profile 到文档 |
| 2 | 目标环境 Consul | 核对 provider、Reverse 全局连接与预算、对应 ACL | 正确 Key、合法 JSON、错误同级 Key 不存在 |
| 3 | 目标环境 Reverse 控制台 | 保存站点配置，确认加载，观察生产 | 节点已加载且有实际生产验证；库存数量单独记录 |
| 4 | 目标环境 Ares 项目管理 | 创建项目、关联执行服务、负责人、custom、存储、调度 | 重新打开详情配置可读，下发先关闭 |
| 5 | 部署平台 | 确认所有新增项目都已登记，再部署对应分支 Executor/Reverse | 版本/配置一致，服务启动和健康检查通过 |
| 6 | 目标环境插件管理 | 上传并发布对应环境 Bundle | 全部 Processor 实例加载目标版本 |
| 7 | 目标环境项目任务页 | 小范围下发一条任务，核查信封、解析与投递 | 真实目标页、update/feedback、字段断言、投递确认 |

Executor 启动会读取所有代码已注册项目的 public entry；漏登记任何一个新增项目都可能导致整个服务启动失败，日志出现 `invalid public entry: unexpected end of JSON input`。不能先发布再补项目。

### 9.1 DICK’S Ares 配置

项目 ID 为 `dickssportinggoods-spu`，执行服务 `ares-crawler-go-executor`。初始小范围验收使用并发 1；custom 为：

```json
{"session_attempts":1,"request_timeout_seconds":25}
```

2026-11-03 LIVE 已登记并重新读取确认：负责人为 operator（执行与解析），最大重试 1，租约 10 分钟，任务保留 7 天，时区 UTC+08:00，过期表达式 `now().PlusHours(24)`，运行窗口 `Daily("00:00", "24:00")`；执行与解析结果均使用 `<LIVE 结果存储>`，解析结果存储开启，处理 custom 为 `{}`，**下发关闭**。

这是 LIVE 创建快照，不应自动覆盖已有 TEST 或其他站点配置。TEST/LIVE 的存储 ID 必须在各环境实际存在，不能只复制字符串。创建项目后系统可能默认开启下发，需立即关闭并保存后重新读取。

### 9.2 TEST 与 LIVE 分开的资源

| 项目 | TEST | LIVE |
|---|---|---|
| Reverse 队列与租约 | TEST 实例连接的 Redis，独立生产/领取 | LIVE 实例连接的 Redis；发布前核对隔离，不能从 URL 前缀推断 Redis 一定隔离 |
| DICK’S 补池配置 | 50 / 3 / 2000，已配置 | 50 / 3 / 2000，已保存并观察到生产 |
| 代理 provider | TEST Consul 的 oxylabs-direct | LIVE Consul 的 oxylabs-direct，已核对 |
| Profile / JS Executor | 共用第 2 节依赖 | 共用第 2 节依赖 |
| Ares 项目与存储 | TEST 独立登记与默认存储 | LIVE 独立登记与存储，上述项目已准备 |
| Bundle / 下游 | TEST 构建，`KAFKA_TEST_CLUSTER`，Topic `ares.sink.spu` | LIVE 构建，`KAFKA_LIVE_CLUSTER`，Topic `ares.sink.spu` |
| 发布来源 | Executor 的 `origin/develop`；Bundles 的 `origin/main`（2026-11-04 起不用 develop） | 经 TEST 验收的 `origin/main` |

Kafka Topic 名相同不代表同一集群。`delivery_success` 只证明 Ares 投递环节成功，最终消费者处理和数仓入表需另行验证。

## 10. 本地验证、TEST 与 LIVE 发布

### 10.1 本地 MVP 与回归

在 Executor 根目录运行现有 DICK’S MVP，依赖 Go、Python 3、JDK 17 和相邻 Bundle 仓库：

```sh
python3 scripts/run_dicks_local_mvp.py
python3 scripts/run_dicks_local_mvp.py --fresh
python3 scripts/run_dicks_local_mvp.py --replay /absolute/private/execution.json
```

默认模式走 TEST 池 acquire → 正式 Executor → 实际 update/feedback → 正式 Parser → 独立验收。`--fresh` 用 TEST generate 后经本地适配器验证，不证明远端池租约；`--replay` 完全离线。三者均不包含 Manager 调度和 Kafka Delivery，不能替代平台闭环。

在 Bundle 根目录执行：

```sh
./gradlew :dickssportinggoods:dickssportinggoods-spu:test spotlessCheck
./gradlew :dickssportinggoods:dickssportinggoods-spu:bundleJar -Pbundle.env=test
./gradlew :dickssportinggoods:dickssportinggoods-spu:parseSample -Pdicks.envelope=/absolute/private/execution.json
python3 dickssportinggoods/dickssportinggoods-spu/scripts/verify_sample.py /absolute/private/execution.json
```

回归至少覆盖普通、多 SKU、缺货、真实下架、200 挑战页、Cookie 轮换/删除、update 失败；具体样例存在性以目标站事实为准。先运行最窄有效测试，不为文档调整重复调用外部资源。

### 10.2 TEST

1. 本地 MVP 和解析验收通过，相关仓库功能分支通过 MR 合入 develop；按当前授权分别执行 commit/push/merge。
2. 完成 TEST Profile/代理/Reverse 配置及 Ares 所有新增项目登记，下发关闭。
3. 从 develop 部署 Reverse 与 Executor；只部署有变更的服务，核对实际代码、环境 YAML 与依赖版本。Reverse 分支名以远程实际 `develop` 为准，不把口头“dev”当成确定分支。
4. 从 Bundles `origin/main` 发布 TEST Bundle（本案例当时用 develop，2026-11-04 起改为 main）：`./gradlew :dickssportinggoods:dickssportinggoods-spu:bundle-deploy-test`。此命令会构建、上传、发布并等待加载，属于发布操作，不是只打包。
5. 确认 Processor 全部加载，再小范围下发；保存任务 ID、resource ID、原始信封、独立字段验收、更新/淘汰结果和 Kafka 投递证据。
6. 领取、真实页面、Cookie 更新、解析、投递全部通过后，才准备推进 main；失败必须定位，不用一次旧成功覆盖最新失败。

### 10.3 LIVE

1. TEST 闭环通过后，分别按授权将验证过的代码推进 main。合并不会复制 TEST 平台配置，也不会自动发布 Bundle。
2. LIVE 可以提前登记项目和准备配置，但保持任务下发关闭；Reverse 保存配置会自动生产，应单独评估其额度和共享依赖影响。
3. 按既定工作约定，服务 LIVE 部署由用户手动执行；不得把“配置 LIVE”解释成自动部署授权。LIVE 流水线走 部署平台 Portal，CLI 只读；更改授权范围须由用户明确提出。
4. Bundle 也从 main 以 LIVE 环境重新构建发布，等待所有实例加载。相同环境不能重复上传同一版本；TEST/LIVE 版本登记独立。
5. 用户确认部署完成后，独立核验 LIVE 实际配置，再提交一条真实任务。核对与 TEST 相同的完整链路，最后才扩大下发。

## 11. 常见故障与验收记录

| 现象 | 优先检查 |
|---|---|
| Reverse 已加载但不能生产 | JS Executor 就绪、节点内网可达、Profile/代理、生产预算；readiness 只说明工厂加载，不证明业务依赖健康 |
| `127.0.0.1:8082 connection_refused` | 全局仍是 JS Executor 示例地址；共享实际入口为 `node-6.example.invalid:8080` |
| HTTP 200 但无商品结构 | 挑战页，不能投递成功；保存受限访问的原始响应，比较生产与消费身份 |
| 新产 Cookie 在另一个进程失效 | 对照代理会话/出口、TLS 预设、身份头、Cookie 导出属性和时间；不要只增大池子 |
| 队列有 50 个资源却消费失败 | 队列没有 Cookie 自动有效期与周期验证，库存不等于有效数 |
| 成功请求后旧 Cookie 再次出现 | 检查是否实际调用 update，是否发送最新完整 Jar 快照，是否错误地 feedback(true) |
| Profile 长期失败不轮换 | 实例复用按设计保留同一个 Profile；错误不会自动重新领取 |
| Consul 目录空 / 404 | Token 作用域与环境；服务配置和代理配置可能使用不同 Token |
| Executor 启动报 public entry 错误 | 代码注册的所有项目是否都已在目标 Ares 平台登记 |
| Bundle 本地通过但平台未变化 | 是否递增版本、构建正确环境、真正发布且所有 Processor 加载 |
| gorequests v0.1.0 校验和不一致 | 已观察到同版本下载内容变化；当前两端用 v0.1.1，不通过改 go.sum 或关闭校验绕过 |

截至 2026-11-03 的验收状态：

- TEST 曾有真实 DICK’S 任务完成抓取、解析与投递；最新 `dicks-test-smoke-20261103-05` 仍遇到 HTTP 200 挑战页，新 Cookie update 路径尚缺真实成功任务证据，不能宣称当前稳定闭环。
- 推荐比例修复已有 17 个模块测试、格式检查、TEST 打包与真实保存页面的离线验收；399 SKU、比例 0.97150067。MR !60 已合入 develop，版本 2 尚未发布。
- LIVE Ares 项目与 Reverse 配置已完成上述准备；曾观察到新产 2 份资源，这只是当时采样，不是常驻有效数。LIVE DICK’S SPU Bundle 尚未发布，端到端尚未验收。
- LIVE 实际节点版本、是否均已限定 macOS Chrome 154、线上 Executor 最终 Reverse URL、Redis 隔离及跨机网络身份仍须部署验收核实。

后续每次验收记录日期、环境、commit/Bundle 版本、实际节点、任务 ID、各阶段结果及剩余问题；不记录密钥、Cookie 内容、完整 Profile 或完整真实页面。历史成功样例和旧版本记录只作证据，不作当前可发布结论。

## 12. 详细契约与维护入口

- Reverse 运行配置（工作区路径：`reverse-service-develop/docs/consul-configuration.md`）、Profile（工作区路径：`reverse-service-develop/docs/profile.md`）、HTTP API（工作区路径：`reverse-service-develop/docs/api.md`）、DICK’S 生产实现（工作区路径：`reverse-service-develop/internal/sites/dicks/README.md`）。
- DICK’S Executor 与 MVP（工作区路径：`ares-crawler-go-executor/internal/sites/projects/dickssportinggoods/spu/README.md`）、DICK’S Parser/Delivery（工作区路径：`ares-data-processor-bundles/dickssportinggoods/dickssportinggoods-spu/README.md`）。
- JS Executor（工作区路径：`js-executor/README.md`）、rv8 接入（工作区路径：`js-executor/docs/rv8-local-integration.md`）。
- [Ares 平台与框架](./architecture.md)、[通用站点接入](./development.md)、[分支与提交](./engineering.md)。

本文完整保留 Akamai 实例的环境、配置和操作证据；公共环境地址和服务名称在架构与环境手册维护，通用资源契约在 Reverse 资源接入指南维护，根目录 AGENTS.md 保留硬性边界与入口。仓库内的实现契约仍就近维护，修改协议时同步更新相关 README，不用运行手册替代代码契约。
