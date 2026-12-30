> 分发版参考：保留源文档的章节、流程与实例；内部地址、人员、服务标识和本机路径已替换为示例别名。所有 `.example.invalid` 地址均不可执行，不证明接收方已有服务。正文历史成功、权限与部署记录不是当前环境事实；以 environment.md 和当前任务授权为准。

# Ares 架构与环境手册

本手册负责仓库职责、框架链路、服务器、服务标识、环境地址和平台说明。2026-11-03 整合；旧文档的非重复说明与历史样例均保留，原日期是证据日期，不代表当前实时状态。

阅读入口：[站点开发与发布](./development.md) · [Reverse 资源接入](./reverse.md) · [工程规范](./engineering.md) · [Akamai / DICK’S 完整实例](./akamai-case.md)。

以下按“当前环境清单 → 框架和平台说明”组织。公共环境信息在本手册更新；实例文档保留当时配置用于复现，不要求随生产变化覆盖历史证据。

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

### 6.1 服务与地址速查

| 用途 | LIVE | TEST |
|---|---|---|
| Ares 管理后台 | <https://ares.live.example.invalid/> | <https://ares.test.example.invalid/> |
| Manager API 基地址 | <https://ares.live.example.invalid/ares-manager> | <https://ares.test.example.invalid/ares-manager> |
| Rakuten 项目 | <https://ares.live.example.invalid/projects/rakuten-spu> | 尚需确认或创建 TEST 项目 |
| Consul 公网入口 | <http://consul.live.example.invalid:8500> | <http://consul.test.example.invalid:8500> |
| Consul GCP 内网入口 | `http://consul.live.internal.example.invalid:8500` | `http://consul.test.internal.example.invalid:8500` |
| Consul Ares 配置 | <http://consul.live.example.invalid:8500/ui/dc1/kv/ares/> | <http://consul.test.example.invalid:8500/ui/dc1/kv/ares/> |
| Rakuten 代理 provider 路径（各环境是否存在需单独核查） | `ares/proxies/v1/providers/proxyrack-rakuten` | `ares/proxies/v1/providers/proxyrack-rakuten` |

2026-11-03 已通过两个公网入口的 `GET /v1/status/leader` 核对映射：TEST 返回 `node-1.example.invalid:8300`，LIVE 返回 `node-2.example.invalid:8300`。这里的 `8300` 是 Consul leader 通信端口，UI/API 访问仍使用 `8500`。旧表将 `node-5.example.invalid` 列为 LIVE，现已更正为 TEST。

本地查询和管理使用对应环境的公网入口；GCP 内部服务 YAML 可继续使用内网入口。Reverse 的代理配置来源由 YAML 的 `ares_proxy.consul.addr`、`token` 和 `prefix` 指定，与服务自身的 `consul.address` 独立。公网入口可访问不代表已验证 provider KV 或具备读写权限；Token 和代理凭据不得写入文档。

三个运行服务的 Service CMDB 标识如下。这些是部署和查询用的服务名，不是浏览器 URL。

| 职责 | Service CMDB 标识 | TEST SDU | LIVE SDU |
|---|---|---|---|
| Go 抓取执行 | `<executor-pipeline-id>` | `<executor-test-sdu-1>`<br>`<executor-test-sdu-2>` | `<executor-live-sdu-1>`<br>`<executor-live-sdu-2>` |
| Java 解析与投递 | `<processor-pipeline-id>` | `<processor-test-sdu>` | `<processor-live-sdu>` |
| 项目、任务和 Bundle 管理 | `<manager-pipeline-id>` | `<manager-test-sdu>` | `<manager-live-sdu>` |

Executor 和 Processor 未在当前 CMDB 信息中登记可直接访问的公网 DNS，不应自行拼接地址。Manager 对外统一使用上表的 `/ares-manager` 入口。Processor 和 Manager 的健康检查分别由部署环境访问 `/healthz`，指标路径为 `/metrics`。

---

# 框架与平台说明（完整迁入）

以下保留原《Ares框架与平台使用说明》的全部正文，包括 eBay 请求、解析、存储、任务操作、页面说明和线上观察快照。历史部署示例不改变当前发布授权与分支规则。

整理日期：2026-10-27（北京时间）。

本文记录本次代码阅读及线上平台浏览中确认的信息，方便后续理解框架和使用平台。实际接入新站点时，先阅读 [Ares 新站点接入指南](./development.md)。线上配置、实例和任务数量会变化，文中的数值是本次观察快照。

## 1. 框架是做什么的

Ares 负责接收抓取任务、调度执行、解析数据和投递结果。

```text
外部 URL 来源 / 任务生产方
  → Ares Manager 接收、保存和下发任务
  → Go Executor 执行抓取
  → 保存原始结果，通过 Kafka 传递结果正文或存储引用
  → Java Processor 加载对应 Bundle
  → Parser 解析业务字段
  → 按项目配置保存解析结果
  → Delivery 投递下游 Kafka
  → 外部数仓程序清洗、展开规格、入表
```

这个 Group 覆盖了“接收任务 → 抓取 → 解析 → 投递”。URL 最初如何收集、由谁自动提交，以及最终数仓如何入表，还需要查看 Group 之外的系统。

## 2. 本地项目与职责

Group 地址：[xxx/ares](https://git.xxx/xxx/xxx/xxx/ares)。共 9 个项目，均已下载到本文所在目录。

| 本地项目 | 技术 | 作用 |
|---|---|---|
| ares-admin-fe（工作区路径：`ares-admin-fe`） | TypeScript / React | 管理后台，配置项目、创建和查询任务、管理插件 |
| ares-manager（工作区路径：`ares-manager`） | Go | 接收任务、调度下发、处理状态反馈、执行重试和过期管理 |
| ares-crawler-go-executor（工作区路径：`ares-crawler-go-executor`） | Go | 爬虫执行服务，包含各站点的实际抓取实现 |
| ares-sdk-go（工作区路径：`ares-sdk-go`） | Go | 执行服务框架：Kafka 消费、项目配置、并发、结果持久化和反馈 |
| ares-data-processor（工作区路径：`ares-data-processor`） | Java / Spring Boot / Gradle | 数据处理服务，加载 Bundle 并运行解析、投递流程 |
| ares-data-processor-bundles（工作区路径：`ares-data-processor-bundles`） | Java / Gradle | 各站点的 Parser、Delivery 插件；由 Processor 加载运行 |
| ares-artifact-go-sdk（工作区路径：`ares-artifact-go-sdk`） | Go | 原始结果等文件的存储、读取，支持 S3、MMS 和 Zstd 压缩 |
| ares-protocol（工作区路径：`ares-protocol`） | Protobuf | 服务间消息和数据引用协议 |
| franz-go（工作区路径：`franz-go`） | Go | Ares 使用的 Kafka 客户端定制版本 |

Executor、Manager、Processor 是服务。SDK、协议和 Bundle 为它们提供能力，不应把每个仓库都理解为一个独立运行的服务。

### 本地分支与本文分析版本

早期开发曾使用 `dev-operator`，当前分支基线、MR 目标和 TEST/LIVE 发布规则统一以 [Ares 分支与提交规范](./engineering.md) 为准。分支和工作区会继续变化，后续操作前应以 `git status`、`git log` 和实际远程分支为准，不依赖本文保存的历史 commit hash。

其余新下载的项目位于各自默认分支；`franz-go` 的默认分支为 `fix/share-routing-v1.22.2`。

## 3. eBay 的完整处理过程

业务项目 ID 为 `ebay-spu`，执行服务为 `ares-crawler-go-executor`。

### 3.1 输入与 URL 来源

任务参数示例：

```json
{
  "url": "https://www.ebay.com/itm/113697910750",
  "region": "US",
  "metadata": {
    "job_id": "example-batch"
  }
}
```

- 调用方在任务参数的 `url` 字段中提供商品地址。
- 当前支持 `ebay.com` 的 `/itm/` 商品页，`region` 省略时为 `US`，当前只接受 `US`。
- Executor 将地址规范化为 `https://www.ebay.com/itm/<item_id>`，只保留有效数字 `var` 参数。
- Manager API 中字段名是 `task_params`，类型为包含 JSON 的字符串；后台表单会处理外层编码，使用者在“任务参数”框里直接填 JSON 对象文本即可。
- 本 Group 中没有发现自动收集 eBay 商品 URL 并提交任务的程序。

另外，在 Group 之外的 [spark_scala_scripts](https://git.xxx/xxx/xxx/xxx/spark_scala_scripts) 找到了 eBay URL 清单生成逻辑：

| 用途 | URL 来源 |
|---|---|
| 种子清单 | `<种子池表>.offer_url`，筛选条件明确包含 eBay |
| 存量刷新清单 | `<商品快照表>.offer_url` |

已确认“数仓表 → Spark 清单”；**清单到当前 Ares 任务的提交程序，以及种子池最初如何收集 URL，尚未查明**。不能把这条线索直接当作当前线上 Ares 的完整来源证明。

### 3.2 抓取

```text
Go Executor → rust-tls-forward → ProxyRack 代理 → eBay 商品页
                                           → 商品描述页（若存在）
```

- 随机选择桌面浏览器指纹，生成 Akamai Cookie，经 `rust-tls-forward` 发起请求。
- 默认代理为 `proxyrack-ebay`，排除 VN 出口；目标市场为 US 不代表代理出口被固定为美国。
- 默认最多尝试 3 次，每次超时 15 秒，并受整条任务的截止时间约束。
- 最新主分支会从商品页提取 `itm.ebaydesc.com` 描述页地址，沿用同一代理和指纹额外请求一次。
- 描述页不重试；描述页失败不阻止商品页结果成功交付。
- `rust-tls-forward` 和代理是外部依赖，不属于这 9 个仓库。

| 页面状态 | 处理方式 |
|---|---|
| 正常商品页 | 交付解析 |
| 反爬挑战页、网络错误、其他 HTTP 错误 | 在次数及时间限制内重试 |
| 售罄页 | 先重抓；仍无正常结果时可交付已取得的售罄页 |
| 商品已结束、HTTP 404 | 交付解析，输出下架记录 |

执行器返回原始 HTML、页面状态、抓取时间、请求地址、指纹、出口国家，以及描述页地址、状态和 HTML。

### 3.3 解析与输出字段

Processor 按项目 ID 找到 eBay 的 Parser，将原始页面解析成商品记录。

| 类别 | 主要字段内容 |
|---|---|
| 商品 | ID、标题、URL、品牌、分类、属性参数、商品描述 |
| 价格 | 售价、原价、币种 |
| 销售状态 | 是否有货、已售数量、下架状态 |
| 规格 | 规格选项、价格、库存状态、图片，放在 `variant_list` 等字段中 |
| 图片 | 主图、商品图片、规格图片 |
| 卖家及政策 | 卖家名称、店铺地址、退货政策等 |
| 评价摘要 | 评分、评论数量；不代表另行抓取了完整评论列表 |
| 任务上下文 | 抓取时间、地区、任务 ID、批次 ID |

注意：

- 库存主要是“有货 / 无货”状态，不是精确库存数量。
- 每个商品输出一条主记录；规格放在 `variant_list`，代码说明由下游 Spark 展开。
- 当前 `variant_list` 展开实现针对单一规格维度；多维规格不能据此假定已输出全部 SKU 组合。
- 无法取得的字段可为空；存在字段名不代表该字段一定有数据。
- `ended`、`not_found` 输出 `offer_status=removed` 的记录。
- 最新主分支已支持 `product_desc`，需要成功取得描述页。较早本地分支中该字段为空。

### 3.4 存储与投递

存在两类结果：

1. **原始执行结果**：HTML 和抓取信息。常规任务链路由执行 SDK 先持久化，再通过 Kafka 发送正文或存储引用。
2. **解析结果**：标准商品 JSON。是否另行持久化，由项目的“处理配置 → 启用结果存储”决定。

eBay Delivery 将商品 JSON 投递到 `ares.sink.spu`，目标数仓结构为 `ods_ecomm_spu_hi`。本 Group 中没有最终入表程序。

若任务 `metadata.source_id` 精确等于 `auto-task`，最新主分支还会额外投递 `ares.sink.spu.autotask`；`metadata.passthrough` 会透传到结果。这个标记只说明任务如何被标记和路由，不能证明真实提交程序的身份。

普通任务不需要添加这些特殊来源字段。

## 4. 平台入口怎么理解

线上地址：[Ares 管理后台](https://ares.live.example.invalid)。TEST 入口为 <https://ares.test.example.invalid/>。左上角菜单可展开导航。三个运行服务的 CMDB 标识、SDU、Manager API 和 Consul 地址统一记录在 [新站点接入指南的服务与地址速查](./architecture.md#61-服务与地址速查)。

| 页面 | 主要用途 |
|---|---|
| [执行服务](https://ares.live.example.invalid/execution-services) | 登记执行服务 ID 和描述；页面登记本身不会部署 Go 服务 |
| [项目管理](https://ares.live.example.invalid/projects) | 配置业务项目，创建、查询任务，查看统计和告警 |
| [插件管理](https://ares.live.example.invalid/bundles) | 上传 Bundle JAR，发布版本，查看实例加载状态 |

项目对应一种抓取业务，如 `ebay-spu`、`lowes-review-list`。多个项目可以共用一个执行服务。

## 5. 日常使用：提交和查看一条 eBay 任务

### 5.1 新建任务

进入 [ebay-spu → 任务](https://ares.live.example.invalid/projects/ebay-spu?tab=tasks)，点击“新建任务”。

| 字段 | 填法 |
|---|---|
| 项目 | `ebay-spu` |
| 任务 ID | 自定义且在项目内未使用过，例如 `operator-test-001` |
| 优先级 | 初次使用可选“低” |
| 任务参数 | 填下面的 JSON 文本 |
| 过期时间 | 可留空，按项目规则计算 |

```json
{
  "url": "https://www.ebay.com/itm/113697910750",
  "region": "US"
}
```

“任务参数”要求非空合法 JSON，最大 2048 字节。任务 ID 不是商品 ID，重复抓取同一商品时应使用新的任务 ID。

点击“确定”后会创建真实线上任务，并可能立即开始抓取和投递。本次探索没有提交新任务。

### 5.2 看状态与错误

创建后刷新任务列表，点击任务 ID 或“详情”。

主要关注：就绪、已下发、执行成功 / 失败、解析成功 / 失败、投递成功 / 失败、无效、已过期。

“投递成功”表示处理链路已完成下游投递；最终数仓入表状态需要由下游确认。

任务详情“概览”可看创建时间、下发时间、重试次数和最近错误。列表中的“过期”用于终止任务有效性，不是重跑入口。

### 5.3 看参数和结果

| 任务详情标签 | 能看到什么 |
|---|---|
| 概览 | 状态、时间、重试次数、最近错误 |
| 任务参数 | 当时提交的 URL、region、metadata |
| 执行结果 | 存储 ID 和引用；点击“加载实际内容”读取原始抓取结果 |
| 解析结果 | 已保存的解析结果引用；未保存时显示“暂无结果引用” |

**解析结果页没有引用，不等于解析失败。** 应结合任务状态和项目的解析存储开关判断。

## 6. 项目详情各页怎么用

### 概览

每个配置区有自己的“保存”按钮。

| 配置区 | 主要设置 |
|---|---|
| 基本信息 | 执行负责人、解析负责人、描述；项目所属执行服务创建后不可修改 |
| 调度配置 | 启用下发、平台执行重试次数、租约、任务保留天数、时区、过期规则、运行窗口 |
| 执行配置 | 最大执行并发、原始结果存储、自定义抓取配置 |
| 处理配置 | 是否保存解析结果、解析结果存储、自定义处理配置 |

“启用下发”关闭后暂停新任务下发，不能把它当作立即取消所有在途请求的按钮。

平台的“最大重试次数”和 eBay 自定义配置的 `fetch_attempts` 不同：前者是任务层面的再次执行，后者是一次执行内部的请求尝试次数。

自定义配置是 JSON 对象，保存时全量替换，不做字段深合并。修改一个字段时应保留仍然需要的其他字段。

### 统计

查看不同状态的任务数量、执行 / 解析 / 投递成功率以及阶段转化率。页面标明为近似计数，分析异常时需结合具体任务。

### 告警

配置执行、解析、投递阶段的阈值和最小样本数。页面说明：每小时第 5 分钟评估上一个整小时，满足样本条件且低于阈值时，在告警群通知对应负责人。

### 任务

新建任务、按状态及时间筛选、进入任务详情。

## 7. 插件怎么上传和发布

1. 在 bundles 工程构建对应模块的可部署 Bundle JAR，构建环境应与发布环境匹配。
2. 进入“插件管理”，选择“上传插件”或插件详情中的“上传新版本”。
3. 选择 JAR；存储实例可使用已配置的系统默认值。
4. 上传后，在版本列表中选择“发布此版本”。
5. 检查“发布状态”，确认各 Processor 实例已加载目标版本；可展开实例明细排查失败。

上传和发布是两个动作。可部署文件通常位于模块的 `build/bundles/`，不能把 `build/libs/` 的普通 JAR 当成部署制品。版本码需按仓库规则递增，不能重复上传相同 Bundle ID 和版本码。

仓库也提供 Gradle 部署任务，说明见 bundles README（工作区路径：`ares-data-processor-bundles/README.md`）。

发布 Bundle 更新的是 Java 解析、投递插件；Go 抓取服务代码仍需通过现有服务部署流程更新。

## 8. 接入一个新站点要做什么

通常修改两个业务仓库：

| 项目 | 修改内容 |
|---|---|
| executor | 实现参数校验、抓取、代理、重试和结果封装；注册新的项目执行器 |
| bundles | 实现 Parser 和 Delivery，把页面转换为标准字段并投递指定目标 |

推荐顺序：

1. 确定项目 ID、输入参数、输出字段和投递目标。
2. 开发并验证执行器与 Bundle；代码中注册的项目 ID 与平台项目一致。
3. 先在目标环境的“项目管理 → 新建”登记代码将注册的所有项目，填写项目 ID、执行服务、负责人、描述、并发、存储和 custom；确认项目详情可正常读取。
4. 配齐代理后，再部署包含新执行器的 Go 服务，并确认 `/metrics` 健康检查成功。
5. 上传并发布 Bundle，确认 Processor 已加载。
6. 检查项目下发开关和运行窗口，提交一条小范围任务，核对执行、解析、派生和投递结果。
7. 接入自动任务生产方，确认 URL 清单及批量提交方式；再按业务需要调整规模和告警。

平台项目登记是 Executor 发布的前置条件，不是部署后的补充步骤。Executor 启动会读取代码中所有注册项目的 public entry；任何新增项目尚未在当前环境登记，都可能使整个服务以 `invalid public entry: unexpected end of JSON input` 退出，并导致 `/metrics` 启动检查失败。

Manager 另有 `/ares-manager/v1/tasks/create` 和 `/ares-manager/v1/tasks/batch_create` 接口，批量接入可参考 API 使用指南（工作区路径：`ares-manager/docs/api-usage-guide.md`）。

通常不需要修改 Manager、Processor、SDK、协议或前端。若新站点需要新的框架能力，再单独评估。

页面上创建项目只完成登记和配置，不能代替抓取代码开发、服务部署或插件发布；但对于代码中新注册的项目，平台登记必须先于 Executor 发布。

## 9. 本次线上观察快照

以下是 2026-10-27 浏览线上平台时的状态，不保证之后保持不变。

| 项目 | 观察结果 |
|---|---|
| 执行服务 | `ares-crawler-go-executor` |
| eBay 项目 | `ebay-spu`，启用下发 |
| 执行并发 | 10 |
| 平台最大执行重试次数 | 3 |
| 租约时长 | 30 分钟 |
| 任务保留天数 | 3 天 |
| 时区 | UTC+08:00 |
| 过期表达式 | `now().PlusHours(24)` |
| 运行窗口 | `Daily("00:00", "24:00")` |
| 原始执行结果存储 | `<LIVE 结果存储>` |
| 解析结果存储 | 开关关闭；表单保留 `parsed-results` 选项值 |
| eBay 插件 | 目标版本 4，4/4 个 Processor 实例已加载 |
| 任务样例 | `live1027:ebay-spu:113697910750`，状态为投递成功 |
| 样例解析结果页 | 显示“暂无结果引用”，与解析存储关闭一致 |

eBay 当前自定义执行配置：

```json
{
  "proxy": {
    "default": {
      "provider": "proxyrack-ebay",
      "exclude_countries": ["VN"]
    },
    "by_source": {
      "auto-task": {"provider": "oxylabs-direct", "country": "US"},
      "ecommerce-studio": {"provider": "oxylabs-direct", "country": "US"}
    }
  },
  "fetch_attempts": 3,
  "attempt_timeout_seconds": 15
}
```

本次未创建线上任务、上传或发布插件。新增站点的代理配置和正确 Consul 路径见 [Ares 新站点接入指南](./development.md)。

2026-10-27 另已在 LIVE 平台创建 `rakuten-spu` 项目并保存代理、并发、重试、存储和调度配置；本次没有创建任务、发布 Bundle 或部署 Executor。完整配置快照见 [Rakuten LIVE 项目创建记录](./development.md#63-rakuten-live-项目创建记录)。

## 10. 代码与文档定位

- [新站点接入指南](./development.md)：跨仓库开发、代理配置、平台接通和验收步骤。
- Manager 接口说明（工作区路径：`ares-manager/docs/api-usage-guide.md`）：项目和任务管理接口。
- Manager 批量任务提交设计（工作区路径：`ares-manager/docs/task-submission-design.md`）：批量提交及 `ares.task.submit`。
- 执行 SDK（工作区路径：`ares-sdk-go/README.md`）：下发、并发、原始结果存储、反馈及结果消息。
- Processor 流水线（工作区路径：`ares-data-processor/server/src/main/java/com/xxx/ares/data/processor/service/pipeline/PipelineService.java`）：解析、可选存储、投递和反馈。
- [最新 eBay Executor](https://git.xxx/xxx/xxx/xxx/ares/ares-crawler-go-executor/-/tree/17881b4e69d687201ed1cac7851385269bf8600e/internal/sites/projects/ebay/spu)：商品页和描述页抓取。
- [最新 eBay Bundle](https://git.xxx/xxx/xxx/xxx/ares/ares-data-processor-bundles/-/tree/848957c385bc5dde6a11637352becd0aaeec946a/ebay/ebay-spu)：商品字段解析和 Kafka 投递。
- [上游种子清单代码线索](https://git.xxx/xxx/xxx/xxx/spark_scala_scripts/-/blob/4174cc01f3f3af779c7f4ec8563868618b61f536/offer_daily_refresh/src/main/scala/com/xxx/ai/data/xxx/ads/crawler_offer_priority_push_detail_1d/Main.scala#L66)：eBay URL 的种子池读取逻辑，尚未与当前 Ares 提交方串通。

## 平台登录方式

- **Consul**：接收方在 [环境绑定说明](./environment.md) 中配置各环境、各作用域的本地凭据引用；仅在当前授权范围内读取。API 使用 `X-Consul-Token` 请求头，不能把 Token 放进 URL。
- **其他平台**：已有登录会话可正常使用；需要登录或重新认证时由用户完成，不自行搜索其凭据代登。
- 分发包不携带 Consul Token；接收方按 environment.md 配置本地凭据引用。原工作区的凭据提交授权不继承到分发包或其他部署。
