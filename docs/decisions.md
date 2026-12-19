# 取舍记录

跨模块、有明确代价的结构性取舍记在这里。单条决策被翻案、且需要论证备选方案时，才升级成 `docs/adr/NNNN-*.md`（花园站的两条架构决策与评论方案已是 ADR）。

← 返回 [README](../README.zh-CN.md)，英文版见 [README.md](../README.md)

- **DNS 走子域委派而不是 DNSHE 直连 A 记录**：`de5.net` 整域在 DNSHE，但 DNS 希望在 Cloudflare 统一管（与旧 `lexigraph` 一致）。代价：多一层 NS 委派 + 多一个 CF zone 维护。收益：以后加记录/换目标都在 CF 一个界面。
- **灰云（DNS only）不是可选项而是硬要求**：橙云时 Pages 的 Let's Encrypt 校验会失败，且 CF 边缘在国内实测半通。
- **主题 vendored 而非 submodule**：本机到 `github.com:443` 实测持续不通（git clone 134s 超时），但 `codeload.github.com` 可下载打包；vendored 后 CI 不需要 `submodules: true`，也不受上游 retag 影响。代价：约 12MB 主题进仓库，升级走脚本。
- **评论走 giscus、浏览量继续不做**：第三方运行时资源的唯一例外只有评论脚本一条，取舍、代价与范围见 [ADR 0003](adr/0003-comments-via-giscus.md)；原「关掉 Firebase views/likes」的理由（不为首屏挂外部请求）依然成立。
- **联系渠道直接挂 Outlook 别名，不走自有域名转发**：CF Email Routing 能收（MX/SPF 已就位），但转发到 Outlook 多一层故障点（destination 验证、目的地拒收、垃圾过滤任一环失败，读者都以为已送达）。改为关于页直接公开 Outlook 别名，回信 From 与收件地址一致。代价：公开别名与 Microsoft 账号绑定，轮换要新建别名并改站点一处；反收割只靠「别名可轮换」，不做图片化或 JS 拼装（地址已公开，拼装只藏 href、藏不住可见文本，还会伤无 JS 与读屏）。回退：改回自有域名转发只需一条 routing rule + 站点一行。
- **代码与内容分许可**：`content/` 走 CC BY-NC-SA 4.0（允许转载/翻译，禁商用，要求同许可回馈），其余走 MIT；vendored 主题保留上游 MIT 并单列 `NOTICE`。代价：GitHub 仓库页头只显示 "View license" 而非单一标识，且新增文件时要判断落在哪个范围。收益：正文不被当成代码授权，主题归属不留模糊地带。notes 站自 2026-12-19 起采用同一分许可（笔记内容 CC BY-NC-SA 4.0、站点代码 MIT），两站正文许可一致。
- **首页站点统计：只有「已运行」现算，其余三项构建期冻结**：文章数、总字数、最后发文只由发文事件驱动，构建期求值天然正确；运行时长随时间自走，冻住等于在首屏放一个必然过期的数字，而「N 天前」这类构建期相对时间更是下次发文前一直错。代价：多一段第一方内联脚本（全站唯一纯展示用客户端计算）与一条锚点参数，且跨时区一致性要靠 UTC 计日。退路：删掉脚本保留构建期值，数字在两次构建之间滞后，其余不变。指标口径见 [CONTEXT.md](../CONTEXT.md) 的「站点统计 / 运行时长」词条。

- **顶栏固定用主题自带变体，不自己写定位**：`[header] layout = "fixed-fill"` 一行切换，另配三处站点级修正——占位块按断点压到条高（各断点的具体像素值见 [`test/layout-breaks.json`](../test/layout-breaks.json)，那里是唯一来源；样式与清单任一侧漏改都会被 `scripts/security-check.sh` 或渲染探针判红）、跳过链接落点从主题的 `-125px` 改为条高、目录宽屏偏移从 140px 收到 72px，打印时隐藏固定条。代价：站点覆盖了主题的 `layouts/partials/header/fixed-fill.html`（只为把 148px 死白的占位块换成类钩子）与四十余行原生 CSS（`border-b`、`backdrop-blur` 不在主题 Tailwind 产物里），主题升级时要复核这份 override；自写 `position: sticky` 已被实测否决（`body` 的 `h-screen` 让它只粘一屏）。收益：深浅色与 EN/中 切换在任意滚动位置都可点。回退是一行配置 + 删掉对应 CSS 与两条产物断言。

- **顶栏条高从「视觉验收」升级为「可复跑的断言」**：上一票落地固定顶栏时，条高与占位高度靠人手起浏览器量、截图、肉眼对，同一个数字在票里、文档里、样式注释里各抄一遍，改一次高度就要全部重来，而渲染层的量测只活在当次会话——这正是它的翻案理由。现在两条防线各管一段：`scripts/security-check.sh` 里的静态断言证明「产物里的规则含清单要的数」，`scripts/measure-layout.sh` 用浏览器证明「画出来的盒子真的是那个数」，期望值只有一份（[`test/layout-breaks.json`](../test/layout-breaks.json)），禁止从产物反推（反推会让断言永远绿）。代价：多一个需要浏览器的脚本与一条 CI job（浏览器只在 CI 与本地显式运行时启动，静态断言零依赖），以及清单里每项要写清数字的来历。回退约一小时：删掉探针、清单与 CI job，静态断言改回读上游 CSS 字面量即可退回手工量。不升 ADR：这是一条单点取舍，备选只有「继续手工测」，没有需要长期对照的架构冲突；篇幅与影响面都不到 ADR 的门槛（判据见本文件开头）。

- **脚本级防线交给 lint，规则只挑「一定是 bug」那一档**：`scripts/` 下 5 个 Python + 5 个 shell，此前只有两套行为测试，未定义名、多余 import、脚本站不住的引号全靠人工评审发现。现在 `security.yml` 跑 `shellcheck -S warning` + `ruff --select E9,F63,F7,F82,F401`，本地同一套由 `scripts/test.sh` 分派（四套自测的解释器各不相同，手记调用顺序迟早漏一套）。代价：多两步 CI（约 3 秒）与 `browser-harness` 注入 helper 的一处文件级 `noqa`；全量 ruff 仍有几十条风格告警（`printf` 写法、f-string 无占位符之类），**故意不拦**——先让红灯等于「代码有 bug」，风格收紧留到有人愿意清完那批告警时。回退：删两行 `run` 即可，行为测试不受影响。

- **feature 的 spec 与票留在本地 `.scratch/`，不进仓库**：`.scratch/` 已被 `.gitignore` 排除（grilling 过程产物不该当仓库内容）。代价：feature 落地合并后，spec、票、实施方案只活在本机磁盘，换机器或新会话接手只能读 commit 与记忆库。若某个 feature 的决策需要长期可查，把结论写进本文件或 ADR，别指望 `.scratch` 里的原文。

- **界面双语走客户端语言层，不走 Hugo 原生多语言**：原生方案会给每篇中文正文生成 `/en/` 副本，而 `head.html` 的 `hreflang` 会对搜索引擎声明「两种语言版本」，正文却完全一样 → 重复内容与假语言信号。改为单 URL + `data-ui-lang` 客户端替换界面文案（`docs/ui-language.md`）。代价：字典是主题 i18n 表的生成物，主题升级后必须重跑 `scripts/gen-ui-dict.py`，否则漏译；`<html lang>` 不随之变化（已知 a11y 取舍）。收益：URL 稳定、无重复内容、正文零改动。

花园站分工与内容来源的架构决策见 [`adr/`](adr/)。
