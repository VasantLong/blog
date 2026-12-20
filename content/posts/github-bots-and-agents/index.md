---
title: "GitHub bot 初使用：更深一步接触自动化"
date: 2026-12-20T17:59:24+08:00
draft: false
tags: ["meta", "github", "bot", "agent"]
summary: "用 bot 管 个人public仓：repo 治理、agent 读告警修代码的闭环，还有 Actions 自动化。"
showTableOfContents: true
---

之前误打误撞，在blog仓刚建成一段时间，看到了Dependabot的PR，之前从来没触发过；然后GitHub上security and quality部分也有可选的功能。所以这周闲下来折腾一下，做了一次「public仓体检」：用 `gh` 把账号下 25 个 public repo 全部扫了一遍。结果有点出乎意料——公开仓的初始状态几乎只有 secret scanning + push protection，分支保护、依赖告警、代码扫描都要自己主动补。一开 Dependabot alerts 就扫出一堆存量：其中有一个库高达 90 条、之前做课程设计的库也是 68 条、46 条……懒癌犯了。

正好 D老师（我的 pi agent）平时就用 `gh` 操作仓库，于是顺手把 bot 也纳入了这套工作流。这篇就聊聊这轮折腾里关于 bot 选型、repo 管理和与 agent 协作的感受。

我对于选择bot的最主要需求是，**它的产出能不能落进 API、SARIF 或仓库内文件里**——也就是 agent 能不能自己读到、自己修、再自己验证。根本的是要优化agent管理能力。

## 一、选 bot 的优先级

按这个原则排下来，大概分四档：

{{< bot-tier priority="P0" label="立刻上" tools="codeql:CodeQL, dependabot:Dependabot" >}}
CodeQL default setup 和 Dependabot alerts / security updates。免费、原生，告警进 code scanning API，agent 可以直接拉取→修→验证。这次我先拿最近活跃的库试一下，其他长期搁置的先归档。
{{< /bot-tier >}}

{{< bot-tier priority="P1" label="有 Actions 的仓" tools="zizmor:zizmor, scorecard:OSSF Scorecard" >}}
zizmor 审计 workflow 的权限、未 pin 的 action 和 script injection，SARIF 进 code scanning；OSSF Scorecard 每周出评分，SARIF 和 `gh api` 都能读。要注意 Scorecard 的很多告警是治理建议而不是漏洞。
{{< /bot-tier >}}

{{< bot-tier priority="P2" tools="renovate:Renovate" >}}
Renovate，用来替代 Dependabot 的 version updates。仓内 `renovate.json` + dashboard issue，agent 可读可改。安装得走 Marketplace 的 mend.io交互授权一下，product选 Renovate Only、模式 Scan and Alert；默认 onboarding 会在 `renovate/configure` 分支开 PR，把自己的自定义配置推到该分支再合并就行。
{{< /bot-tier >}}

{{< bot-tier priority="P3" label="暂不需要" tools="coderabbit:CodeRabbit, greptile:Greptile, qodo:Qodo, danger:Danger JS, reviewdog:reviewdog, mergify:Mergify, kodiak:Kodiak, stale:Stale" >}}
CodeRabbit / Greptile / Qodo——对于个人仓来说PR很少，agent 自己 review，纯刷评论；Danger JS / reviewdog / Mergify / Kodiak——PR 流程型，我这边直推流程空转；Stale——会关长期 issue/PR，还会干扰 agent 建的跟踪 issue。
{{< /bot-tier >}}

毕竟工具不是越多越好，还是要适合，再加上自己也还不是复杂项目的维护者（希望未来可以进一步）。等需要 PR 流程和多人评审时再补充。

## 二、repo 管理上的实际变化

落地之后，仓库状态变了不少：

- **分支保护**：5 个活跃仓各建了一条 active ruleset `protect-default-branch`，目标是 `refs/heads/main`，规则只有 `deletion` + `non_fast_forward`，`bypass_actors: []`（管理员也不能绕）。blog 原来那条 classic branch protection 删掉，换成了 ruleset。
- **Secret scanning + push protection**：25/25 全开，顺手补开了几个漏的。non-provider patterns 和 validity checks 还关着——validity checks 的 REST PATCH 会被静默忽略，只能在每个仓的 Settings → Code security UI 手动开，记一笔。
- **Actions 默认 GITHUB_TOKEN**：全收紧成 read + `can_approve_pull_request_reviews=false`，原来有三个仓是 write。
- **安全文件与许可证**：补齐了`SECURITY.md` 和 LICENSE ；上游没有 LICENSE 的 fork 不擅加。
- **告警清零**：Dependabot alerts 全开，扫出的存量逐条合并修复 PR，那个 90 条的库降到 0；对于fork的pi-powerline-footer 被上游 1.10 迁移阻塞，就先不动了；两个课程旧仓直接归档。

取舍也很明确：没加必需评审和必需状态检查。Scorecard 的 `CodeReview` 项需要第二个评审身份，单人直推天然做不到，接受就好；`BranchProtection` 的提示同理。只有 deletion + non_fast_forward 是不能让步的。

## 三、和 agent 的协作：从告警到修复闭环

流程大概是：agent 通过 `gh api` 拉告警 → 定位到具体文件和告警类型 → 改代码/配置 → 本地跑测试 → 推送 → 看重扫结果，告警变 `fixed` 才算完。

拉告警的命令长这样：

```bash
gh api 'repos/OWNER/REPO/code-scanning/alerts?state=open&per_page=100' --paginate \
  --jq 'group_by(.tool.name) | map({tool: .[0].tool.name, n: length})'
```

顺带需要注意的是：`gh api` 失败时 JSON 错误体走的是 stdout，直接管道给 jq 可能把错误当数据聚合，要判 `message` 或退出码；另外 OAuth token 缺 `workflow` scope 时，`PUT` 改 workflow 文件会返回 404 且不提示 scope，解法是 `gh auth refresh -s workflow` 或者干脆 SSH push。

### 实例一：博客的 code scanning 告警

CodeQL 和 zizmor 扫出来之后，D老师拉了告警，定位到 vendored 主题里的两处前端脚本：

- `search.js` 把搜索结果的标题、摘要、链接直接拼进 `innerHTML`——XSS 风险。补了 `escapeHTML`，摘要改用 `DOMParser` 提取纯文本；
- `email.js` 把 `atob` 解出来的地址直接塞进 `href`，没有协议校验。改成 `new URL()` 解析后只放行 `mailto:`。

顺手还做了两件事：把 `actions-hugo` 从浮动的 `@v3` pin 到 v3.3.0 的 commit SHA；把 `pages.yml` 顶层的 `pages: write` / `id-token: write` 挪到 deploy job 里（最小权限）。

本地 `bash scripts/test.sh`（lint + 四套自测 + 文档链接检查）全绿后推 main，重扫后 CodeQL 和 zizmor 的 open 告警清零。有个意外收获：主题是 vendored 进仓库的，告警指向的 JS 可以直接修，不用等上游发版。

### 实例二：notes 仓的 Renovate

Renovate 装好后在仓库里开了 Dependency Dashboard issue（#7）。D老师读 issue，只升级非主版本依赖，结果 Quartz 插件升级把产物测试弄红了，又顺藤摸瓜改转置、标注、属性面板的适配补丁，本地验证后合入 main。整个过程人只做了最后 review。

这就比较爽了，bot 直接成了**给 agent 提供结构化待办的输入源**；Actions 和本地测试则充当验证器。agent 能闭环的前提是「读得到、测得了」，bot充实了这一点。反过来，像 `CodeReview` 这种需要另一个人的治理项，agent 也做不了，坦然接受就好。

不过刚开始用也有些问题：Dependabot 修传递依赖时，如果祖先包把漏洞版本精确 pin 死了（比如 pi-coding-agent 1.10.0 里的 minimatch / semver），不要盲目升祖先大版本，在根 `package.json` 加 `overrides` 强制到修复版，本地测试通过后再推；重扫告警变成 `fixed` 才算完成，别把「PR 合了」当终点。

## 四、GitHub Actions 自动化

本站本身就是 Actions 的重度用户，干脆借这轮体检把这块也理了一遍：

- **pages.yml**：push main / PR / 手动触发。PR 只 build 不 deploy，deploy job 的 `if` 把 PR 挡掉；fork PR 直接跳过（拿不到 Pages 权限，跑了只会红）。
- **security.yml**：push / PR / 每日定时。用 uvx 钉版 shellcheck-py 和 ruff，只挑「一定是 bug」那一档规则；Hugo 构建后跑 `scripts/security-check.sh` 不变量自检。
- **layout-probe.yml**：独立 job 跑渲染层几何探针（browser-harness + Chrome for Testing，四档断点扫宽）。刻意和线上健康检查分开，免得浏览器超时和「线上健康」互相掩盖；push main 也触发，否则直推时几何断言根本跑不到。
- **zizmor.yml / scorecard.yml**：一个审 workflow 自身，一个每周出治理评分。

两条设计原则：一是所有 action 钉 commit SHA + 注释版本，workflow 顶层只留 `contents: read`，需要时 job 级最小权限，`persist-credentials: false`；二是**门禁要证明自己会红**——之前特意发过几次「红证据」提交（临时违反 lint 规则、改坏断言），确认 CI 真的判红，再撤销恢复。只有看到过红灯的门禁才算门禁，不然只是装饰。

期间 Security checks 还定时红过一次：shellcheck 的 SC2337（`pipefail` 下 `grep -q` 的竞争条件），顺手把版本钉死修掉了。另外 Actions 60 天无活动自动停用的坑我在上一篇提过，长期不写文章就要手动 `workflow_dispatch` 唤醒。

## 五、一点感受

1. 感觉越用GitHub越觉得只接触到了皮毛...以前这些库的默认security强度还是不够哈哈哈。
2. bot 选型看「可编程性」：输出落到 API / SARIF / 文件里的留下，纯评论的去掉。对 agent 友好，就是对自己友好。
3. 按需自动化。单人直推 + agent 自己 review 的模式下，PR 流程型的 bot 收益基本就没了；Scorecard 的治理告警也要挑着做，别被评分牵着走。
4. 验证要看外部证据：告警变 `fixed`、重扫清零、CI 真红过，比「我已经改了」靠谱得多。

下一步可能试试 Release Please 这种能进 API 的，当然是后话了。
