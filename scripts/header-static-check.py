#!/usr/bin/env python3
# header-static-check.py — 固定顶栏的静态断言：只看构建产物，不碰浏览器。

"""断言产物里的占位块与跳过链接落点跟断点清单一致。

期望值只有一个来源：test/layout-breaks.json。这个脚本不写字面量像素值——它读清单，
按清单里的条高推出窄屏档、宽屏档和分界宽度，再断言产物里的规则正好是那几个数。

为什么它值得单独存在：浏览器探针（scripts/measure-layout.sh）只在你跑它的时候才说话，
而静态断言在 CI 里每次构建都跑。漏改样式、漏改清单，两边各红一次——探针红的是
「渲染出来的数不对」，这里红的是「产物里的规则不含清单要的数」，两条防线各管一段。

用法：
  python3 scripts/header-static-check.py --check spacer [--artifact-dir public] [--spec test/layout-breaks.json]
  python3 scripts/header-static-check.py --check skip-link ...
退出码：0 通过 / 1 不通过（含清单自相矛盾这类输入错误）
"""
import argparse
import json
import os
import re
import sys


def fail(message):
    print(message)
    raise SystemExit(1)


def load_breaks(path):
    """读清单，推出窄屏档 / 宽屏档 / 分界宽度。"""
    if not os.path.exists(path):
        fail("找不到断点清单 %s（期望值只从这份清单来）" % path)
    with open(path, encoding="utf-8") as fh:
        spec = json.load(fh)
    breaks = spec.get("breaks") or []
    if not breaks:
        fail("断点清单 %s 里没有 breaks" % path)
    for entry in breaks:
        if not str(entry.get("note") or "").strip():
            fail("断点清单里 %spx 的条目没有 note：清单要能自己解释每个数字的来历"
                 % int(entry["width"]))
    narrow = float(breaks[0]["barHeight"])
    split_at = None
    for entry in breaks:
        if float(entry["barHeight"]) != narrow:
            split_at = int(entry["width"])
            break
    if split_at is None:
        fail("断点清单里所有条高都一样，静态断言无法推出两档断点")
    wide = float(next(e["barHeight"] for e in breaks if int(e["width"]) == split_at))
    # 两档规则要在全部断点上成立，否则一条 min-height 规则无法满足清单本身。
    for entry in breaks:
        width = int(entry["width"])
        want = narrow if width < split_at else wide
        if float(entry["barHeight"]) != want:
            fail("断点清单自相矛盾：%dpx 的条高是 %s，但按两档规则应为 %s"
                 % (width, entry["barHeight"], want))
    return spec, narrow, wide, split_at


def px(value):
    return ("%g" % value) + "px"


def style_text(html):
    """产物里的内联 <style> 内容，压平空白（minify 会去掉空格）。"""
    blocks = re.findall(r"<style\b[^>]*>(.*?)</style>", html, re.S)
    return re.sub(r"\s+", "", "\n".join(blocks))


def media_body(css, query):
    """取 @media <query> { ... } 的正文，按大括号配平。"""
    match = re.search(r"@media" + re.escape(query) + r"\{", css)
    if not match:
        return None
    depth, index = 1, match.end()
    while index < len(css) and depth:
        depth += {"{": 1, "}": -1}.get(css[index], 0)
        index += 1
    return css[match.end():index - 1]


def rules(css, selector):
    """某选择器的规则正文（可能多条）。"""
    return re.findall(re.escape(selector) + r"\{([^{}]*)\}", css)


def require(body, needle, message):
    if not any(needle in chunk for chunk in body):
        fail(message)


def check_spacer(html, narrow, wide, split_at, spec_path):
    css = style_text(html)
    if not re.search(r"class=(?:\"site-header-spacer\"|'site-header-spacer'|site-header-spacer)", html):
        fail("顶栏占位块不是站点 override 的版本（主题的死白占位块还在）")
    plain = rules(css, "header>.site-header-spacer")
    if not plain:
        fail("产物里没有 header>.site-header-spacer 规则（占位块没被压到条高）")
    require(plain, "min-height:" + px(narrow),
            "占位块没有压到窄屏条高 %s（清单 %s 里 <%dpx 的断点都是这个值）"
            % (px(narrow), spec_path, split_at))
    body = media_body(css, "(min-width:%dpx)" % split_at)
    if body is None:
        fail("产物里没有 @media (min-width:%dpx) 断点，宽屏档的占位高度无处生效" % split_at)
    require(rules(body, "header>.site-header-spacer"), "min-height:" + px(wide),
            "宽屏档占位块不是 %s（清单里 %dpx 起的断点都是这个值）" % (px(wide), split_at))
    print("顶栏占位块按断点压缩（<%dpx → %s / ≥%dpx → %s，取自 %s）"
          % (split_at, px(narrow), split_at, px(wide), spec_path))


def check_skip_link(html, narrow, wide, split_at, spec_path):
    css = style_text(html)
    plain = rules(css, "#the-top") + rules(css, "#main-content")
    if not plain:
        fail("产物里没有 #the-top / #main-content 的站点 override 规则")
    require(plain, "z-index:110", "跳过链接容器没有抬到 110（聚焦滑入会被固定条压住）")
    require(plain, "scroll-margin-top:" + px(narrow),
            "正文落点不是窄屏条高 %s（主题给流动顶栏留的负偏移还在）" % px(narrow))
    body = media_body(css, "(min-width:%dpx)" % split_at)
    if body is None:
        fail("产物里没有 @media (min-width:%dpx) 断点，宽屏档的落点无处生效" % split_at)
    require(rules(body, "#main-content"), "scroll-margin-top:" + px(wide),
            "宽屏档正文落点不是 %s（清单里 %dpx 起的断点都是这个值）" % (px(wide), split_at))
    print("跳过链接修正在位（容器层级 110 + 正文落点 %s / %s，取自 %s）"
          % (px(narrow), px(wide), spec_path))


CHECKS = {"spacer": check_spacer, "skip-link": check_skip_link}


def main(argv):
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--check", choices=sorted(CHECKS), required=True)
    parser.add_argument("--artifact-dir", default="public")
    parser.add_argument("--spec", default="test/layout-breaks.json")
    args = parser.parse_args(argv)

    spec, narrow, wide, split_at = load_breaks(args.spec)
    page = spec.get("site", {}).get("path", "index.html")
    artifact = os.path.join(args.artifact_dir, page)
    if not os.path.exists(artifact):
        fail("找不到构建产物 %s（先跑 hugo）" % artifact)
    with open(artifact, encoding="utf-8") as fh:
        html = fh.read()
    CHECKS[args.check](html, narrow, wide, split_at, args.spec)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
