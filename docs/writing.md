# 写作与发布

一篇文章从建稿到线上的完整路径。← 返回 [README](../README.zh-CN.md)，英文版见 [README.md](../README.md)

Hugo 已装在 `~/.local/bin/hugo`（v0.168.0 extended，PATH 里可直接用）；CI 用的是同一个版本号。

## 1. 建稿

```bash
cd ~/projects/blog
scripts/new-post.sh my-slug "文章标题" "标签1,标签2"   # slug 决定 URL: /posts/my-slug/
# 等价手动方式：hugo new content posts/my-slug/index.md
```

生成的是 `content/posts/<slug>/index.md`，`draft: true`（**草稿不会被构建、不会被部署**）。

## 2. 写 + 预览

```bash
hugo server -D                 # http://127.0.0.1:1313，-D 让草稿也显示
```

常用 front matter：

| 字段                  | 作用                                                                             |
| --------------------- | -------------------------------------------------------------------------------- |
| `title` / `date`      | 标题、发布日（`date` 在未来且 `buildFuture=false` 时**不会构建**，等于定时发布） |
| `tags`                | 自动生成 `/tags/<tag>/` 归档页                                                   |
| `summary`             | 列表页摘要；不填则截取正文                                                       |
| `draft`               | `true` = 草稿                                                                    |
| `showTableOfContents` | 是否显示目录                                                                     |
| `cover` / `images`    | 特色图（写在 front matter，图片放同目录）                                        |

图片用 **page bundle**：放在 `content/posts/<slug>/` 里，正文写 `![说明](photo.png)`（同目录相对路径，构建时自动处理）。如果图片是从别的 GitHub 仓复制来的，在 `test/attachment-sources.json` 登记源仓/路径/分支/commit/sha256：`scripts/test.sh` 离线校验本地哈希，`scripts/security-check.sh` 再核上游 `main` 是否漂移。

数学公式要加短代码才会加载 KaTeX：

```markdown
{{</* katex */>}}
行内 $E=mc^2$，块级 $$\int_0^1 x^2 dx$$
```

## 排版约定

- 中文与英文/数字之间不加空格：`中文English`、`2027年`；纯英文/数字短语内部照常空格：`vivo Y93`、`GitHub Actions`。
- 正文（含 front matter 文本）由 `python3 scripts/check-cjk-spacing.py` 检查，命中会打印 `路径:行:列` 和原文片段；`bash scripts/test.sh` 自动跑。
- 跳过范围：fenced code、行内代码、Markdown 链接目标、裸 URL、HTML 标签、引用定义行，以及 `draft: true` 草稿（含行尾注释）。
- 只扫 `content/**/*.md`；站点配置 `config/`、主题 i18n 与生成物 `assets/data/ui-i18n.json` 不在检查范围内。缩进代码块不跳过（只认 Markdown 围栏代码块）。

## 站点自定义短代码

`layouts/shortcodes/` 下有两个站点自有短代码（不来自主题）：

| 短代码 | 调用 | 说明 |
| --- | --- | --- |
| `site-stats` | `{{< site-stats >}}` | 首页站点统计（文章数 / 总字数 / 最后发文 / 运行时长），无参数；锚点日期只在 `config/_default/params.toml` 的 `[siteStats]` 声明 |
| `bot-tier` | `{{< bot-tier priority="P1" label="有Actions的仓" tools="zizmor:zizmor, scorecard:OSSF Scorecard" >}}`…`{{< /bot-tier >}}` | 工具档位卡片：`priority`（P0–P3）、`label`（可选）、`tools`（逗号分隔的 `key:显示名`）；key 到 logo 的映射只在 `layouts/shortcodes/bot-tier.html` 维护，未知 key 构建即报错；说明正文写在标签之间（按 Markdown 渲染） |

样式都写进 `layouts/partials/extend-head.html` 的手写 CSS（站点 `layouts/` 里的新 Tailwind utility 不生效，见 [`ui-language.md`](ui-language.md)）。`bot-tier` 用到的 13 个 logo 在 `static/images/bots/`，来源与许可见 [`assets.md`](assets.md)。

## 3. 发布

```bash
# 1) 把 draft 改 false
hugo --minify --gc --cleanDestinationDir   # 本地先构建一遍，确认没报错
bash scripts/test.sh                        # 唯一测试入口：lint + 全部自测
bash scripts/security-check.sh              # 站点不变量自检（需先构建出 public/）

# 2) 提交（commit 格式：type(scope): English (中文关键词)）
git add content/posts/my-slug && git commit -m "feat(posts): add my-slug (新文章标题)"
git push origin main
```

> `--cleanDestinationDir` 别省：删掉或改名文章后，不加它 `public/` 里会留**僵尸页**（本地预览会看到已删的文章）。CI 是全新 checkout，不受影响。

## 4. 验证（以下都过才算发完）

```bash
# a) push main 触发的 5 条 workflow 都绿：
#    Deploy Hugo site to Pages / Security checks / Layout probe /
#    Scorecard supply-chain security / zizmor
gh run list --branch main --limit 10 --json name,status,conclusion,headSha \
  --jq '.[] | "\(.headSha[0:7]) \(.name): \(.status)/\(.conclusion)"'
# 没有 gh 时用 REST API：
curl -s "https://api.github.com/repos/VasantLong/blog/actions/runs?branch=main&per_page=10" \
  | jq -r '.workflow_runs[] | "\(.name): \(.status)/\(.conclusion)"'

# b) 本地不变量自检（含产物静态资源存在性）
bash scripts/security-check.sh

# c) 线上真的能打开（CDN 生效通常几秒）
curl -s -o /dev/null -w '%{http_code}\n' https://vasantlong.de5.net/posts/my-slug/
```

> `scorecard.yml` 与 `zizmor.yml` 也会随 push `main` 跑，漏看它们等于没验证完。

## 5. 直接推 `main` 合规吗？

合规。分支保护只禁 **force-push / 删除分支**，不禁正常推送——单人博客不值得为每篇文章走 PR。
