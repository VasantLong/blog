#!/usr/bin/env python3
"""check-attachments.py — 校验从其他 GitHub 仓复制进本仓的文章附件。

默认离线：清单里的每个本地文件存在且 sha256 与登记值一致。
加 --upstream：再请求 GitHub raw 的 sourceRef 分支，确认源文件没有更新
（源变而本地未跟 = 信息漂移，失败并提示重新复制和更新清单）。
"""
import argparse
import hashlib
import json
import pathlib
import sys
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = ROOT / "test" / "attachment-sources.json"
REQUIRED = ("sourceRepo", "sourcePath", "sourceRef", "sourceCommit", "sha256")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def upstream_url(entry):
    path = urllib.parse.quote(entry["sourcePath"], safe="/")
    ref = urllib.parse.quote(entry["sourceRef"], safe="")
    return "https://raw.githubusercontent.com/%s/%s/%s" % (entry["sourceRepo"], ref, path)


def main():
    parser = argparse.ArgumentParser(description="校验文章附件来源哈希")
    parser.add_argument("--manifest", type=pathlib.Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--upstream", action="store_true", help="同时核对 GitHub 源仓分支内容")
    args = parser.parse_args()

    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print("附件清单不可读: %s: %s" % (args.manifest, exc))
        return 1
    if not isinstance(manifest, dict):
        print("附件清单必须是 {本地路径: 元数据} 对象")
        return 1

    problems = []
    checked = 0
    for rel_path, entry in sorted(manifest.items()):
        if not isinstance(entry, dict):
            problems.append("%s: 条目必须是对象" % rel_path)
            continue
        missing = [key for key in REQUIRED if not entry.get(key)]
        if missing:
            problems.append("%s: 缺少字段 %s" % (rel_path, ", ".join(missing)))
            continue
        local = ROOT / rel_path
        if not local.is_file():
            problems.append("%s: 本地文件不存在" % rel_path)
            continue
        actual = sha256_file(local)
        if actual != entry["sha256"]:
            problems.append(
                "%s: 本地 sha256 与登记不符（登记 %s，实际 %s）"
                % (rel_path, entry["sha256"], actual)
            )
            continue
        if args.upstream:
            url = upstream_url(entry)
            request = urllib.request.Request(
                url, headers={"User-Agent": "vasantlong-blog-attachment-check"}
            )
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    remote = hashlib.sha256(response.read()).hexdigest()
            except Exception as exc:  # 网络错误、404 等都算校验失败，不静默放过
                problems.append("%s: 无法拉取上游 %s: %s" % (rel_path, url, exc))
                continue
            if remote != actual:
                problems.append(
                    "%s: 上游已漂移 %s（本地 %s，上游 %s）；重新复制并更新 manifest 的 sha256/sourceCommit"
                    % (rel_path, url, actual, remote)
                )
                continue
        checked += 1

    if problems:
        print("\n".join(problems))
        return 1
    suffix = "本地 sha256 + 上游 sourceRef" if args.upstream else "本地 sha256"
    print("%d 个文章附件校验通过（%s）" % (checked, suffix))
    return 0


if __name__ == "__main__":
    sys.exit(main())
