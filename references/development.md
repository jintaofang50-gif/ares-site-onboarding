> 分发版参考：保留源文档的章节、流程与实例；内部地址、人员、服务标识和本机路径已替换为示例别名。所有 `.example.invalid` 地址均不可执行，不证明接收方已有服务。正文历史成功、权限与部署记录不是当前环境事实；以 environment.md 和当前任务授权为准。

# Ares 站点开发与发布指南

本指南负责所有站点共用的 MVP、Executor、Bundle、平台登记、发布和验收。SPU 与商品发现使用同一开发发布流程，商品发现的入口、分页、派生与去重规则在第二部分单独保留。

- 第一部分：SPU 与通用接入步骤。
- 第二部分：商品发现的完整设计、实现与验收规则。
- 地址与服务器：[架构与环境手册](./architecture.md)。
- 需要预生成 Cookie：[Reverse 资源接入指南](./reverse.md)。
- 提交与解析限制：[工程规范](./engineering.md)。
- 完整案例：[Akamai / DICK’S 实例](./akamai-case.md)。

通用章节中的远程 TLS-forward 是既有站点实现；DICK’S 使用进程内 gorequests，按站点 README 选择，不据此迁移其他站点。以下原文中的历史观察保留原日期；上线结论仍以最新验收为准。

# 第一部分：SPU 与通用站点接入

本文是后续开发者和 AI 接入新站点的操作入口。先按本文确认链路和改动范围，再阅读各仓库自己的 `AGENTS.md` 与站点 README。框架和平台背景见 [Ares 框架与平台使用说明](./architecture.md)。

Akamai 站点需要 Reverse Cookie、Profile Hub、JS Executor 或 gorequests 时，同时阅读 [Akamai 站点开发与发布指南](./akamai-case.md)。该文档集中维护两环境地址、页面配置、身份复用及更新契约；下文远程 TLS-forward 链路不适用于已经迁移到进程内 gorequests 的 DICK’S。

## 1. 先记住这条链路

```text
上游提交 URL
  → Ares Manager 创建和调度任务
  → ares-crawler-go-executor 抓取页面
  → rust-tls-forward 模拟浏览器 TLS/HTTP
  → Ares Proxy SDK 从 Consul 读取代理并生成真实代理账号
  → ares-data-processor 加载站点 Bundle
  → Parser 把 HTML 转成标准字段
  → Delivery 投递下游 Kafka
```

接入普通商品站点通常只修改两个仓库：

| 仓库 | 必做内容 |
|---|---|
| `ares-crawler-go-executor` | URL 校验、抓取、代理、重试、结果信封、项目注册 |
| `ares-data-processor-bundles` | Parser、Delivery、Bundle 元数据和测试 |

通常不修改 `ares-manager`、`ares-data-processor`、`ares-sdk-go`、`ares-protocol` 和前端。只有现有框架能力确实不够时，才扩展这些项目。

## 2. 开始前确定五件事

1. 项目 ID，例如 `rakuten-spu`。Executor 注册、Bundle `projectId()`、`bundleId` 和平台项目 ID 必须一致。
2. 输入参数，例如 `url`、`region` 和 `metadata`；明确允许的域名、路径与默认地区。
3. 抓取产物。推荐 Executor 只交付版本化 JSON 信封和原始 HTML，业务字段留给 Parser。
4. 代理需求。确定 provider ID、供应商、网关端口、国家和是否需要粘性会话。
5. 输出契约和 Delivery 目标。若沿用 SPU 标准，可参考 eBay 和 Rakuten；不要只实现价格与库存。

开发前先在两个业务仓库执行 `git status`，新功能按 [Ares 分支与提交规范](./engineering.md) 创建独立功能分支：Executor 从最新 `origin/develop`，Bundles 从最新 `origin/main`（Bundles 不再使用 `develop`）。保留用户改动，不要 reset、强推或覆盖最新版 eBay/代理框架。

## 3. 先配置代理

### 3.1 Consul 的正确路径

代理 provider 必须放在：

```text
ares/proxies/v1/providers/<provider-id>
```

例如 Rakuten：

```text
ares/proxies/v1/providers/proxyrack-rakuten
```

不要创建在下面这个位置：

```text
ares/proxies/v1/proxyrack-rakuten
```

Executor 的代理 Consul prefix 是 `ares/proxies/v1`，SDK 只读取其下的 `providers/`。错误层级即使在 Consul UI 中可见，也不会成为可用 provider。

这是高频操作错误。每次新建或修改 provider 后，必须在发布 Executor 前完成下列检查：

1. Consul UI 的面包屑必须是 `ares / proxies / v1 / providers / <provider-id>`。
2. 正确 Key `ares/proxies/v1/providers/<provider-id>` 存在，Value 能解析为一个 JSON 对象，且只包含 SDK 支持的字段。
3. 错误的同级 Key `ares/proxies/v1/<provider-id>` 不存在。如果存在，核对完正确 Key 后只删除这一个精确 Key，不得对 `ares/proxies/v1` 或 `providers/` 使用递归删除。
4. 使用脱敏检查确认 `adapter`、`scheme`、`host`、`port` 和凭据非空；不在终端、文档或日志中输出凭据原文。

两类故障不要混淆：

- provider 只写在错误层级时，SDK 完全读不到它，任务会报 `proxy: provider not found`。
- Key 在正确层级，但 Value 不是合法 JSON 或不符合 adapter 契约时，Executor 初始化整个代理注册表会失败，并可能直接退出；这会影响所有站点，不只是新 provider。

发布后还要查看 Executor 启动日志与 `/metrics` 健康检查。`--check-config` 只验证本地静态配置，不连接 Consul，因此它成功不能证明 provider 配置有效。

2026-10-27 Yahoo 接入时同时出现过这两类错误：误建 `ares/proxies/v1/proxyrack-yahoo`，且正确路径中的初始 Value 不是合法 JSON。错误 Key 已精确删除，正确 provider 修复并经 Executor TEST 启动与任务链路验证。

### 3.2 ProxyRack 配置格式

Consul value 使用下列结构，真实凭据只填在 Consul 或本机私密配置中：

```json
{
  "adapter": "proxyrack",
  "config": {
    "scheme": "http",
    "host": "unmetered.residential.proxyrack.net",
    "port": 222,
    "username": "<base-account>",
    "password": "<secret>"
  }
}
```

关键规则：

- `username` 只保存基础账号，不手工拼 `country` 或 `session`。
- 国家由业务代码调用 `proxy.WithCountry`，SDK 自动生成类似 `;country=JP` 的账号。
- 排除国家使用 `proxy.WithExcludeCountries`，例如 eBay 排除 VN。
- provider 配置里没有 `country`、`exclude_countries` 或 session 字段。
- 不把密码、API Key、Cookie、真实页面结果提交进 Git。

本机可复用的私密配置统一放在工作区 `.local-secrets/`，权限设为 `0600`。该目录不能提交。

### 3.3 项目代理路由格式

代码中提供安全默认值：

```go
var defaultProxy = proxyprovider.Selection{
    Provider: proxyprovider.ProxyRackRakuten,
    Country:  proxy.JP,
}
```

执行时统一使用新版路由：

```go
selection, err := proxyprovider.Resolve(projectCustom, taskParams, defaultProxy)
resource, err := proxy.Get(ctx, selection.Provider, proxy.HTTP, selection.Options()...)
```

平台项目的 `custom.proxy` 使用 `default` 和可选的 `by_source`：

```json
{
  "proxy": {
    "default": {
      "provider": "proxyrack-rakuten",
      "country": "JP"
    },
    "by_source": {
      "example-source": {
        "provider": "another-provider",
        "country": "JP"
      }
    }
  },
  "fetch_attempts": 3,
  "attempt_timeout_seconds": 15
}
```

`by_source` 按任务参数 `metadata.source_id` 精确匹配。不要再使用旧的扁平格式 `"proxy":{"provider":...}`。`country` 与 `exclude_countries` 互斥。

## 4. 实现 Go Executor

### 4.1 建议目录和文件

参考目录：

```text
ares-crawler-go-executor/internal/sites/projects/rakuten/spu/
  task.go          输入校验、规范化 URL、结果 DTO
  fetch.go         rust-tls-forward 请求和响应解码
  executor.go      代理选择、超时、重试、结果信封
  executor_test.go 离线测试
  live_test.go     真实转发服务和代理测试
  README.md        站点抓取策略、契约和运行命令
```

每个站点/任务类型必须有自己的 `README.md`，不能只依赖通用架构文档。至少记录：

- 一个任务需要几个业务请求、请求顺序以及传输重试上限。
- 各请求的页面/接口范围，以及是否启用政策页、评论分页、描述页等追加请求。
- 商品级、卖家级和平台级数据的归属，空值规则以及禁止混入的数据。
- 代理、地区、指纹、超时、响应大小、页面类型判定和本地真实链路验证命令。

还需要修改：

- `internal/sites/register.go`：注册项目 ID 和 Executor。
- `internal/proxyprovider/provider.go`：有专属 provider 时增加常量。

### 4.2 Executor 最小职责

1. 按站点策略校验 URL。默认只做非空、绝对 HTTP/HTTPS 和禁止内嵌凭据的基础校验；只有契约明确要求时才维护 hostname 或路径白名单。
2. 默认将上游 URL 原样交给抓取层。只有站点文档明确规定时才删除跟踪参数、移除片段或改写 scheme。
3. 调用 `proxyprovider.Resolve`，再用 `proxy.Get` 获取 `proxy.Resource`；不要自行拼账号格式。
4. 通过 `rust-tls-forward` 请求页面，并显式设置指纹、代理和单次超时。
5. 限制响应正文大小，按响应声明把 EUC-JP 等编码转换成 UTF-8。
6. 区分正常页、404/下架页、挑战页和网络错误；只对可恢复错误重试。
7. 错误日志必须隐藏代理密码。
8. 成功时返回稳定、版本化的执行信封；不要在 Go 侧重复实现完整业务解析。

推荐执行信封：

```json
{
  "schema_version": 1,
  "fetched_at_ms": 0,
  "request_url": "<original-url>",
  "fetch_url": "<normalized-url>",
  "final_url": "<final-url>",
  "status_code": 200,
  "page_kind": "normal",
  "attempts": 1,
  "html": "<utf-8-html>"
}
```

### 4.3 Go 侧验证

先跑最小测试，再跑全仓：

```sh
cd ares-crawler-go-executor
go test -ldflags=-checklinkname=0 ./internal/sites/projects/<site>/<type>
go test -ldflags=-checklinkname=0 ./...
go vet ./...
```

真实测试必须覆盖“TLS forward → SDK 代理格式 → 目标站”。测试凭据只通过环境变量或 `.local-secrets` 提供。不能用普通直连成功代替代理链路成功。

## 5. 实现 Java Bundle

Bundle 使用 JDK 17。可以从模板创建：

```sh
cd ares-data-processor-bundles
./gradlew createBundle \
  -Pbundle.path=<site>/<project-id> \
  -Pbundle.projectId=<project-id> \
  -Pbundle.owner=<owner>
```

核心文件：

```text
src/main/java/.../TaskParser.java
src/main/java/.../TaskDelivery.java
src/main/resources/bundleConf.properties
src/test/java/.../TaskParserTest.java
src/test/java/.../TaskDeliveryTest.java
```

Parser 应完成：

- 校验 `schema_version`、任务参数、页面类型和商品身份。
- 从 Executor HTML 中读取站点稳定数据源，例如内嵌 JSON。
- 输出业务约定的完整字段集合；缺失字段用 `null`，不要伪造。
- 明确多 SKU、下架、库存未知等边界，不支持时直接报错，避免静默丢数据。
- 透传允许的 `metadata`，但不写入敏感信息。

Delivery 应完成：

- 校验 Parser 输出是非空 JSON 对象数组。
- 根据 `BundleBuildConfig.ENV` 选择 TEST 或 LIVE 下游。
- 等待所有发送完成，让失败传播给 Processor。

商品发现的任务分层、分页并发、任务规模、去重契约和验收顺序见 [Ares 商品发现接入指南](./development.md)。不强制每个站点拆成固定项目数量；例如 sitemap 可以直接产生商品 URL 时，一个项目就足够。

对商品发现项目，要把“URL 写入 Kafka”和“后续创建 SPU 抓取任务”分成两条独立链路验收。Yahoo 当前的范围到 `yahoo-category-list` 将商品记录投递至 `ares.sink.product_list` 为止；消费该 Topic 并按 `website=yahoo` 创建 `yahoo-spu` 任务的逻辑尚未开发，不属于当前 Executor/Bundle 范围。Kafka 投递成功不能作为 SPU 消费任务已自动触发的证据。

每次发布新内容需增加 `bundleVersionCode`。测试和打包：

```sh
./gradlew :<site>:<project-id>:test
./gradlew :<site>:<project-id>:bundleJar -Pbundle.env=test
```

可部署文件位于 `build/bundles/<project-id>.jar`；不要上传 `build/libs/` 的普通 JAR。

## 6. 在 Ares 平台接通

平台地址：<https://ares.live.example.invalid>。

### 6.1 服务与地址速查

统一见 [架构与环境手册的服务与地址速查](./architecture.md#61-服务与地址速查) 和 [TEST/LIVE 环境清单](./architecture.md#2-服务器入口和环境隔离)。本节原有完整内容已迁入该手册，没有删减。

### 6.2 平台接通步骤

1. 确认执行服务 `ares-crawler-go-executor` 已存在。页面登记不等于 Go 服务已经部署。
2. 在目标环境的“项目管理”创建代码将要注册的所有项目，项目 ID 必须与代码完全同名，并选择上述执行服务。
3. 配置负责人、并发、任务重试、执行结果存储、运行窗口和项目 custom；重新打开项目详情，确认配置可读取且 custom 是合法 JSON。
4. 检查目标环境所需代理 provider 和项目代理路由已经就绪。
5. 部署包含新项目注册的 Go Executor，并确认服务启动及 `/metrics` 健康检查成功。
6. 构建目标环境 Bundle，上传新版本并点击发布。
7. 等待所有 Processor 实例加载目标版本。
8. 打开项目下发，先提交一条小范围样例任务。

这里的顺序不能颠倒。Executor 启动时会读取所有已注册项目的 public entry；如果代码已注册项目，但目标环境尚未创建对应平台项目，整个 Executor 会启动失败。典型日志为：

```text
project <project-id>: invalid public entry: unexpected end of JSON input
```

随后部署侧会表现为新服务自动重启、`http://127.0.0.1:8080/metrics` 启动检查失败。2026-10-29 Yahoo 商品发现首次 TEST 部署即因 `yahoo-category`、`yahoo-category-list` 尚未登记而失败；补齐两个项目后，同一 `origin/develop` 提交重新部署成功。因此禁止把“先发布 Executor，失败后再建项目”当作正常流程。

平台 custom 是全量替换，不做深合并。更新代理字段时必须同时保留仍需要的 `fetch_attempts` 等配置。

样例任务参数：

```json
{
  "url": "https://item.example.com/product/123",
  "region": "JP",
  "metadata": {
    "source_id": "manual-test",
    "job_id": "site-onboarding-smoke"
  }
}
```

任务成功至少核对四个阶段：执行成功、执行结果可读取、解析成功、投递成功。若项目关闭了解析结果存储，“解析结果”页没有引用不代表解析失败，应以任务状态为准。

### 6.3 Rakuten LIVE 项目创建记录

2026-10-27 已在 LIVE 平台创建 [rakuten-spu](https://ares.live.example.invalid/projects/rakuten-spu)，并在创建后回到项目详情页核对了以下配置：

| 配置 | 值 |
|---|---|
| 项目 ID | `rakuten-spu` |
| 执行服务 | `ares-crawler-go-executor` |
| 执行负责人 | `operator@example.invalid` |
| 解析负责人 | `operator@example.invalid` |
| 描述 | `Rakuten Japan 商品详情 SPU 抓取` |
| 启用下发 | 是 |
| 平台最大执行重试 | 3 |
| 租约 | 10 分钟 |
| 任务保留 | 7 天 |
| 时区 | `UTC+08:00` |
| 过期表达式 | `now().PlusHours(24)` |
| 运行窗口 | `Daily("00:00", "24:00")` |
| 最大执行并发 | 10 |
| 执行结果存储 | `<LIVE 结果存储>` |
| 解析结果存储 | 关闭 |

已保存的执行自定义配置：

```json
{
  "proxy": {
    "default": {
      "provider": "proxyrack-rakuten",
      "country": "JP"
    }
  },
  "fetch_attempts": 3,
  "attempt_timeout_seconds": 15
}
```

这次操作只完成了 LIVE 项目登记和配置；没有创建任务、上传或发布 Bundle，也没有触发 Go Executor 部署。TEST 环境的项目和 provider 仍需确认或创建。

### 6.4 TEST 与 LIVE 发布顺序

Go Executor 的 CMDB 服务是：

```text
<executor-pipeline-id>
```

部署平台的 TEST 和 LIVE 流水线都允许选择分支，但正式发布来源是固定的：

- Executor 的功能分支先通过 MR 合入 `develop`，TEST 只部署 `origin/develop`。
- Bundles 自 2026-11-04 起不用 `develop`：功能分支经代码审查合入 `main`，TEST 和 LIVE 都从 `origin/main` 发布，只用 `bundle-deploy-test` / `bundle-deploy-live` 区分环境。
- 不直接发布功能分支或联合分支。
- LIVE 应先合并代码审查通过的 MR，再从 `origin/main` 构建发布。历史 LIVE 发布也使用 `origin/main`。
- LIVE 流水线通过部署平台 Portal 操作；CLI 只用于读取 LIVE 状态。

TEST 发布前先确认 Executor 的 `origin/develop` 和 Bundles 的 `origin/main` 都已包含本次改动，然后检查和触发流水线：

```sh
<部署平台CLI> pipeline list \
  <executor-pipeline-id> \
  --env test -n 5 --wide

<部署平台CLI> pipeline run \
  <executor-pipeline-id> \
  --env test -b develop
```

Bundle 不走 Go Executor 的部署平台流水线，而是由 Gradle 直接调用对应环境的 Ares Manager：

```sh
cd ares-data-processor-bundles
./gradlew :rakuten:rakuten-spu:test
./gradlew :rakuten:rakuten-spu:bundle-deploy-test
```

Bundle 从干净的 `origin/main` 检出构建（不要在有未提交改动的工作区里打包）。TEST 验证通过后，按团队发布流程将 Executor 的 `develop` 推进到 `main`；Bundles 已在 `main`，对同一提交发布 LIVE：

```sh
./gradlew :rakuten:rakuten-spu:bundle-deploy-live
```

`bundle-deploy-*` 会执行检查、按目标环境打包、上传、发布并等待 Processor 实例全部加载。需要 JDK 17。相同环境不能重复上传同一个 `bundleVersionCode`；修改 Bundle 后先递增版本号。TEST 和 LIVE 的版本登记彼此独立。

本机已通过 Homebrew 安装 `openjdk@17`，并将 `~/.zprofile` 的默认 `JAVA_HOME` 设为 `/usr/libexec/java_home -v 17`。新终端会直接使用 JDK 17，原有 JDK 8 仍保留在本机。构建前可用 `java -version` 和 `./gradlew --version` 确认 JVM。

新项目的推荐顺序是：完成本地验证；为 Executor 和 Bundles 建立功能分支 MR，Executor 合入 `develop`，Bundles 经代码审查合入 `main`；TEST 与 LIVE 一起登记所有代码将注册的 project（`create` 后立即 `manager/update` 设 `dispatch_enabled=false` 并读回），并配齐 provider、项目 custom 和存储；再部署 `origin/develop` Executor；从干净的 `origin/main` 发布 TEST Bundle；提交样例任务完成 TEST 验收；再按团队流程把 Executor 的 `develop` 推进到 `main`。LIVE 项目已在前面与 TEST 一起登记并关闭下发，此时发布 `origin/main` Executor，并对同一 Bundle 提交构建发布 LIVE Bundle（TEST 与 LIVE Bundle 合并后一起部署并分别读回），最后提交一条任务。两端都完成前不要批量下发任务。

## 7. 端到端验收标准

接入完成必须同时满足：

- Consul provider 位于 `ares/proxies/v1/providers/<provider-id>`，配置能被 Executor 热加载。
- Executor 离线测试、全仓测试和 `go vet` 通过。
- 真实请求确认走了指定代理、国家和端口，并返回目标商品页而非挑战页。
- 真实执行信封能被 Parser 解析，价格、币种、库存状态、标题、图片、商品 ID 等关键字段符合页面。
- Bundle 单测通过，目标环境 `bundleJar` 构建成功。
- 平台任务完成执行、解析和投递；日志中没有密码、Cookie 或 API Key。
- Go 服务和 Bundle 分别按各自发布流程上线；只发布其中一个不算完成。

### 7.1 解析验收的目标

`HTTP 200`、`offer_status=success` 以及平台上的执行/解析/投递成功，只能证明链路跑完，不能证明数据正确。解析验收的目标是把真实商品页面还原为结构化数据，必须同时做到：

- **不漏**：页面有的契约字段已解析，集合中没有遗漏 SKU、图片或评论。
- **不多**：不把店铺评分、推荐商品、促销文案、积分价或附件商品写进当前商品。
- **不错位**：值必须属于正确对象；SKU、规格、价格、库存、图片、评论和卖家回复不能串行。
- **不猜测**：没有可靠页面依据的字段应留空，不通过商品名关键词或其他站点的逻辑补值。

### 7.2 逐字段核对规则

每个样例都要从 Executor 保存的原始 HTML 独立提取“页面真实值”，再与 Bundle 输出比较。不能用 Parser 输出反过来证明 Parser 自己正确。证据优先级为：页面内嵌的商品数据、当前商品 DOM 可见内容、契约明确要求抓取的关联页面。

验收器的数据定位也必须独立：不得复制 Parser 的 JSON/DOM 路径后只比较两者输出。如果可见页面有值而 Parser 为空，必须搜索整个内嵌状态树和页面 DOM，确认真实路径与对象归属。“Parser 与验收器在同一错误路径上都取到空值”必须判定为验收缺陷，不能判定为字段不存在。

2026-10-27 Yahoo 接入曾出现此问题：页面可见评论位于 `props.pageProps.review`，Parser 和验收器却都读取 `props.pageProps.item.review`，导致 10 个样例的评分和评论被全部漏掉，仍被误报为验收成功。

同一轮全字段复查还发现三类通用风险：一是将 Yahoo catalog 哈希 `variationItems[].id` 误当卖家商品 ID，导致当前商品无法与自己的变体记录对应；二是直接相信异常的 `reviewSummary.average=0`，而星级分布和唯一评论均明确为 3 星；三是只读短说明 `information`，漏掉 `caption` 和 `freeSpace*` 中的商品详情与退换条款。因此验收除了对比字段，还必须检查身份、汇总/分布/明细和多说明区之间的不变量。

| 检查项 | 合格标准 |
|---|---|
| 空值 | 每个 `null`、空字符串和空数组都能证明在本次契约的数据范围内确实不存在；页面有而结果空就是漏解析。 |
| 标量值 | 标题、商品 ID、店铺、品牌、MPN、类目、币种、评分和数量与原始证据一致，无占位符、转换或语义错误。 |
| 价格 | 来自当前商品或对应 SKU，币种和数值正确，不混入划线价、促销门槛、信用卡/积分后价格。 |
| 库存 | 商品顶层和每个 SKU 的 `in_stock` / `out_of_stock` / `unknown` 与页面真实购买状态一致。 |
| 变体 | SKU 数量、ID、选项组合、价格和库存逐一匹配；`variation_type_list` 不能与 `variant_list` 冲突。 |
| 图片 | 数量和 URL 集合符合约定的商品图范围，不漏主图，不混入推荐位、店铺横幅或追踪像素。 |
| 评论 | 商品评分、评论总数和已抓明细数分开表达；评论内容、时间、评分与卖家回复保持原对应关系。 |
| 政策 | 先明确契约是“仅商品页”还是“包含店铺政策页”；商品页没有不等于店铺不存在，也不得把“交换用配件”等商品文字误判为退换政策。 |

### 7.3 先固定字段语义

下列项目必须在写断言前明确；否则即使程序输出稳定，也无法判定正误：

- 多 SKU 商品的顶层价格表示默认 SKU、首个可售 SKU 还是最低价。
- `listing_has_variations` 表示存在 SKU 记录，还是用户实际有多个可选项。
- 单个规格选项的 `is_sold_out` 表示该选项所有组合都售罄，还是页面返回的原始标记。
- 评论明细是全量抓取还是固定只取页面内嵌的前 N 条。
- 图片范围是商品媒体图，还是也包含详情描述图。
- 退货、隐私和服务条款是否允许追加抓取店铺政策页。

这些是输出契约，不应由 Parser 根据某个样例临时决定。

### 7.4 本地真实链路测试

内网平台和目标站不能同时访问时，先在本地走与线上相同的 TLS-forward + Proxy 链路，保存 Executor 产生的原始信封，再直接调用本地 Bundle Parser。不用 Python 或测试脚本重新实现一份业务解析逻辑。

SPU 新站点必须先 MVP、后正式实现：先用单文件或最小脚本跑通真实抓取，确认页面类型、请求顺序和关键数据源；再建立原始页面事实断言；这些事实写入站点 README 后，才修改正式 Executor 和 Bundle。正式实现完成后，MVP 应改为调用正式链路完成回归，不长期保留第二套 Parser。商品发现若包含分类生产和列表消费两个阶段，则每个阶段分别建立 MVP，具体顺序见 [Ares 商品发现接入指南](./development.md#10-本地-mvp-与验收方法)。

Rakuten 首个本地 MVP：

```sh
cd ares-crawler-go-executor
./scripts/run_rakuten_local_mvp.sh
```

该脚本依次执行真实 Executor 抓取、Java `TaskParser` 解析和样例关键字段断言。原始信封与解析结果只保存在 `/tmp`，不提交到 Git。更换 URL 时可设置 `RAKUTEN_MVP_URL`；新 URL 在加入精确断言前只能算“链路样例”，不能算“字段验收通过”。

### 7.5 每个样例的验收记录

对每个 URL 保留下列对照，页面证据应记录数据路径或 DOM 位置，不必提交完整真实 HTML：

| 字段/集合 | 页面真实值 | 解析结果 | 证据位置 | 结论 | 备注 |
|---|---|---|---|---|---|
| `sale_amount` |  |  |  | 正确 / 漏解析 / 错值 / 待定义 |  |
| `availability` |  |  |  |  |  |
| `variant_list` |  |  |  |  |  |
| `image_url_list` |  |  |  |  |  |
| 评分与评论 |  |  |  |  |  |
| 政策字段 |  |  |  |  |  |

建议每个新站点至少选择单 SKU、多 SKU、部分售罄、全部售罄、有/无评论、变价 SKU 和下架/异常页。只有空值均有依据、已有值均与页面一致、对象关系无错位，才能判定样例通过。

## 8. Rakuten 参考实现

当前 Rakuten 可作为简单新站点模板：

| 项目 | 值 |
|---|---|
| 项目 ID | `rakuten-spu` |
| 样例 URL | `https://item.rakuten.co.jp/kaihyaku/478827_478797/` |
| Executor | `ares-crawler-go-executor/internal/sites/projects/rakuten/spu` |
| Bundle | `ares-data-processor-bundles/rakuten/rakuten-spu` |
| Ares 平台项目 | `rakuten-spu`，绑定 `ares-crawler-go-executor`，已启用下发 |
| Consul provider | `ares/proxies/v1/providers/proxyrack-rakuten` |
| 代理 | ProxyRack，JP，端口 222 |
| 抓取方式 | `rust-tls-forward` + Ares Proxy SDK |
| 当前范围 | Rakuten Japan 单 SKU 商品页 |

Rakuten 的本地真实链路命令见 Executor README（工作区路径：`ares-crawler-go-executor/internal/sites/projects/rakuten/spu/README.md`），字段和 Parser 范围见 Bundle README（工作区路径：`ares-data-processor-bundles/rakuten/rakuten-spu/README.md`）。

## 9. 常见错误

- 把 provider 建在 `ares/proxies/v1/<id>`，漏掉 `providers/`；仅在 UI 看到 Key 后就发布，未做正确 Key、JSON 和错误同级 Key 的三项检查。
- provider 位于正确路径，但 Value 不是合法 JSON；这会使 Executor 代理注册表初始化失败，不只影响新站点。
- 在 Consul provider 的 username 中手工添加 `country`，之后 SDK 再次追加。
- 继续使用旧的扁平 `custom.proxy.provider` 格式。
- Executor 默认直连，测试时才临时开代理，导致线上行为不一致。
- 只验证目标站 HTTP 200，没有确认返回的是商品页而不是挑战页。
- Executor、Bundle、平台使用了不同项目 ID。
- 代码已经注册新项目，但目标环境尚未登记对应平台项目就部署 Executor，导致 public entry 为空、整个服务启动失败。
- Go 服务未部署就只在平台创建项目，或只发布 Bundle。
- 使用 HTTP invoke 验证平台 custom；HTTP 直调不一定带平台项目配置，应使用 live test 或真实任务。
- 把顶层 `specs` 项写成 `{"name":"...","value":"..."}`。ODS 契约要求 `{"tag":"...","value":"..."}`，下游 `_clean_specs` 只读取 `tag`；键名错误不会显式报错，而会把已有规格静默清成 `[]`。单元测试必须断言 `tag`、`value` 和清洗后的非空结果。变体 `options`、`variation_type_value` 是其他结构，不要因此一并改名。
- 使用 JDK 8 运行 Bundle；当前构建要求 JDK 17。
- 上传 `build/libs` JAR，或重复使用已经上传过的 `bundleVersionCode`。
- 把真实代理、API Key、Cookie、页面结果或用户数据提交到仓库。

## 10. 需要进一步阅读时

- [框架和平台说明](./architecture.md)
- Executor 总览（工作区路径：`ares-crawler-go-executor/README.md`）
- Proxy SDK（工作区路径：`ares-sdk-go/proxy/README.md`）
- Bundle 开发与发布（工作区路径：`ares-data-processor-bundles/README.md`）
- Manager API（工作区路径：`ares-manager/docs/api-usage-guide.md`）
- Processor Bundle 发布（工作区路径：`ares-data-processor/docs/bundle-publish.md`）

---

# 第二部分：商品发现接入

本部分完整保留入口发现、分页、任务规模、去重责任、输出契约、README 模板与 Yahoo 实例。它是通用流程的任务类型扩展，不是另一套发布流程。

本文记录 Ares 商品发现的通用设计、实现和验收方法。站点自己的页面结构、分页规则、上限和代理要求，仍必须记录在对应站点/任务的 `README.md` 中。

本文约束的是逻辑边界和数据契约，不强制每个站点使用固定数量的 Ares 项目。

## 1. 商品发现在链路中的位置

商品发现不解析完整 PDP 商品字段，它回答两个问题：

1. 哪些入口页面包含商品列表。
2. 这些列表中有哪些商品 URL。

通用链路是：

```text
种子 URL
  → 发现商品列表入口（可选的独立阶段）
  → 消费列表/索引页
  → 产生规范化商品 URL
  → 投递 ares.sink.product_list
  → 下游去重和创建 SPU 消费任务
```

最后一段“消费 `ares.sink.product_list` 并创建 SPU 任务”是独立链路。发现 Bundle 投递 Kafka 成功，只能证明商品 URL 已经写入 Topic，不能证明 SPU 任务已自动产生。

## 2. 不强制项目数量，只强制逻辑边界

Ares 项目是执行、重试、并发和发布单元，不是业务阶段的唯一表达。项目数量由站点真实链路决定。

### 2.1 可以只用一个项目

当一个 sitemap、索引文件、稳定 API 或列表页能够直接产生商品 URL，且抓取方式、代理、重试和输出契约一致时，可以只使用一个项目。

例如：

```text
<site>-product-discovery
  输入：sitemap URL
  输出：商品 URL 记录
```

即使只有一个项目，文档和代码仍必须明确：种子是什么、哪些数据是商品、何时停止、如何分页以及最终投递到哪里。

### 2.2 需要拆成多个项目

出现下列任一情况时，应考虑拆分：

- 上一阶段产生的是“列表入口”，下一阶段才产生“商品 URL”。
- 两个阶段的页面类型、代理、超时、重试或解析契约不同。
- 第一阶段低频运行，第二阶段需要更高并发。
- 希望独立失败重试、并发限制、监控或发布。
- 两个阶段投递到不同的 Topic/数据契约。

Yahoo 当前使用两个项目：

```text
yahoo-category
  → 产生 /list/ 入口
yahoo-category-list
  → 产生 PDP URL
```

这是 Yahoo 的站点策略，不是所有站点必须复制的模板。

## 3. 开发前先画出任务图

写代码前，先在站点 README 中回答下列问题：

| 问题 | 必须明确的内容 |
|---|---|
| 根种子 | 首页、分类页、sitemap、API 还是人工种子清单 |
| 中间产物 | 分类 URL、列表 URL、页码还是不需要中间产物 |
| 最终产物 | 如何从列表还原稳定的商品 ID/PDP URL |
| 分支规则 | 哪类链接继续发现，哪类链接进入下一阶段 |
| 停止条件 | 叶子分类、列表页、无结果页、最大深度、最大页数 |
| 任务上限 | 一个根任务最多派生多少分类和分页任务 |
| 去重责任 | 任务级、页内、跨页和最终下游各自按什么 key 去重 |
| 异常页 | 重定向、广告、排行榜、品牌聚合、挑战页、越界页如何处理 |

如果上述任一项仍不清楚，先做本地学习性 MVP，不直接把不受控的递归投入 TEST。

## 4. 入口发现规则

### 4.1 只信任真实页面证据

- 页面真实出现的分类、sitemap 或 API 返回入口才能成为发现输出。
- 除非已用多个真实样例验证构造规则，否则不得仅凭分类 ID 猜测列表 URL。
- 列表页中的筛选区、品牌聚合、排行榜、推荐位和广告不自动等于新分类入口。
- 请求最终落到的 `final_url` 可能与输入 URL 不同；分类页重定向到列表页时，应保存列表入口并终止当前分类扩展。

### 4.2 递归必须受控

允许递归不等于允许无界扩展。每个站点必须选择并记录可验证的上限：

- 只从明确的 DOM/数据区域提取下级入口。
- 以规范化 URL 或稳定分类 ID 作为身份。
- 约束最大分类深度、最大入口数或根任务的最大派生数。
- 已达叶子/列表阶段后立即停止，不再把列表筛选项当成新分类。
- 无法判断页面类型时应失败并保留证据，不猜测下一阶段。

## 5. 分页和并发策略

分页策略必须以本站点的真实契约为准，不能把 Yahoo 的 30 条/页或 50 页上限复制到其他站点。

### 5.1 首页可获得总页数

当首页能提供可信的总页数，且后续页 URL 可独立构造时：

1. 先执行首页。
2. 读取总页数并应用站点上限。
3. 一次派生剩余分页，允许乱序并发。
4. 后续分页任务不再派生分页。

并发安全的前提是：每页的 URL 和页面内容独立，不需要上一页的 Cookie、游标或 token。

### 5.2 只提供 next 或游标

当站点只返回 `next` URL、cursor 或需要上一页状态时，不得为了并发而猜测未知页面。应选择：

- 顺序派生下一页；或
- 先请求一个可信的页码/游标索引接口，再进行有界并发。

是否值得提高并发，应用真实页面证据和任务规模决定，不为了形式上的并发增加错误风险。

### 5.3 末页和越界页

至少验证：

- 小分类的末页商品数是否少于页容量。
- 末页后一页是空、报错、跳转，还是重复末页。
- 越界页与末页的规范化商品 ID 集合是否相同。
- 页面声明的总页数与实际可抓页数是否一致。

不同分类的总页数可以不同。代码应检查页面返回的数据是否与请求页码匹配，不以某个样例的固定页数代替页面契约。

## 6. 任务参数、身份和去重

通用参数示例：

```json
{
  "url": "https://example.com/category/123/list/",
  "region": "JP",
  "category_id": "123",
  "page_num": 1,
  "metadata": {
    "job_id": "discovery-run-001",
    "root_task_id": "seed-001",
    "source_id": "manual-smoke"
  }
}
```

字段是否必须由本站点契约决定，但语义必须一致：

| 字段 | 语义 |
|---|---|
| `url` | 本任务真实请求的页面/接口 URL |
| `region` | 抓取地区；站点默认值由站点 README 定义 |
| `category_id` | 列表入口的稳定身份，不得用页面临时哈希猜测 |
| `page_num` | 当前分页，与页面内嵌数据必须相符 |
| `metadata.job_id` | 同一次发现批次的身份 |
| `metadata.root_task_id` | 从种子到分页任务的根链路身份 |
| `metadata.source_id` | 任务来源，只做路由/追踪，不伪造业务数据 |

建议使用可重现的任务 ID：

```text
<root_task_id>-category-<category_id>
<root_task_id>-category-<category_id>-p<page_num>
```

必须在站点 README 写清四层去重：

1. 派生任务去重：以什么作为稳定任务身份。
2. 页内去重：同一页重复商品以哪个 `product_id`/URL 去重。
3. 跨页去重：由发现 Bundle 、Kafka 消费者或数仓的哪一层负责。
4. 跨分类去重：同一商品出现在多个分类时是否保留分类关系，还是只保留商品身份。

不能只写“下游去重”；必须指明下游使用的身份 key 和是否保留分类关系。

## 7. 输出数据契约

### 7.1 分类/入口记录

需要保存分类树或列表入口时，使用：

```text
crawl_type: CRAWL_TYPE_ECOMM_CATEGORY
Kafka:      ares.sink.rank_category
数仓目标:  ods_ecomm_rank_category_hi
```

至少要表达 `website`、`category_id`、`category_name`、层级、`source_url`、`list_url`、`job_id` 和 `task_id`。没有独立分类阶段时，不要为了填表而伪造分类记录。

### 7.2 商品 URL 记录

发现商品 URL 时，使用：

```text
crawl_type: CRAWL_TYPE_ECOMM_CATEGORY_LIST
Kafka:      ares.sink.product_list
数仓目标:  ods_ecomm_product_list_hi
```

记录必须能说明：它来自哪个列表/页码、在页面中的位置、规范化后的 `product_id`、`offer_id`、`product_url` 和可靠的列表摘要字段。

列表页不是 PDP。价格、库存和评分等列表摘要字段只能按页面真实值输出；不得为了补齐 SPU 契约而进入 PDP 或猜测字段。

`raw_data_mms_id` 如无稳定的 artifact locator 可以为 `null`，不用任务 ID 或空字符串伪造。

## 8. Executor 与 Bundle 责任

### 8.1 Executor

- 验证基础 URL 和站点明确的任务参数。
- 通过项目约定的 TLS-forward/代理抓取一个页面或接口。
- 保留 `request_url`、`final_url`、状态码、页面类型和原始正文。
- 区分正常页、无结果页、挑战页和传输错误。
- 不重复实现 Bundle 中的完整业务解析。

### 8.2 Bundle

- Parser 按真实页面结构输出分类或商品 URL 记录。
- Parser 在需要时派生下一逻辑阶段/分页任务。
- 派生一批任务时等待 Broker 确认，失败时不伪装当前解析成功。
- Delivery 把记录投递到约定 Topic，并让投递失败向上传播。
- 任务派生与 Kafka 投递是两种副作用，顺序和失败语义必须在站点 README 中说明。

普通新站点不修改 `ares-data-processor`。只有现有 Bundle API 无法表达必需契约时，才记录框架缺口并交由 Processor 负责人处理。

## 9. 任务规模安全

商品发现是任务生产链路，错误的入口或递归可以在短时间内产生大量任务。正式上线前必须：

1. 为每个阶段设定可解释的上限，例如最大深度、最大分类数、最大页数和单根任务派生数。
2. 先使用一个叶子分类/小型 sitemap 完成本地和 TEST smoke。
3. 再使用一个中等页数的入口验证并发、末页和去重。
4. 最后才允许从首页、顶级 sitemap 或全量种子运行。
5. 发布前评估一个根任务的理论派生数，并确认平台并发和目标站点负载可接受。

不得用“所有派生任务状态成功”代替数据验收。任务成功只证明链路跑完，还要验证入口和商品 URL 的真实性。

## 10. 本地 MVP 与验收方法

商品发现统一遵循以下顺序，不能倒置：

```text
浏览器建立最初页面事实
  → 每个逻辑阶段分别编写本地 MVP
  → 走真实 TLS-forward/代理运行并保留原始响应
  → 独立断言入口、广告、分页、停止条件和输出身份
  → 更新站点 README
  → 实现正式 Executor/Bundle 和单元测试
  → TEST 小范围 smoke
```

分类生产和列表消费是两个逻辑阶段时，必须各有一个 MVP。前者证明根种子能稳定产生什么入口以及为何停止；后者证明列表页如何识别自然商品、排除广告、计算分页并规范化 PDP URL。即使正式实现最终合并为一个 Ares 项目，也不能跳过任一逻辑边界的本地验证。

MVP 是正式实现的前置证据，不是正式代码完成后的演示脚本。MVP 尚未跑通、页面事实与预期冲突，或任务规模上限尚不明确时，不修改正式注册、不发布 Bundle，也不向 TEST 下发根种子。

### 10.1 学习阶段

在尚未建立可重复代码链路时，可以使用 Codex 内置浏览器查看页面可见结构、DOM、内嵌数据和实际跳转。需要回答的不是“页面看起来像分类”，而是：

- 可以稳定提取哪些入口。
- 哪个 DOM/数据区域代表自然商品。
- 哪些是广告、推荐、品牌或排行榜。
- 页码、总页数、末页和越界行为是什么。

### 10.2 可重复阶段

建立本地 MVP 后，所有排查和回归优先走代码：

1. 走与线上一致的 TLS-forward/代理抓取真实页面。
2. 把 HTML/信封保存在 `.local-artifacts/` 或临时目录，不提交。
3. 调用正式 Bundle Parser，不在 MVP 重写一份业务解析器。
4. 独立从原始页面提取事实，与 Parser 输出对比。

正式实现完成后，优先让 MVP 调用正式 Executor/Parser；若学习性 MVP 暂时独立实现最小解析，其用途仅限确认页面契约，正式代码完成后必须增加正式 Parser 对照，避免长期维护两套业务逻辑。

最少验收集：

| 样例 | 核对内容 |
|---|---|
| 根种子 | 入口数量、入口类型、追踪参数规范化、广告/推荐排除 |
| 中间分类 | 继续分支和进入列表的判断正确 |
| 叶子分类 | 进入列表后停止扩展 |
| 列表首页 | 商品数、广告排除、总页数、派生页数 |
| 中间页 | 请求页码与内嵌数据 key 一致，不使用首页数据 |
| 末页 | 末页商品数、不再派生、URL 身份正确 |
| 越界页 | 空/重复/跳转行为与代码停止条件一致 |
| 重复商品 | 页内、跨页、跨分类去重策略与文档一致 |

每个输出的商品 URL 必须是当前列表中真实商品，不能是广告跳转、店铺首页、品牌页、搜索排行榜或推荐专题。

## 11. TEST 接通和验收顺序

商品发现可能同时注册多个 Ares 项目，发布顺序必须是：

1. 本地验证 Executor、Bundle 和真实 MVP。
2. 将 Executor 功能分支通过 MR 合入 `develop`，Bundles 功能分支经代码审查合入 `main`。
3. 在 TEST 和 LIVE Ares Manager 一次性登记代码将注册的全部项目（`create` 后 `manager/update` 设 `dispatch_enabled=false` 并读回），配齐执行服务、custom、存储、并发和运行窗口。
4. 部署 Executor 的 `origin/develop`，并确认服务健康。
5. 递增每个 Bundle 的 `bundleVersionCode`，从干净的 `origin/main` 发布 TEST（`bundle-deploy-test`；合并后 LIVE 用同一提交一起部署）。
6. 确认所有 Processor 实例已加载目标版本。
7. 先下发一个叶子/小页数任务，验证执行、解析、派生和 Kafka 投递。
8. 验证中等页数和并发上限。
9. 最后才下发首页/顶级 sitemap 任务。

代码注册的任一项目未在 TEST 登记，都可能导致整个 Executor 启动失败。不得以“先发布再补项目”作为正常流程。

## 12. 站点 README 必备模板

每个商品发现站点至少记录：

```text
# <site> 商品发现

## 目标和链路边界
- 种子是什么
- 最终产物是什么
- 是否包含下游 SPU 任务生产

## 项目和任务图
- 使用几个项目，为什么
- 每个项目的输入、输出、派生对象

## 入口规则
- 从哪个 DOM/数据区域提取
- 继续分支和停止分支
- 广告/推荐/排行榜处理

## 分页规则
- 页码或游标的真实契约
- 是否可并发构造
- 最大页数、末页和越界行为

## 任务规模
- 最大分类深度、入口数和派生数
- 平台并发限制

## 身份和去重
- 任务、页内、跨页、跨分类的 key 和责任方

## 代理与传输
- provider、地区、超时、重试、指纹和正文上限

## 数据契约
- crawl_type、Topic、目标表
- 空值和可选字段语义

## 验收证据
- 本地 MVP 命令
- 样例类型和真实结论
- TEST smoke 顺序

## 已知边界
- 当前未实现链路
- 站点上限和下游假设
```

## 13. Yahoo 实践中已验证的经验

Yahoo 的完整站点策略见 Executor README（工作区路径：`ares-crawler-go-executor/internal/sites/projects/yahoo/discovery/README.md`）。下列是可复用的结论：

- 首页链接可能是推荐页，不是最终列表入口。
- 不得为每个 `/recommend` 自动合成同 ID `/list/`；只接受页面真实出现的 `/list/`。
- 请求重定向到 `/list/` 后必须停止分类扩展。
- 列表页的广告链接不是自然商品，不请求广告落地页。
- 页面列表数据的 map key 可能是当前页码，不能硬编码首页 key。
- 小分类的真实末页与大分类不同，不能记录一个全局固定末页。
- 超过站点上限的页面可能重复最后一页，不能仅用 HTTP 200 判定是新数据。
- 少量跨页重复可由下游去重，但这个责任必须写入契约，不能口头默认。
- 首页会产生大量后续任务，必须在叶子分类验证完成后再运行。

## 14. 完成定义

商品发现接入完成必须同时满足：

- 站点 README 已写清任务图、边界、上限、去重和未实现链路。
- Executor 能区分正常页、无结果页、挑战页和传输错误。
- Bundle 只产生页面真实入口/商品 URL，不混入广告、推荐或其他页面。
- 递归和分页有证据支持的上限。
- 本地 MVP 已覆盖根种子、叶子、首页、中间页、末页、越界和重复情况。
- TEST 已证明执行、解析、派生和 Kafka 投递成功。
- 验收报告核对了 URL 真实性和数量，不只看任务状态。
- 如果下游 SPU 消费者未实现，文档和验收结论已明确标注。
