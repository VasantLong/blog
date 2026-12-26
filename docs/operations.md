# 运维：验收、主题升级、workflow 维护

← 返回 [README](../README.zh-CN.md)，英文版见 [README.md](../README.md)

## 验收（可随时重跑）

```bash
dig +short vasantlong.de5.net A          # 4 个 185.199.x.153
dig +short vasantlong.de5.net CAA; dig +short de5.net CAA    # 均为空 → 不限制 Let's Encrypt
curl -sI https://vasantlong.de5.net | head -3                # HTTP/2 200
curl -s https://vasantlong.de5.net | grep -o '<title>[^<]*</title>'   # <title>Vasant Long</title>
for p in / /about/ /tags/ /posts/hello-world/ /sitemap.xml /robots.txt; do
  printf '%-20s %s\n' "$p" "$(curl -s -o /dev/null -w '%{http_code}' https://vasantlong.de5.net$p)"
done
curl -s -o /dev/null -w '%{http_code}\n' https://vasantlong.de5.net/no-such-page/   # 404
openssl s_client -connect vasantlong.de5.net:443 -servername vasantlong.de5.net </dev/null 2>/dev/null | openssl x509 -noout -subject -dates
```

2026-10-19 实测：首页 200 / total 0.52s（TLS 建连 0.42s）、CSS 200（131KB）、文章页表格与 KaTeX 正常。

机器可读的那组不变量在 `scripts/security-check.sh`（条目会随站点能力增减，文档里不记数）（`security.yml` 每跑同一套）；基线与结构性限制见 [`security.md`](security.md)。

## 主题升级

```bash
scripts/update-theme.sh v3.10.0        # 下载 → 裁剪 → 替换 themes/blowfish（旧版进 ~/tmp/quarantine）
~/tmp/hugo/hugo --minify --gc          # 本地先确认构建通过
git diff --stat themes/blowfish | tail -3
```

```bash
python3 scripts/gen-ui-dict.py          # 界面字典是主题 i18n 表的生成物，升级后必须重生成
python3 scripts/gen-ui-dict.py --check  # 应与 --check 输出一致（security-check.sh 也会调它）
```

升级后把新版本号写进本文件与 commit message，并同步 [`../README.md`](../README.md)「仓库结构」里的 vX.Y.Z。

## Workflow 维护

| Workflow | 文件 | 触发 | 干什么 |
| --- | --- | --- | --- |
| Deploy Hugo site to Pages | `pages.yml` | push/PR `main`、`workflow_dispatch` | 构建；仅非 PR 时部署 |
| Security checks | `security.yml` | push/PR `main`、定时、`workflow_dispatch` | lint（shellcheck/ruff）、构建产物不变量、线上可用性/证书/DNS |
| Layout probe | `layout-probe.yml` | push/PR `main`、`workflow_dispatch` | 浏览器渲染层几何探针（`scripts/measure-layout.sh`）+ `scripts/test.sh --no-lint`（自测、文档链接、附件哈希、中英文空格） |
| Scorecard supply-chain security | `scorecard.yml` | push `main`、定时 | OSSF Scorecard 供应链评分 |
| zizmor | `zizmor.yml` | push `main`、PR 任意分支 | 审计 `.github/workflows/` 本身 |

- PR 上 `pages.yml` 只构建、不部署（靠 `deploy` job 的 `if: github.event_name != 'pull_request'`；**删了它 PR 就会去部署生产**）；`security.yml` / `layout-probe.yml` / `zizmor.yml` 在 PR 上照跑，改触发器时别弄丢这层门禁。`pages.yml` 与 `security.yml` 的 job 各有 fork 守卫（`pull_request.head.repo.full_name == github.repository`），fork PR 拿不到 `pages`/`id-token` 权限，跑了只会红。
- `concurrency` 按 ref 分组（`pages-${{ github.ref }}`），PR 之间互不阻塞，main 仍串行。
- 定时 job 在仓库连续 **60 天无活动**后会被 GitHub 自动停用；正常写文章就够保持活跃，长期不写记得手动 `workflow_dispatch` 唤醒一次。
- 改 Hugo 版本要三处一起改：`pages.yml` / `security.yml` / `layout-probe.yml` 各自的 `HUGO_VERSION` 与 `with.hugo-version`。
- 发布后验证用 `gh run list --branch main --limit 10` 一次看全 5 条（见 [`writing.md`](writing.md) 第 4 节）。
