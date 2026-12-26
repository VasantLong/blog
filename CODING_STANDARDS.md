# CODING_STANDARDS.md

> 供 `/code-review` 的 **Standards 轴**与 reviewer 子代理读的判据清单。纪律来源是全局 `~/.pi/agent/AGENTS.md` 与本仓 `AGENTS.md`；这里只收**能在 diff 上判定**的规则。
> 机械项优先做成检查，本文件留的是检查抓不到的判断题。一条一行，判据不清就不写进来。

## 机械项（已有检查；reviewer 只需指出「没跑」或「被绕过」）

| 判据                                                           | 执行者                                                                       |
| -------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| 站点不变量（CNAME、界面字典无漂移、产物无残留模板注释等）      | `bash scripts/security-check.sh`                                            |
| 渲染层几何探针（条高 / 占位 / 溢出 / 吸顶，期望值单一来源）    | `bash scripts/measure-layout.sh`（期望值见 `test/layout-breaks.json`）     |
| shellcheck 警告 + ruff 未定义名/语法错/多余 import             | `bash scripts/test.sh`                                                      |
| 判定层 / 静态断言 / 探针契约 / 中英文空格自测                 | `bash scripts/test.sh`                                                      |
| 仓库文档相对 Markdown 链接可解析                               | `bash scripts/test.sh`（`scripts/check-doc-links.py`）                     |
| 文章附件（来自其他 GitHub 仓的复制件）与源一致                 | `bash scripts/test.sh`（本地哈希）+ `bash scripts/security-check.sh`（上游） |
| 正文中文与英文/数字之间不加空格（content/**/*.md）             | `bash scripts/test.sh`（`scripts/check-cjk-spacing.py`）                  |
| 站点可构建（Hugo extended，CI 同版本）                         | `hugo --minify --gc --cleanDestinationDir`                                  |

## 判断题（Standards 轴人工裁决）

- 一个提交只做一件事；格式 `type(scope): English (中文关键词)`；分支 `feat/` `fix/` `test/`。
- 不掩盖报错：不加 `@ts-ignore`、不禁用断言；找不到根因先停。
- 不手改 `themes/blowfish/`；定制走 `assets/`、`layouts/` 的站点级 override，站点自有排版写进 `layouts/partials/extend-head.html` 的手写 CSS（站点 `layouts/` 里的新 Tailwind utility 不进主题产物）。
- 不提交 `public/`、`resources/`；不动 `static/CNAME`；不动 `config/_default/markup.toml` 的 goldmark/highlight/tableOfContents 段；不给 Pages 开 Cloudflare 橙云，不在 `de5.net` 父域做配置。
- 界面字典是生成物：不手改 `assets/data/ui-i18n.json`；改主题 i18n 或站点文案后重跑 `scripts/gen-ui-dict.py`，手写补充进 `data/ui-i18n-overlay.yaml`；正文/文章标题/summary 永不进字典。
- 关于页大标题由 `layouts/about/single.html` + frontmatter `titleEn` 生成，正文不手写语言标题。
- 文章正文不是 Go 模板：`content/*.md` 里不写 `{{/* … */}}`，注释只写在模板里。
- 新增文件落在正确许可范围：`content/` 是 CC BY-NC-SA 4.0（`LICENSE-CONTENT`），其余是 MIT（`LICENSE`），`themes/blowfish/` 保留上游 MIT 且别删自带 `LICENSE`。
- 第三方运行时资源基线为零，唯一例外是评论区 giscus 脚本；新增任何外部资源要同步 `scripts/security-check.sh` 与 `docs/security.md`。
- 同一事实只写一处：硬规则在 `AGENTS.md`，术语在 `CONTEXT.md`，跨模块取舍在 `docs/decisions.md`，架构决策在 `docs/adr/`，agent 约定在 `docs/agents/`，操作手册在 `docs/*.md`；别处只留指针。
- 新增或改动的路径、命令、变量名必须真实存在；删文件后同步相对链接与 README 文档表。
- 改触发器/条件时保留 PR 门禁：`pages.yml` 在 PR 上只 build、不 deploy。
- 临时文件放 `~/tmp/blog/`（一次性输出可放 `/tmp`），仓库内不建 `tmp/`；可复跑测试脚本放 `test/` 或 `scripts/tests/`。
- `.scratch/` 是本地 spec / 票据草稿，永不提交进 git；结论压进代码、测试、ADR 或 `CONTEXT.md`。
- 文档写绝对日期（`2026-12-19`），不写「今天 / 最近 / 刚刚」；操作文档中文为主，标识符与命令保持原文。

## 谁维护

| 角色                           | 职责                                                                                            |
| ------------------------------ | ----------------------------------------------------------------------------------------------- |
| `/retro`                       | 提出新判据：机械项 → 做成检查并加进上表；判断题 → 写进上一节                                    |
| `/code-review`（Standards 轴） | 逐条对照 diff 裁决；发现新判据缺口时提给用户，不自己发明规则                                    |
| `/neat-freak`                  | 收敛唯一 owner：同一条规则只留在本文件、`AGENTS.md`、`CONTEXT.md` 或 `docs/` 之一            |
