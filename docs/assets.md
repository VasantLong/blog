# 静态资源与第三方品牌标识

← 返回 [README](../README.zh-CN.md)，英文版见 [README.md](../README.md)

`static/images/bots/` 下的 13 个 logo 是文章「GitHub bot 初使用」档位卡片用到的第三方品牌标识。它们**不适用根许可 MIT**：商标与品牌标识归各自所有者，此处仅用于指名道姓地评论对应工具；每个文件的来源与上游许可如下。

| 文件 | 对应工具 | 来源 URL | 许可 / 备注 |
| --- | --- | --- | --- |
| `codeql.svg` | CodeQL | <https://raw.githubusercontent.com/github/vscode-codeql/main/extensions/ql-vscode/media/logo.svg> | github/vscode-codeql 仓库资源，遵循该仓库许可 |
| `dependabot.svg` | Dependabot | <https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/dependabot.svg> | Simple Icons（图标文件 CC0 1.0）；root `fill="#025E8C"` |
| `zizmor.svg` | zizmor | <https://docs.zizmor.sh/assets/rainbow.svg> | zizmor 官方文档站资源 |
| `scorecard.svg` | OSSF Scorecard | <https://raw.githubusercontent.com/ossf/scorecard-action/main/artwork/Scorecard_Icon.svg> | ossf/scorecard-action 仓库 artwork |
| `renovate.svg` | Renovate | <https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/renovate.svg> | Simple Icons（CC0 1.0）；root `fill="#308BE3"` |
| `coderabbit.svg` | CodeRabbit | <https://api.iconify.design/logos/coderabbit-icon.svg> | Iconify `logos` 集合；上游许可见该集合元数据 |
| `greptile.svg` | Greptile | <https://www.greptile.com/logo.svg> | Greptile 官网资源 |
| `qodo.svg` | Qodo | <https://api.iconify.design/logos/qodo-icon.svg> | Iconify `logos` 集合；上游许可见该集合元数据 |
| `danger.png` | Danger JS | <https://danger.systems/images/home/js-logo@2x-4f54ca85.png> | danger.systems 官网资源 |
| `reviewdog.png` | reviewdog | <https://raw.githubusercontent.com/reviewdog/reviewdog/master/assets/reviewdog.logo.png> | reviewdog 仓库资源 |
| `mergify.svg` | Mergify | <https://mergify.com/favicon.svg> | Mergify 官网资源 |
| `kodiak.png` | Kodiak | <https://raw.githubusercontent.com/chdsbd/kodiak/master/assets/logo.png> | chdsbd/kodiak 仓库资源 |
| `stale.svg` | Stale | <https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/probot.svg> | Simple Icons 的 Probot 标识（Stale 是 Probot app）；CC0 1.0；root `fill="#00B0D8"` |

## 归一化约定

站点把 logo 统一渲染在 32×32 的白色圆角块里（CSS 在 `layouts/partials/extend-head.html` 的 `.bot-logo`），因此资源需要先做一致化处理：

- **SVG**：去掉根元素的固定 `width` / `height`，保留 `viewBox`；去掉 `role="img"` 与 `<title>`，避免被读屏重复朗读；单色 Simple Icons 在根节点补品牌 `fill`（否则默认黑色）；带 `<style>` / class 的（如 Mergify）去掉样式块和 class，让白底块上保持可读。
- **PNG**：按 alpha 通道裁掉透明边（阈值 `a > 8`），再 `thumbnail((128, 128))` 缩放，保留 RGBA。
- **构建期校验**：`scripts/security-check.sh` 遍历产物里的本地 `img[src]` / `link[href]`，映射回 `public/` 断言文件存在——文件名拼错或漏提交会直接在本地/CI 判红，而不是线上 404。

更换或新增 logo 时：更新本表 → 更新 `layouts/shortcodes/bot-tier.html` 的 key→文件映射 → 重跑 `hugo --minify --gc --cleanDestinationDir` 与 `bash scripts/security-check.sh`。素材检索与下载的可复用配方见 pi-sync KB `infrastructure/品牌logo素材来源.md`。
