# 站点统计 — grilling 结论

**日期**: 2026-12-13 · **状态**: grill 完成，待 `/to-spec`

## 事实基线

- 2 篇文章（2026-10-19、2026-11-22）；`hasCJKLanguage = true` → `WordCount` 按字计，单篇 200 / 1907，合计 2107。
- 站点首提交 = 首篇文章日期 = 2026-10-19；grill 当天（2026-12-13）为第 55 天。
- 首页 = Blowfish `profile` 布局：头部（头像/姓名/headline）→ `content/_index.md` 的 `.Content`（prose 容器）→「最近文章」。
- 站脚已站点级覆盖（两行：版权 + 许可/构建声明）。
- 双语 = 生成字典（`assets/data/ui-i18n.json`）+ `ui-lang.js` 客户端替换；只认精确串与主题 i18n 的 `(\d+)` 模式；站点自有文案靠 `data-ui-zh` / `data-ui-en` 双段（页脚、关于页已用）。
- `layouts/shortcodes/` 尚不存在。

## 已定决策

- **D1 范围**：四项 = 文章数 / 总字数 / 最后发文 / 运行时长；不新增（评论数、标签数、平均字数、订阅数不做）；浏览量按 ADR 0003 不做。
- **D2 口径**：文章数 = `posts` 下已发布文章；总字数 = 各文章 `.WordCount` 求和（含代码块，不含 frontmatter / 图片 alt）；最后发文 = 最新文章 `date` 的绝对日期；运行时长 = 自锚点起的整天数，锚点 2026-10-19。
- **D3 时效**：运行时长在浏览器现算（内联 JS + 构建期锚点常量），其余三项构建期冻结。理由：它是唯一「时间自己会走」的指标，冻结它等于在首页放一个必然过期的数字。
- **D4 位置**：首页 `content/_index.md` 的 `{{< stats >}}`，落在 `.Content`（头部下方、最近文章上方），单点。
- **D5 双语**：`data-ui-zh` / `data-ui-en` 双段，不扩字典生成器（4 个固定标签，重复成本一次性）。
- **D6 形态**：一行文字，`2 篇文章 · 2107 字 · 最后发文 2026-11-22 · 已运行 55 天`；卡片 / 表格否决。
- **D7 数字格式**：不加千分位。
- **D8 JS 三细节**：渐进增强（模板先渲染构建期值）、只改 `[data-stats-days]` 数字节点（语言层零耦合）、UTC 计日（跨时区同数）、锚点单点在 `hugo.toml` 的 `[params.siteStats] startDate`。
- **D9 守卫**：`scripts/security-check.sh` 加 ① 首页含 `data-site-stats` + 四指标中英双段；② 声称文章数 == `public/posts/**/index.html` 实际页数（排除 `/page/`）；③ 首页含锚点日期字面量。不做字数交叉校验（会被 `showWordCount: false` frontmatter 误伤）。
- **D10 载体**：短代码 `layouts/shortcodes/site-stats.html`（站点级，不动主题），不覆盖 `home/profile.html`。
- **D11 文档**：`CONTEXT.md` 词条（站点统计 / 访问统计 / 运行时长）；`docs/decisions.md` 一条（运行时长现算 + 其余冻结）；`docs/adr/0003` 的「构建期可算的统计另计」改为指向该条；`docs/ui-language.md` 的双段例外清单补首页统计；不新建 ADR。

## 验收

1. `hugo --minify --gc --cleanDestinationDir` + `bash scripts/security-check.sh` 全绿（含 D9 新断言）
2. 中/EN 切换四标签正确；深浅色可读；375px 不溢出；禁用 JS 后数字仍在
3. 临时加一篇 `draft: false` 测试文章 → 文章数与字数同步 +N → 删除恢复（不提交）
4. 线上首页数字与本地一致，隔天 `data-stats-days` 递增

## 未决（留给后续工序）

- 实现顺序与票拆分 → `/to-tickets`
- 将来是否区分「正文字数 / 含代码字数」（等读者提出再说）
