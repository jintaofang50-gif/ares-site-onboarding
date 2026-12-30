> 分发版参考：保留源文档的章节、流程与实例；内部地址、人员、服务标识和本机路径已替换为示例别名。所有 `.example.invalid` 地址均不可执行，不证明接收方已有服务。正文历史成功、权限与部署记录不是当前环境事实；以 environment.md 和当前任务授权为准。

# Ares 工程规范

本文件集中维护分支、提交、MR、修改范围和结构化解析要求。两部分分别保留原规范完整内容；工作区 AGENTS.md 提供执行入口，仓库自身 AGENTS.md 仍然适用。

- 第一部分：分支、提交与发布边界。
- 第二部分：结构化解析、正则、测试与审查要求。

# 第一部分：分支与提交

本文是 Ares 多仓库开发的分支操作入口，适用于新站点、新任务类型及跨 Executor/Bundle 的业务改动。与旧文档中的历史 `main` 流程冲突时，以本文的当前分支策略为准。

整理日期：2026-10-29（北京时间）；2026-11-04 更新 Bundles 分支策略。远程分支可能调整，每次操作前仍必须以 `git remote show origin` 和实际的 MR 目标为准。

## 1. 当前仓库分支策略

| 仓库 | 常规新站点是否修改 | 功能分支基线 | MR 目标 |
|---|---:|---|---|
| `ares-crawler-go-executor` | 是 | 最新 `origin/develop` | `develop` |
| `ares-data-processor-bundles` | 是 | 最新 `origin/main` | `main`（不再使用 `develop`） |
| `ares-data-processor` | 否，不属于新站点接入范围 | 不建分支 | 不建 MR |
| 其他 Ares 仓库 | 通常否 | 操作前单独确认 | 操作前单独确认 |

不得因为某仓库的远程 HEAD 指向 `main`，就自动把新功能 MR 提到 `main`。当前 Executor 的开发集成目标是 `develop`；Bundles 自 2026-11-04 起不用 `develop`，MR 经代码审查（如 @<代码审查机器人>）后合入 `main`，TEST 与 LIVE 都从 `origin/main` 发布，只在部署阶段区分环境。

`ares-data-processor` 属于通用框架，不是本新站点接入工作的修改范围。不为它创建站点功能分支，不修改、提交、推送或部署 Processor。如果发现现有 Processor API 确实无法完成必需契约，应停止扩大改动，记录具体缺口并交由 Processor 负责人处理。不得把“新站点开发”或“可选字段缺失”解释为 Processor 改动授权。

## 2. 分支类型与命名

### 2.1 站点功能分支

一个站点或一个独立任务类型使用独立功能分支：

```text
feat_<site>_<purpose>
```

例如：

```text
feat_yahoo_product_discovery
feat_rakuten_spu
```

同一业务需要同时修改 Executor 和 Bundles 时，两个仓库使用相同分支名，但各自提交、各自建 MR。

功能分支只包含该站点/任务的改动。不得带入其他站点的未合并代码，不得为了顺手修复看到的问题而修改其他人的代码。发现无关问题只记录和报告；如果是当前操作误带入的无关变更，应在提交前恢复到分支基线。

### 2.2 联合分支

历史上曾用联合分支组合多个未合并功能：

```text
integration/<site-or-feature-list>
```

例如：

```text
integration/rakuten-walmart-target-yahoo
```

当前正式 TEST 发布只使用 `develop`，不使用功能分支或联合分支。联合分支不是站点的主开发分支，不应作为站点 MR 的源分支，也不得整体反向合入单站点分支。除非用户为一次性本地比较明确要求，不再新建联合分支。

### 2.3 个人长期分支

`dev-operator` 等个人长期分支可作为临时实验或历史工作分支，但新站点应使用命名清楚的独立功能分支，避免 MR 夹带无关站点。

## 3. 新建或切换分支

建分支前必须对每个目标仓库执行状态检查：

```sh
git status --short --branch
git remote show origin
git branch -a
```

硬性规则：

1. 保留已有 staged、unstaged 和 untracked 文件；不得为切分支自动 `stash`、`reset --hard`、`clean` 或覆盖文件。
2. 用户要求“同步最新”或“从最新目标分支开始”时，先 `git fetch origin`，再以更新后的远程引用为基线。
3. Executor 的常规新功能从 `origin/develop` 创建，Bundles 从 `origin/main` 创建；不从旧的个人分支或联合分支创建。
4. 同名分支已存在时先检查其基线和工作区，不覆盖、不重建、不强制移动分支。

新建示例（已获授权同步远程时）：

```sh
git fetch origin
git switch -c feat_yahoo_product_discovery origin/develop
```

如果当前工作区无法安全切换，停止操作并说明冲突；不得自动处理用户的未提交改动。

## 4. TEST 环境与分支合并

### 4.1 TEST 必须先合并发布来源

新功能必须先通过 MR 合入各仓库的发布来源，再发布 TEST：Executor 为 `develop`，Bundles 为 `main`（不再使用 `develop`）：

```text
Executor: feat_<site>_<purpose> → develop → origin/develop 部署 TEST
Bundles:  feat_<site>_<purpose> → main → 从 origin/main 执行 bundle-deploy-test；LIVE 用同一提交执行 bundle-deploy-live
```

不直接向 TEST 发布功能分支、个人分支或联合分支。发布前同时确认 Executor 的 `origin/develop` 和 Bundles 的 `origin/main` 都已包含本次对应提交，避免 Executor 与 Bundle 版本错位。从干净工作区（无未提交改动）构建 Bundle，避免把本地改动打进包。

分支合入发布来源只代表代码具备发布条件，不代表可以立刻部署 Executor。代码中新注册的所有项目必须先在 TEST Ares Manager 登记并完成执行服务、custom、存储和调度配置；否则 Executor 启动读取 public entry 时会因空响应退出，导致整个服务的 `/metrics` 健康检查失败。完整顺序见 [Ares 新站点接入指南](./development.md#62-平台接通步骤)。

### 4.2 功能分支合并

当前常规 MR 方向是：

```text
Executor: feat_<site>_<purpose> → develop
Bundles:  feat_<site>_<purpose> → main
```

合并规则：

1. 先完成本地验收，再建站点功能 MR；MR 合入发布来源（Executor `develop` / Bundles `main`）后才进行 TEST 发布和链路测试。
2. AI 不直接合并 MR，除非用户当前明确授权；默认由用户或 reviewer 合并。
3. 不直接推送 `develop` 或 `main`。
4. 不自动 rebase、squash、amend、force-push 或把目标分支合入功能分支；冲突时先报告差异并等待处理方案。
5. Executor 和 Bundles 的 MR 要各自检查 diff，不能因为分支同名就假定两边改动一致。

### 4.3 LIVE 分支来源

`main` 是 LIVE 发布基线。Executor 功能先合入 `develop`，再按团队发布流程把经验证内容推进到 `main`。Bundles 的 `main` 同时是 TEST 与 LIVE 的来源，TEST 通过后对同一提交执行 LIVE 部署。未获明确授权时，AI 不自行创建 `develop → main` MR、不自行合并 MR，不触发 LIVE 发布。

## 5. Commit 规则

Commit 必须由用户明确要求。“开发完成”、“可以测试”或“我来合并”不自动等于授权 commit/push。

每个仓库单独提交，一个 commit 只表达一个目的。同一功能的实现、测试和就近文档可放在同一 commit；无关修复、临时输出和其他人的改动不得夹带。

提交前必须：

1. 运行与改动相匹配的最窄有效测试，重要链路再跑全仓检查。
2. 只用显式路径或明确 hunk 暂存，不默认使用 `git add .` 或 `git add -A`。
3. 检查 `git diff --cached --check`、`git diff --cached`、`git status --short --branch`。
4. 确认不包含密码、API Key、Cookie、真实 HTML/JSON/CSV、日志、构建产物或本地测试输出。
5. 对每个被修改的旧文件与基线比较，确认没有改变其他站点的 import、注册、路由或配置。

提交信息使用中文优先的 Conventional Commit，空一行后增加英文等价摘要：

```text
feat: 新增 Yahoo 商品发现执行器

English: add Yahoo product discovery executors
```

## 6. Push 规则

Push 也必须由用户明确要求；用户同时说“commit+push”时可连续完成。

```sh
git push -u origin feat_<site>_<purpose>
```

禁止默认强推，不使用 `--force` 或 `--force-with-lease`。Push 后检查本地 HEAD 与远程同名分支一致，工作区应为干净或只保留用户已知的未提交改动。

## 7. 标准检查清单

### 开发前

- 已确认本次改动涉及哪些仓库。
- 已确认功能分支基线和 MR 目标。
- 已确认工作区中没有会被覆盖的用户改动。
- 两个业务仓库需要同时改动时，使用同名功能分支。

### 提交前

- 功能分支只包含本站点/任务。
- 实现、测试和站点文档同步。
- 本地敏感配置和真实页面未进入 Git。
- 暂存 diff 已逐项检查，没有无关站点变更。
- 已记录通过的测试和未验证项。

### TEST 后

- Executor 与相关 Bundle 已使用同一功能版本验证。
- 单页小范围 smoke 成功后，才执行首页大批量派生。
- 任务执行、解析、派生和 Kafka 投递都有证据。
- TEST 修复仍通过独立功能/fix 分支 MR 合入发布来源（Executor `develop` / Bundles `main`），再重新发布；不直接改或推 `develop`、`main`。

## 8. Yahoo 商品发现当前实例

```text
Executor 分支: feat_yahoo_product_discovery
Bundles  分支: feat_yahoo_product_discovery
MR 目标:       develop
TEST:            两个功能分支先合入 develop，再部署/发布 develop
Processor:       不属于本工作范围，不建分支、不修改、不部署
```


---

# 第二部分：结构化解析与正则

> **当前团队规范（优先于本部分下文）：Executor 与 Bundles 一律不使用正则表达式**，包括 Go `regexp`、Java `Pattern`/`Matcher`，以及按正则解释参数的 `String.split`、`matches`、`replaceAll`、`replaceFirst`。改用 `net/url`、`strings`、`strconv`、标准解析器、逐字符判断，Java 用 `indexOf`、`String.lines()`、commons-lang `StringUtils`。修改存量代码时一并替换并补边界测试，保证接受的输入与原正则一致。下文第 3、5 节“允许使用正则的场景/实现要求”及示例中的正则仅为历史内容，不得据此新增正则。

本文约束 Ares Executor、Bundle、本地 MVP 和验收工具中的页面解析实现。目标是避免用正则表达式模拟 HTML、JSON、URL 等结构化解析器，降低页面改版后静默错位、误匹配和性能退化的风险。

## 1. 核心原则

> 正则表达式只能处理无嵌套、边界明确、长度受控的叶子字符串；不得用于解析 HTML、JSON、完整 URL 或其他结构化数据。

能用结构解析器、字段访问、路径分段或类型转换完成的，不使用正则。正则不是结构化解析失败后的兜底方案；找不到预期结构时应显式失败、记录可诊断信息，并通过真实页面重新确认数据源。

## 2. 解析工具优先级

按输入类型选择专用工具：

| 输入 | 应优先使用 | 禁止做法 |
|---|---|---|
| HTML | Java 使用 Jsoup；Go 使用 `golang.org/x/net/html` | 用正则提取标签、属性、脚本正文或跨标签内容 |
| JSON | Java 使用 Fastjson2 等 JSON 库；Go 使用 `encoding/json` | 从 JSON 文本中用正则提取字段或数组 |
| URL | Java 使用 `URI`/`URL`；Go 使用 `net/url` | 用一个正则解析 scheme、host、path、query 和 fragment |
| 查询参数 | URL 解析器提供的 query API | 字符串截取或正则匹配 `?key=value` |
| 时间、数字、枚举 | 对应的格式化器、数值转换和枚举映射 | 用宽泛正则抓取一个“看起来像”的值 |
| 页面内嵌状态 | 先用 HTML 解析器定位节点，再用 JSON 库解析节点内容 | 对整页 HTML 使用跨行正则搜索对象 |

结构化数据存在多个候选来源时，先依据页面语义和身份关系确定权威数据源，再实现明确的字段路径；不得把多个来源交给宽泛正则碰运气。

## 3. 允许使用正则的场景

只有同时满足以下条件时才考虑正则：

1. 输入已经缩小到一个叶子字符串，不是整页 HTML、JSON 文本或完整 URL。
2. 字符串格式无嵌套，开始、结束和字符集合明确。
3. 输入长度有天然上限或在调用前显式限制。
4. 专用解析器、简单字段访问、`split`、前后缀判断或数值转换不能更清楚地完成任务。

典型允许场景：

- 校验固定格式的商品 ID、邮编或纯数字分类 ID。
- 对已经由 URL 解析器取得的单个路径段做格式校验。
- 从已经定位出的短文本中提取百分比等有限模式。
- 对叶子文本做范围明确的规范化，并且 DOM 遍历不能更准确地表达其语义。

即使属于允许场景，也优先选择更简单的实现。例如 `strings.HasSuffix`、`URI.getPath()` 后的路径分段、整数转换通常比正则更易读、更安全。

## 4. 禁止使用正则的场景

- 从 HTML 中提取标签、属性、`script` 内容、商品卡片或跨标签描述。
- 从 JSON 字符串中提取字段、对象、数组或判断嵌套结构。
- 解析完整 URL 或手工拆解查询参数。
- 使用 `.*`、跨行模式等从整页响应中“尽量抓一个值”。
- 在结构化解析失败后以正则静默回退，并继续投递成功结果。
- 用一个正则同时承担页面识别、字段定位、业务校验和数据转换。
- 对不受控外部输入使用可能产生灾难性回溯的表达式，包括嵌套量词和含糊的多分支重复。

结构节点缺失、类型变化或身份不一致时，Parser 必须按契约返回错误或明确空值；不得通过正则从附近文本猜测字段，从而制造“有值但错位”的结果。

## 5. 正则实现要求

确需使用正则时，必须满足以下工程要求：

1. 预编译为具名常量，不在循环或高频路径中重复编译。
2. 校验型表达式使用 `^`、`$` 或语言等价能力明确匹配边界。
3. 表达式附近写明输入契约、允许示例和拒绝示例；不能只写“解析 URL”“提取内容”等宽泛注释。
4. 调用前限制输入范围和长度；不得直接把完整响应正文交给正则。
5. 避免嵌套量词、无限制通配符、复杂回溯和难以审查的超长表达式。
6. 捕获组只表达一类明确数据；如果需要大量捕获组，通常说明应改用结构化解析器。
7. 正则失败不得自动改用更宽松的正则继续猜测。

## 6. 测试与验收要求

每个业务正则至少覆盖：

- 正常输入。
- 空值和非法输入。
- 边界值和最大允许长度。
- 与合法格式相近但必须拒绝的输入。
- 防止部分匹配的前后缀干扰输入。

涉及页面字段时，还必须遵守真实页面验收规范：从原始 HTML 或内嵌状态独立提取页面事实，再与 Parser 输出比较。测试不能只证明正则能匹配 fixture，也要证明字段属于正确商品、SKU、卖家或页面区域。

页面改版导致结构节点消失时，应让测试明确失败。不得为了让旧测试继续通过而增加一个从整页文本抓值的正则兜底。

## 7. 代码审查清单

新增或修改正则时，审查者必须确认：

- 是否存在专用结构解析器或更简单的字符串/API 实现。
- 输入是否已经是长度受控的叶子字符串。
- 是否可能跨商品、SKU、卖家、评论或页面区域错位。
- 是否会在异常页面、挑战页或错误响应中误匹配。
- 是否具有明确边界、可读命名、契约注释和正反测试。
- 失败时是否显式暴露结构变化，而不是静默产出错误数据。
- 是否存在复杂回溯或大输入性能风险。

任一项无法确认时，不应批准该正则进入正式解析链路。

## 8. Yahoo 当前实现示例

Yahoo SPU 的主要实现符合结构化解析原则：

```text
HTML
  → Jsoup 定位 script#__NEXT_DATA__
  → Fastjson2 解析 JSON
  → 按明确字段路径读取商品、价格、库存、变体和评论
```

以下用法边界需要保持清楚：

- `yahoo-category` 当前用锚定正则校验已经由 `URI.getPath()` 取得的分类路径，并提取纯数字分类 ID。该输入范围有限，可以接受；后续若路径规则变复杂，应改成 URI 路径分段和逐段校验，而不是扩大正则。
- `yahoo-spu` 当前在商品描述规范化时用正则把少量 HTML 结束标签转换成换行。该逻辑只处理已定位的描述字段，不得扩展为从整页 HTML 提取描述；若需支持带属性的块级标签或复杂嵌套，应改用 Jsoup DOM 遍历。
- `yahoo-category-list` 使用 Jsoup、Fastjson2 和 URI 路径分段解析商品，不应新增整页正则兜底。
- Go Executor 使用 HTML tokenizer 和 `encoding/json` 判断 `__NEXT_DATA__` 是否有效，不承担完整业务字段解析，也不应通过正则识别商品字段。

## 9. 新站点落地要求

新站点在 MVP 和站点 README 中必须写明：

1. HTML、JSON、API 或 sitemap 的权威数据源。
2. 使用的结构化解析器和关键节点/字段路径。
3. 页面结构缺失时的失败或空值策略。
4. 必须使用正则的叶子字段、输入边界和测试样例。

正式实现和验收代码都必须遵守本文。不得在验收器中复制 Parser 的正则或字段路径来自证正确。
