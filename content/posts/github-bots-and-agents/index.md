---
title: "GitHub bot初使用：更深一步接触自动化"
date: 2026-12-20T17:59:24+08:00
draft: false
tags: ["meta", "github", "bot", "agent"]
summary: "用bot管 个人public仓：repo治理、agent读告警修代码的闭环，还有Actions自动化。"
showTableOfContents: true
---

之前误打误撞，在blog仓刚建成一段时间，看到了Dependabot的PR，之前从来没触发过；然后GitHub上security and quality部分也有可选的功能。所以这周闲下来折腾一下，做了一次「public仓体检」：用 `gh` 把账号下25个public repo全部扫了一遍。结果有点出乎意料——公开仓的初始状态几乎只有secret scanning + push protection，分支保护、依赖告警、代码扫描都要自己主动补。一开Dependabot alerts就扫出一堆存量：其中有一个库高达90条、之前做课程设计的库也是68条、46条……懒癌犯了。

正好D老师（我的pi agent）平时就用 `gh` 操作仓库，于是顺手把bot也纳入了这套工作流。这篇就聊聊这轮折腾里关于bot选型、repo管理和与agent协作的感受。

我对于选择bot的最主要需求是，**它的产出能不能落进API、SARIF或仓库内文件里**——也就是agent能不能自己读到、自己修、再自己验证。根本的是要优化agent管理能力。

## 一、选bot的优先级

按这个原则排下来，大概分四档：

{{< bot-tier priority="P0" label="立刻上" tools="codeql:CodeQL, dependabot:Dependabot" >}}
CodeQL default setup和Dependabot alerts / security updates。免费、原生，告警进code scanning API，agent可以直接拉取→修→验证。这次我先拿最近活跃的库试一下，其他长期搁置的先归档。
{{< /bot-tier >}}

{{< bot-tier priority="P1" label="有Actions的仓" tools="zizmor:zizmor, scorecard:OSSF Scorecard" >}}
zizmor审计workflow的权限、未pin的action和script injection，SARIF进code scanning；OSSF Scorecard每周出评分，SARIF和 `gh api` 都能读。要注意Scorecard的很多告警是治理建议而不是漏洞。
{{< /bot-tier >}}

{{< bot-tier priority="P2" tools="renovate:Renovate" >}}
Renovate，用来替代Dependabot的version updates。仓内 `renovate.json` + dashboard issue，agent可读可改。安装得走Marketplace的mend.io交互授权一下，product选Renovate Only、模式Scan and Alert；默认onboarding会在 `renovate/configure` 分支开PR，把自己的自定义配置推到该分支再合并就行。
{{< /bot-tier >}}

{{< bot-tier priority="P3" label="暂不需要" tools="coderabbit:CodeRabbit, greptile:Greptile, qodo:Qodo, danger:Danger JS, reviewdog:reviewdog, mergify:Mergify, kodiak:Kodiak, stale:Stale" >}}
CodeRabbit / Greptile / Qodo——对于个人仓来说PR很少，agent自己review，纯刷评论；Danger JS / reviewdog / Mergify / Kodiak——PR流程型，我这边直推流程空转；Stale——会关长期issue/PR，还会干扰agent建的跟踪issue。
{{< /bot-tier >}}

毕竟工具不是越多越好，还是要适合，再加上自己也还不是复杂项目的维护者（希望未来可以进一步）。等需要PR流程和多人评审时再补充。

## 二、repo管理上的实际变化

落地之后，仓库状态变了不少：

- **分支保护**：5个活跃仓各建了一条active ruleset `protect-default-branch`，目标是 `refs/heads/main`，规则只有 `deletion` + `non_fast_forward`，`bypass_actors: []`（管理员也不能绕）。blog原来那条classic branch protection删掉，换成了ruleset。
- **Secret scanning + push protection**：25/25全开，顺手补开了几个漏的。non-provider patterns和validity checks还关着——validity checks的REST PATCH会被静默忽略，只能在每个仓的Settings → Code security UI手动开，记一笔。
- **Actions默认GITHUB_TOKEN**：全收紧成read + `can_approve_pull_request_reviews=false`，原来有三个仓是write。
- **安全文件与许可证**：补齐了`SECURITY.md` 和LICENSE；上游没有LICENSE的fork不擅加。
- **告警清零**：Dependabot alerts全开，扫出的存量逐条合并修复PR，那个90条的库降到0；对于fork的pi-powerline-footer被上游1.10迁移阻塞，就先不动了；两个课程旧仓直接归档。

取舍也很明确：没加必需评审和必需状态检查。Scorecard的 `CodeReview` 项需要第二个评审身份，单人直推天然做不到，接受就好；`BranchProtection` 的提示同理。只有deletion + non_fast_forward是不能让步的。

## 三、和agent的协作：从告警到修复闭环

流程大概是：agent通过 `gh api` 拉告警 → 定位到具体文件和告警类型 → 改代码/配置 → 本地跑测试 → 推送 → 看重扫结果，告警变 `fixed` 才算完。

拉告警的命令长这样：

```bash
gh api 'repos/OWNER/REPO/code-scanning/alerts?state=open&per_page=100' --paginate \
  --jq 'group_by(.tool.name) | map({tool: .[0].tool.name, n: length})'
```

顺带需要注意的是：`gh api` 失败时JSON错误体走的是stdout，直接管道给jq可能把错误当数据聚合，要判 `message` 或退出码；另外OAuth token缺`workflow`scope时，`PUT` 改workflow文件会返回404且不提示scope，解法是 `gh auth refresh -s workflow` 或者干脆SSH push。

### 实例一：博客的code scanning告警

CodeQL和zizmor扫出来之后，D老师拉了告警，定位到vendored主题里的两处前端脚本：

- `search.js` 把搜索结果的标题、摘要、链接直接拼进 `innerHTML`——XSS风险。补了 `escapeHTML`，摘要改用 `DOMParser` 提取纯文本；
- `email.js` 把 `atob` 解出来的地址直接塞进 `href`，没有协议校验。改成 `new URL()` 解析后只放行 `mailto:`。

顺手还做了两件事：把 `actions-hugo` 从浮动的`@v3`pin到v3.3.0的commit SHA；把 `pages.yml` 顶层的 `pages: write` / `id-token: write` 挪到deploy job里（最小权限）。

本地 `bash scripts/test.sh`（lint + 四套自测 + 文档链接检查）全绿后推main，重扫后CodeQL和zizmor的open告警清零。有个意外收获：主题是vendored进仓库的，告警指向的JS可以直接修，不用等上游发版。

### 实例二：notes仓的Renovate

Renovate装好后在仓库里开了Dependency Dashboard issue（#7）。D老师读issue，只升级非主版本依赖，结果Quartz插件升级把产物测试弄红了，又顺藤摸瓜改转置、标注、属性面板的适配补丁，本地验证后合入main。整个过程人只做了最后review。

这就比较爽了，bot直接成了**给agent提供结构化待办的输入源**；Actions和本地测试则充当验证器。agent能闭环的前提是「读得到、测得了」，bot充实了这一点。反过来，像 `CodeReview` 这种需要另一个人的治理项，agent也做不了，坦然接受就好。

不过刚开始用也有些问题：Dependabot修传递依赖时，如果祖先包把漏洞版本精确pin死了（比如pi-coding-agent 1.10.0里的minimatch / semver），不要盲目升祖先大版本，在根 `package.json` 加 `overrides` 强制到修复版，本地测试通过后再推；重扫告警变成 `fixed` 才算完成，别把「PR合了」当终点。

## 四、GitHub Actions自动化

本站本身就是Actions的重度用户，干脆借这轮体检把这块也理了一遍：

- **pages.yml**：push main / PR / 手动触发。PR只build不deploy，deploy job的 `if` 把PR挡掉；fork PR直接跳过（拿不到Pages权限，跑了只会红）。
- **security.yml**：push / PR / 每日定时。用uvx钉版shellcheck-py和ruff，只挑「一定是bug」那一档规则；Hugo构建后跑 `scripts/security-check.sh` 不变量自检。
- **layout-probe.yml**：独立job跑渲染层几何探针（browser-harness + Chrome for Testing，四档断点扫宽）。刻意和线上健康检查分开，免得浏览器超时和「线上健康」互相掩盖；push main也触发，否则直推时几何断言根本跑不到。
- **zizmor.yml / scorecard.yml**：一个审workflow自身，一个每周出治理评分。

两条设计原则：一是所有action钉commit SHA + 注释版本，workflow顶层只留 `contents: read`，需要时job级最小权限，`persist-credentials: false`；二是**门禁要证明自己会红**——之前特意发过几次「红证据」提交（临时违反lint规则、改坏断言），确认CI真的判红，再撤销恢复。只有看到过红灯的门禁才算门禁，不然只是装饰。

期间Security checks还定时红过一次：shellcheck的SC2337（`pipefail` 下 `grep -q` 的竞争条件），顺手把版本钉死修掉了。另外Actions 60天无活动自动停用的坑我在上一篇提过，长期不写文章就要手动 `workflow_dispatch` 唤醒。

## 五、一点感受

1. 感觉越用GitHub越觉得只接触到了皮毛...以前这些库的默认security强度还是不够哈哈哈。
2. bot选型看「可编程性」：输出落到API / SARIF / 文件里的留下，纯评论的去掉。对agent友好，就是对自己友好。
3. 按需自动化。单人直推 + agent自己review的模式下，PR流程型的bot收益基本就没了；Scorecard的治理告警也要挑着做，别被评分牵着走。
4. 验证要看外部证据：告警变 `fixed`、重扫清零、CI真红过，比「我已经改了」靠谱得多。

下一步可能试试Release Please这种能进API的，当然是后话了。
