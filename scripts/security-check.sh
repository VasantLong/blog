#!/usr/bin/env bash
# 站点安全/可用性不变量自检。本地: bash scripts/security-check.sh（需先 hugo --minify 构建出 public/）
# 依赖: curl, openssl；dig 可选。外部网络抖动时有重试，不会因一次超时误报。
set -uo pipefail

HOST="vasantlong.de5.net"
EXPECT_A="185.199.108.153 185.199.109.153 185.199.110.153 185.199.111.153"
FAILS=0
fail() { printf 'FAIL  %s\n' "$*"; FAILS=$((FAILS + 1)); }
ok()   { printf 'ok    %s\n' "$*"; }
warn() { printf 'warn  %s\n' "$*"; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# 带重试的 HTTP 请求：echo 状态码；失败最终给 000
fetch() { # fetch <url> [outfile]
  local url=$1 out=${2:-/dev/null} code="" t
  for t in 1 2 3; do
    code=$(curl -sS -o "$out" -w '%{http_code}' --max-time 25 "$url" 2>/dev/null) || true
    if [ -n "$code" ] && [ "$code" != "000" ]; then printf '%s' "$code"; return 0; fi
    sleep 2
  done
  printf '000'
}

# ---------- 1. 线上可用性 ----------
code=$(fetch "https://$HOST/" "$TMP/idx.html")
[ "$code" = "200" ] && ok "https 首页 200" || fail "https 首页返回 $code"
grep -q '<title>Vasant Long</title>' "$TMP/idx.html" 2>/dev/null && ok "首页标题正确" || fail "首页标题缺失/不符"

# ---------- 2. HTTPS 强制 ----------
red=""
for t in 1 2 3; do
  red=$(curl -sS -o /dev/null -w '%{http_code} %{redirect_url}' --max-time 25 "http://$HOST/" 2>/dev/null) || true
  case "$red" in 30*"https://$HOST/"*) break ;; esac
  sleep 2
done
case "$red" in
  30*"https://$HOST/"*) ok "http → https 跳转 (${red%% *})" ;;
  *) fail "http 未正确跳转: ${red:-无响应}" ;;
esac

# ---------- 3. 证书 ----------
cert=$(echo | timeout 20 openssl s_client -connect "$HOST:443" -servername "$HOST" 2>/dev/null)
subj=$(printf '%s' "$cert" | openssl x509 -noout -subject 2>/dev/null)
end=$(printf '%s' "$cert" | openssl x509 -noout -enddate 2>/dev/null | cut -d= -f2)
subj_norm=$(printf '%s' "$subj" | tr -d '[:space:]') # openssl 3.x: "CN = host"；1.x: "CN=host"
case "$subj_norm" in
  *"CN=$HOST"*) ok "证书 CN = $HOST" ;;
  *) fail "证书主题不符: ${subj:-取不到}" ;;
esac
if [ -n "$end" ]; then
  days=$(( ( $(date -d "$end" +%s) - $(date +%s) ) / 86400 ))
  [ "$days" -gt 14 ] && ok "证书剩余 ${days} 天" || fail "证书仅剩 ${days} 天（<14，需处理）"
else
  fail "取不到证书到期时间"
fi

# ---------- 4. DNS ----------
if command -v dig >/dev/null 2>&1; then
  got=$(dig +short "$HOST" A 2>/dev/null | sort | tr '\n' ' ' | sed 's/ *$//')
  want=$(printf '%s\n' $EXPECT_A | sort | tr '\n' ' ' | sed 's/ *$//')
  [ "$got" = "$want" ] && ok "A 记录 = 4 个 Pages IP" || fail "A 记录异常: [$got] 期望 [$want]"
  cn=$(dig +short "$HOST" CNAME 2>/dev/null)
  [ -z "$cn" ] && ok "无 CNAME（直连 A，少一跳解析）" || warn "存在 CNAME: $cn"
  ns=$(dig +short "$HOST" NS 2>/dev/null | tr '\n' ' ' | sed 's/ *$//')
  [ -n "$ns" ] && ok "子域 NS 委派: $ns" || warn "未检测到 NS 委派（应指向 CF）"
else
  warn "未安装 dig，跳过 DNS 检查"
fi

# ---------- 5. 构建产物 ----------
if [ -d public ]; then
  if [ -f public/CNAME ] && [ "$(tr -d '[:space:]' < public/CNAME)" = "$HOST" ]; then
    ok "public/CNAME 正确"
  else
    fail "public/CNAME 缺失或内容不符"
  fi
  [ -f public/404.html ] && ok "404.html 存在" || fail "缺少 404.html"
  # 评论区（giscus）：唯一的第三方运行时例外，放行方式是「等值」而不是「≤1」——
  # 产物里出现第二条外部脚本、或出现在非文章页，都必须判红（例外不许悄悄长大）。
  # 判据只看产物：每条文章页恰好一条 giscus 客户端脚本且属性与站点参数一致，其余页面 0 条。
  ext_out=$(python3 - "$HOST" <<'PY'
import glob
import re
import sys
import tomllib

host = sys.argv[1]
base = "https://" + host
allowed = "https://giscus.app/client.js"

with open("config/_default/params.toml", "rb") as fh:
    giscus = tomllib.load(fh).get("giscus") or {}

# 产物属性必须与站点参数逐项相等（模板不许另写一份参数）。
identity = {
    "data-repo": giscus.get("repo", ""),
    "data-repo-id": giscus.get("repoId", ""),
    "data-category": giscus.get("category", ""),
    "data-category-id": giscus.get("categoryId", ""),
    "data-mapping": giscus.get("mapping", ""),
    "data-strict": str(giscus.get("strict", "")).lower(),
}
# 决策本身也要判，且与站点参数分开：映射必须 pathname、必须严格匹配、必须懒加载。
policy = {"data-mapping": "pathname", "data-strict": "1", "data-loading": "lazy"}

problems = []
blank = [key for key, value in identity.items() if not value]
if blank:
    problems.append("站点参数 [params.giscus] 缺项或为空: " + ", ".join(blank))


# Hugo 的 minify 会把「简单值」属性的引号去掉（src=https://… / data-strict=1），
# 所以属性必须按「带引号或不带引号」两种形态解析，不能写死 src="…"。
ATTR_RE = re.compile(r"""([a-zA-Z][\w-]*)=(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")


def attrs(tag):
    out = {}
    for match in ATTR_RE.finditer(tag):
        value = next(group for group in match.group(2, 3, 4) if group is not None)
        out[match.group(1).lower()] = value
    return out


def externals(text):
    urls = []
    for tag in re.findall(r"<script\b[^>]*>", text):
        src = attrs(tag).get("src", "")
        if src.startswith(("http://", "https://")):
            urls.append(src)
    for tag in re.findall(r"<link\b[^>]*>", text):
        parsed = attrs(tag)
        if parsed.get("rel") == "stylesheet" and parsed.get("href", "").startswith(("http://", "https://")):
            urls.append(parsed["href"])
    return urls


def giscus_tags(text):
    return [tag for tag in re.findall(r"<script\b[^>]*>", text) if attrs(tag).get("src") == allowed]


article_re = re.compile(r"public/posts/.+/index\.html$")
articles = 0
for path in sorted(glob.glob("public/**/*.html", recursive=True)):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    tags = giscus_tags(text)
    if article_re.search(path) and "/page/" not in path:
        articles += 1
        if len(tags) != 1:
            problems.append(f"{path}: 文章页应有且仅有 1 条 giscus 脚本，实际 {len(tags)} 条")
        else:
            parsed = attrs(tags[0])
            for key, value in identity.items():
                got = parsed.get(key)
                if value and got != value:
                    problems.append(f"{path}: {key} 期望 {value!r}，产物为 {got!r}（参数只在站点配置里写一次）")
            for key, value in policy.items():
                got = parsed.get(key)
                if got != value:
                    problems.append(f"{path}: {key} 必须是 {value}（决策写死），产物为 {got!r}")
    elif tags:
        problems.append(f"{path}: 非文章页出现 {len(tags)} 条 giscus 脚本")
    for url in externals(text):
        if not url.startswith(base) and url != allowed:
            problems.append(f"{path}: 未放行的第三方运行时资源 {url}")

if articles == 0:
    problems.append("public/posts/ 下没有找到文章页产物")

if problems:
    print("\n".join(problems[:8]))
    print("唯一放行的第三方脚本: " + allowed)
    sys.exit(1)
print(f"外部脚本只放行 1 条 giscus 客户端脚本（{articles} 个文章页），其余页面 0 条")
PY
)
  if [ $? -eq 0 ]; then ok "$ext_out"; else fail "$ext_out"; fi
  integ=$(grep -o 'integrity=' public/index.html 2>/dev/null | wc -l | tr -d ' ')
  [ "${integ:-0}" -ge 1 ] && ok "关键资源带 SRI integrity ($integ 处)" || warn "首页无 integrity 属性"
  # 界面语言层（UI i18n）：字典、切换脚本、<html data-ui-lang> 引导都必须进产物
  if grep -q '__UI_I18N__' public/index.html 2>/dev/null && grep -q 'data-ui-lang' public/index.html 2>/dev/null; then
    ok "界面语言层已注入（字典 + 切换脚本 + 引导）"
  else
    fail "界面语言层缺失：查 layouts/partials/extend-head.html 与 extend-footer.html"
  fi
  if grep -qE 'data-ui-lang-btn="?en' public/index.html 2>/dev/null; then
    ok "顶栏含中/EN 切换器"
  else
    fail "顶栏缺少中/EN 切换器"
  fi
  # 首页站点统计（layouts/shortcodes/site-stats.html）：三条断言只看产物——
  # ① 统计区块在，且四项指标的中英两段都在（缺一段时另一种界面语言下整块空白）；
  # ② 产物里声称的文章数等于 posts 下真实文章页数（排除分页页），数字不许与内容脱钩；
  # ③ 锚点日期字面量仍挂在统计区块的属性上（只查裸日期会被最近文章列表误放行）。
  stats_i18n=$(python3 - <<'PY'
import re
import sys

html = open("public/index.html", encoding="utf-8").read()
block_re = re.search(r"<div\b[^>]*\bdata-site-stats\b[^>]*>(.*?)</div>", html, re.S)
if not block_re:
    print("首页缺少站点统计区块（data-site-stats）")
    sys.exit(1)
block = block_re.group(1)
zh_at = block.find("data-ui-zh")
en_at = block.find("data-ui-en")
if zh_at < 0 or en_at < 0 or en_at < zh_at:
    print("首页站点统计缺 data-ui-zh / data-ui-en 双语段")
    sys.exit(1)
for label, part in (("中文", block[zh_at:en_at]), ("英文", block[en_at:])):
    for metric in ("posts", "words", "last", "age"):
        if not re.search(rf"""data-site-stat=(?:"{metric}"|'{metric}'|{metric})""", part):
            print(f"首页站点统计{label}段缺 {metric} 数字节点")
            sys.exit(1)
print("首页站点统计四项中英两段齐全")
PY
)
  if [ $? -eq 0 ]; then ok "$stats_i18n"; else fail "$stats_i18n"; fi
  stats_count=$(python3 - <<'PY'
import glob
import re
import sys

article_re = re.compile(r"public/posts/.+/index\.html$")
actual = 0
for path in glob.glob("public/**/*.html", recursive=True):
    if article_re.search(path) and "/page/" not in path:
        actual += 1
html = open("public/index.html", encoding="utf-8").read()
claimed = [int(value) for value in re.findall(
    r"""data-site-stat=(?:"posts"|'posts'|posts)[^>]*>\s*([0-9]+)""", html)]
if not claimed:
    print("首页站点统计没有可读的文章数")
    sys.exit(1)
if any(value != actual for value in claimed):
    print(f"首页声称文章数 {claimed} 与实际文章页数 {actual} 不一致")
    sys.exit(1)
print(f"首页文章数 {actual} 与实际文章页数一致")
PY
)
  if [ $? -eq 0 ]; then ok "$stats_count"; else fail "$stats_count"; fi
  stats_anchor=$(python3 - <<'PY'
import re
import sys
import tomllib

with open("config/_default/params.toml", "rb") as fh:
    anchor = (((tomllib.load(fh).get("siteStats") or {}).get("anchorDate")) or "").strip()
if not anchor:
    print("站点统计锚点未在 config/_default/params.toml 的 [siteStats] 声明")
    sys.exit(1)
escaped = re.escape(anchor)
pattern = rf"""data-site-stats-anchor=(?:"{escaped}"|'{escaped}'|{escaped})"""
if not re.search(pattern, open("public/index.html", encoding="utf-8").read()):
    print(f"首页站点统计区块缺少锚点属性 data-site-stats-anchor={anchor}（脚本会从错误起点重算天数）")
    sys.exit(1)
print(f"首页站点统计锚点 {anchor} 在位")
PY
)
  if [ $? -eq 0 ]; then ok "$stats_anchor"; else fail "$stats_anchor"; fi
  # 固定顶栏（layouts/partials/extend-head.html 覆盖主题占位块与跳过链接）：只看产物——
  # ① 顶栏条带固定定位、贴顶、全宽、与正文同色背景、层级 100（主题固定变体的可见特征）；
  # ② 占位块按断点压到真实条高（<1024 为 65px，≥1024 为 57px，均含 1px 分界线），不再留 148px 死白；
  # ③ 跳过链接两处修正：容器层级抬到 110、正文落点改成条高（覆盖主题为流动顶栏留的 -125px）。
  fixed_header=$(python3 - <<'PY'
import re
import sys

html = open("public/index.html", encoding="utf-8").read()
header = re.search(r"<header\b[^>]*>(.*?)</header>", html, re.S)
if not header:
    print("首页缺少 <header>（顶栏不在产物里）")
    sys.exit(1)
strip = None
for tag in re.findall(r"<div\b[^>]*>", header.group(1)):
    classes = re.search(r"""class=(?:"([^"]*)"|'([^']*)')""", tag)
    tokens = (classes.group(1) or classes.group(2)).split() if classes else []
    if "fixed" in tokens:
        strip = tokens
        break
if strip is None:
    print("顶栏不是固定顶栏（没有 fixed 定位的条带）")
    sys.exit(1)
missing = [token for token in ("fixed", "top-0", "inset-x-0", "bg-neutral", "z-100") if token not in strip]
if missing:
    print("固定顶栏条带缺特征: " + ", ".join(missing))
    sys.exit(1)
print("固定顶栏条带在位（fixed + top-0 + inset-x-0 + bg-neutral + z-100）")
PY
)
  if [ $? -eq 0 ]; then ok "$fixed_header"; else fail "$fixed_header"; fi
  header_spacing=$(python3 - <<'PY'
import re
import sys

html = open("public/index.html", encoding="utf-8").read()
def media_bodies(css, want):
    """取 @media 块正文（块内可能有嵌套规则，按大括号配平截取）。"""
    found = []
    for match in re.finditer(r"@media\(([^)]*)\)\{", css):
        if want not in match.group(1):
            continue
        depth, index = 1, match.end()
        while index < len(css) and depth:
            depth += {"{": 1, "}": -1}.get(css[index], 0)
            index += 1
        found.append(css[match.end():index - 1])
    return found
if not re.search(r"""class=(?:"site-header-spacer"|'site-header-spacer'|site-header-spacer)""", html):
    print("顶栏占位块不是站点 override 的版本（主题的 148px 死白仍在）")
    sys.exit(1)
# 内联样式会被 minify，先压平空白再找规则；媒体查询用 media_bodies 按大括号配平取正文。
flat = re.sub(r"\s+", "", "\n".join(re.findall(r"<style\b[^>]*>(.*?)</style>", html, re.S)))
spacer = re.compile(r"header>\.site-header-spacer\{([^{}]*)\}")
plain = spacer.findall(flat)
wide = media_bodies(flat, "min-width:1024px")
if not any("min-height:65px" in body for body in plain):
    print("占位块没有压到窄屏条高（64px 条体 + 1px 分界线，顶部仍会留大片死白）")
    sys.exit(1)
if not any("min-height:57px" in body for body in wide):
    print("占位块没有在 ≥1024px 断点压到 56px 条体 + 1px 分界线")
    sys.exit(1)
print("顶栏占位块按断点压缩（<1024 65px / ≥1024 57px，均为条体 + 分界线）")
PY
)
  if [ $? -eq 0 ]; then ok "$header_spacing"; else fail "$header_spacing"; fi
  skip_link=$(python3 - <<'PY'
import re
import sys

html = open("public/index.html", encoding="utf-8").read()
def media_bodies(css, want):
    """取 @media 块正文（块内可能有嵌套规则，按大括号配平截取）。"""
    found = []
    for match in re.finditer(r"@media\(([^)]*)\)\{", css):
        if want not in match.group(1):
            continue
        depth, index = 1, match.end()
        while index < len(css) and depth:
            depth += {"{": 1, "}": -1}.get(css[index], 0)
            index += 1
        found.append(css[match.end():index - 1])
    return found
flat = re.sub(r"\s+", "", "\n".join(re.findall(r"<style\b[^>]*>(.*?)</style>", html, re.S)))
plain = re.findall(r"#the-top\{([^{}]*)\}", flat) + re.findall(r"#main-content\{([^{}]*)\}", flat)
wide = media_bodies(flat, "min-width:1024px")
if not any("z-index:110" in body for body in plain):
    print("跳过链接容器没有抬层级（聚焦滑入会被固定条压住）")
    sys.exit(1)
if not any("scroll-margin-top:65px" in body for body in plain):
    print("正文落点没有改成窄屏条高 65px（主题的 -125px 仍生效）")
    sys.exit(1)
if not any("scroll-margin-top:57px" in body for body in wide):
    print("正文落点没有在 ≥1024px 断点改成 57px")
    sys.exit(1)
print("跳过链接修正在位（容器层级 110 + 正文落点 65/57px）")
PY
)
  if [ $? -eq 0 ]; then ok "$skip_link"; else fail "$skip_link"; fi
  # content/ 里的 md 不是 Go 模板：写进去的 {{/* ... */}} 会原样渲染到页面上
  if grep -rq '{{/\*' public --include='*.html' 2>/dev/null; then
    fail "产物里有未执行的模板注释 {{/* … */}}（内容文件里不能写 Go 模板注释）"
  else
    ok "产物里无残留模板注释"
  fi
  # 关于页正文是双语唯一例外：两段缺一段，另一种界面语言下正文就整块空白
  if [ -f public/about/index.html ] && grep -q 'data-ui-zh' public/about/index.html 2>/dev/null && grep -q 'data-ui-en' public/about/index.html 2>/dev/null; then
    ok "关于页中英两段齐全"
  else
    fail "关于页缺 data-ui-zh / data-ui-en 双语段"
  fi
  # 关于页大标题也要随界面语言走（layouts/about/single.html + frontmatter titleEn）。
  # minify 保留模板里的换行，<h1> 与内部 span 可能不在同一行 → 用 python3 取 h1 整块再判（grep 单行窗口会误报）。
  if python3 -c 'import re,sys
h = open("public/about/index.html", encoding="utf-8").read()
m = re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S)
sys.exit(0 if m and "data-ui-zh" in m.group(1) and "data-ui-en" in m.group(1) else 1)' 2>/dev/null; then
    ok "关于页标题中英可切换"
  else
    fail "关于页 h1 缺 data-ui-zh / data-ui-en（英文界面下大标题仍是中文）"
  fi
  # 字典是生成物：主题 i18n 表变了而字典没重生成 → 英文界面漏译
  if python3 -c 'import yaml' 2>/dev/null; then
    if python3 scripts/gen-ui-dict.py --check >/dev/null 2>&1; then
      ok "界面字典与主题 i18n 表一致"
    else
      fail "界面字典漂移：跑 python3 scripts/gen-ui-dict.py 重新生成"
    fi
  else
    warn "未安装 PyYAML，跳过界面字典漂移检查（本地务必跑 gen-ui-dict.py --check）"
  fi
else
  fail "public/ 不存在（先 hugo --minify 构建）"
fi

# ---------- 6. 结构提醒 ----------
warn "GitHub Pages 不支持自定义响应头 → 无 HSTS/CSP/XCTO/Referrer-Policy（结构限制，非本检查可修）"

if [ "$FAILS" -gt 0 ]; then
  printf '\n== %d 项失败 ==\n' "$FAILS"
  exit 1
fi
printf '\n== 全部通过 ==\n'
