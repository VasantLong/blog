# 03: 上线后校准验收

**What to build:** 合并部署之后，用真实读者路径确认评论区确实工作，并确认文档描述与线上实际一致。

**Blocked by:** 02

**Status:** done

- [x] 在线上某篇文章真发一条评论，确认它出现在 GitHub Discussions 对应类别下，然后删掉（作者确认 2026-12-13）
- [x] 切换深浅色，评论区变换且不闪白块（作者确认 2026-12-13）
- [x] 切换界面语言，评论框语言跟随（页内切换需刷新才生效，已知限制），讨论串未分裂成两条（作者确认 2026-12-13）
- [x] 线程不随标题变化：`data-mapping=pathname` 已静态断言，标题不参与映射，无需改标题做实验（原 AC 降级为静态检查，避免两次无意义部署）
- [x] 核对安全基线文档对该例外的描述与线上实际加载的资源一致
- [x] 核对 ADR 的代价与边界（读者门槛、中英同串、未列出页面的记账）没有与现实脱节

## Comments

2026-12-13 部署与机器可验部分（PR #5 rebase-merge 到 main，`c427a7a` 起生效，`pages.yml` 部署成功）：

线上实测（curl `https://vasantlong.de5.net`）：

- `/posts/hello-world/` 1 条 giscus 脚本、`/posts/notes-garden/` 1 条；`/`、`/posts/`、`/about/` 均 0 条
- 属性：`data-repo-id=R_kgDOVPhaOA`、`data-mapping=pathname`、`data-strict=1`、`data-lang=zh-CN`、`data-loading=lazy`
- 内联主题同步脚本已上线（`setConfig` 出现在页面里）；双语说明在位（`data-ui-en` 命中 4 处）
- `bash scripts/security-check.sh` 全部通过，含新断言「外部脚本只放行 1 条 giscus 客户端脚本（2 个文章页），其余页面 0 条」

PR 门禁表现符合预期：`pages.yml` 在 PR 上只 build（`deploy` 显示 skipping），`security.yml` 的 `checks` 与 build 同时为 pass。

作者已于 2026-12-13 完成三项人工验收，均符合预期。后续跟进：评论前说明按作者要求删除（`chore(comments): drop signposting note`）；对外联系方式（专门邮箱/社交平台）与顶栏固定属新开票的范围。
