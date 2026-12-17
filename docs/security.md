# 安全基线（2026-10-19 审查）

← 返回 [README](../README.zh-CN.md)，英文版见 [README.md](../README.md)

## 已开

- HTTPS 强制（Enforce HTTPS）+ Let's Encrypt 证书；`http → https` 301
- `main` 分支保护：禁 force-push、禁删除，**admin 同样受限**（enforce_admins=true）
- Actions 全部钉 commit SHA（不再是可变 tag `@v4/@v5`）
- Actions 默认 `GITHUB_TOKEN` 权限 = read-only；workflow 自身最小权限（`contents: read` + `pages: write` + `id-token: write`）
- secret scanning + push protection（公开仓默认开启）
- 仓库 Issues 已关闭（公开仓任何人可提交，少一个垃圾/社工入口）
- Dependabot alerts + security updates 已开启（无 npm 依赖，主要盯 actions 版本）
- 站点第三方运行时资源**只有一条**：文章页的 giscus 评论脚本 `https://giscus.app/client.js`。例外范围只限 `posts` 的文章页，首页 / 文章列表 / 关于 / 标签页为 0 条；理由与代价见 [ADR 0003](adr/0003-comments-via-giscus.md)。除此之外无 CDN、无外部字体、无统计、无表单提交、无 cookie；本地资源全部带 `integrity`
- 上述例外由 `scripts/security-check.sh` **等值放行**：产物里指向该脚本的引用恰好一条且等于该常量，出现第二条外部脚本或出现在非文章页即判红（不是「≤1」，也没有清单文件）

## CI 工具链（构建期，非访客运行时）

只在 Actions 里跑、不下发到产物，因此不算上面那条「第三方运行时资源」；但它们仍然是要维护的外部依赖，逐条记在这里，改版本时两处同步：

- **Actions**：全部钉 commit SHA（含 `browser-actions/setup-chrome`、`astral-sh/setup-uv`、`peaceiris/actions-hugo`），由 Dependabot 的 actions 通道跟踪。
- **Hugo**：`pages.yml` / `security.yml` / `layout-probe.yml` 三处都是 `0.168.0` extended；版本号只在各 workflow 的 `HUGO_VERSION` env 里改。
- **browser-harness**：PyPI 包，钉 `browser-harness==0.1.16`（`.github/workflows/layout-probe.yml`）。**PyPI 不在 Dependabot 视野内**——升级要手动改版本号并重跑探针 job，升级后本地 `bh` 也要跟着换，否则两边行为不一致。
- **Chrome for Testing**：`setup-chrome` 的 `chrome-version: stable` 是唯一故意浮动的通道（浏览器本身没有可钉的语义版本），只活在 runner 的临时目录里，卸机器即消失。
- **lint 两个包**：`shellcheck-py`（PyPI 自带 shellcheck 0.12.0 二进制，省掉 apt 与 sudo）与 `ruff`，都由 `uvx` 临时拉取并在本地与 CI 共用同一条命令（`scripts/test.sh`）。`shellcheck-py` 钉 `==0.12.0.1`（`scripts/test.sh` 与 `.github/workflows/security.yml` 两处同步）：上游新增规则会让不钉版本的定时 job 无声变红（2026-12-16 的 SC2337 即此）。`ruff` 仍不钉版本（只挑 E9/F63/F7/F82/F401 这档确定的 bug 规则）。

探针 job 只读仓库、只用 `contents: read` 权限，不接触任何 secret。

## 结构性限制（改不了，记录在案）

GitHub Pages **不下发自定义响应头** → 没有 HSTS / CSP / X-Content-Type-Options / Referrer-Policy。
要安全头只能二选一：① 换 Cloudflare Pages（支持 `_headers` 文件）；② 经 CF 代理注入 —— **不可取**，橙云会让 Pages 自定义域名校验与证书签发失败，且 CF 边缘在国内实测半通。

## 账号 / DNS 侧待办（不在本仓，见 `~/projects/vps/TODO.md`）

- [x] GitHub 2FA（本人已确认开启）
- [x] 一次性 PAT `pi-blog-once` 已吊销、文件已 trash
- [x] `minihub-pi` SSH key 已带口令；`minihub-vps-ops`（root@wg-vps 那把）已补口令并在 agent 中重新加载
- [ ] `lexigraph.de5.net` 若不再恢复：清掉 CF zone 的记录/zone，别指向已释放的机器
- ~~`_dmarc.de5.net`~~ **作废**：父域在服务商手里，我们只能管 `vasantlong.de5.net` 这个名字
- ~~DNSSEC~~ **作废**：父域不给我们放 DS，子域开 DNSSEC 无法形成信任链
- 共享父域带来的固有风险（记录在案，不可修）：同区其他用户的名字与本站在同一父域下，无法影响彼此的 cookie/声誉；本站不设 cookie、无表单，因此无跨子域数据暴露面
