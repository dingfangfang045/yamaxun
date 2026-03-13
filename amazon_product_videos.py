#!/usr/bin/env python3
"""Extract Amazon product video module details from a PDP URL or HTML file."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from html import unescape
from typing import Any, Iterable
from urllib.request import Request, urlopen


USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


@dataclass
class VideoRecord:
    asin: str
    video_title: str
    video_duration: str
    video_url: str
    creator: str
    creator_type: str
    creator_profile: str
    upload_time: str


def extract_asin(url: str, html: str) -> str:
    asin_match = re.search(r"/dp/([A-Z0-9]{10})", url)
    if asin_match:
        return asin_match.group(1)

    html_match = re.search(r'"asin"\s*:\s*"([A-Z0-9]{10})"', html, flags=re.I)
    if html_match:
        return html_match.group(1)

    return "UNKNOWN"


def fetch_html(url: str) -> str:
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"})
    with urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def parse_script_blocks(html: str) -> Iterable[str]:
    for match in re.finditer(r"<script[^>]*>(.*?)</script>", html, flags=re.S | re.I):
        body = match.group(1).strip()
        if body:
            yield unescape(body)


def collect_json_candidates(html: str) -> list[Any]:
    candidates: list[Any] = []

    for script in parse_script_blocks(html):
        for blob in _extract_balanced_json_blobs(script):
            if "video" not in blob.lower():
                continue
            try:
                candidates.append(json.loads(blob))
            except json.JSONDecodeError:
                continue

    return candidates


def _extract_balanced_json_blobs(text: str) -> Iterable[str]:
    starts = [m.start() for m in re.finditer(r"[\[{]", text)]
    for start in starts:
        open_ch = text[start]
        close_ch = "}" if open_ch == "{" else "]"
        depth = 0
        in_string = False
        escaped = False
        for idx in range(start, len(text)):
            ch = text[idx]
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_string = False
                continue

            if ch == '"':
                in_string = True
            elif ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1
                if depth == 0:
                    yield text[start : idx + 1]
                    break


def find_video_dicts(node: Any) -> Iterable[dict[str, Any]]:
    if isinstance(node, dict):
        keys = {k.lower() for k in node.keys()}
        if "video" in " ".join(keys) or node.get("@type") == "VideoObject":
            yield node
        for value in node.values():
            yield from find_video_dicts(value)
    elif isinstance(node, list):
        for item in node:
            yield from find_video_dicts(item)


def _pick_first(node: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in node and node[key] not in (None, ""):
            return node[key]
    return ""


def normalize_duration(raw: Any) -> str:
    if isinstance(raw, (int, float)):
        total = int(raw)
        m, s = divmod(total, 60)
        h, m = divmod(m, 60)
        return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
    return str(raw) if raw else ""


def normalize_record(video: dict[str, Any], asin: str) -> VideoRecord:
    creator = _pick_first(video, "creatorName", "contributor", "author")
    creator_type = _pick_first(video, "creatorType", "ownerType", "source")
    creator_profile = _pick_first(video, "creatorProfile", "creatorUrl", "profileUrl")

    creator_obj = video.get("creator")
    if isinstance(creator_obj, dict):
        creator = creator or _pick_first(creator_obj, "name")
        creator_type = creator_type or _pick_first(creator_obj, "@type", "type")
        creator_profile = creator_profile or _pick_first(creator_obj, "url", "profile")

    if isinstance(creator, dict):
        creator = _pick_first(creator, "name", "id")

    playback = video.get("playbackUrls")
    video_url = _pick_first(video, "videoUrl", "contentUrl", "url")
    if not video_url and isinstance(playback, list) and playback:
        first = playback[0]
        if isinstance(first, dict):
            video_url = _pick_first(first, "url", "href")
        elif isinstance(first, str):
            video_url = first

    duration = normalize_duration(_pick_first(video, "duration", "durationSeconds", "lengthSeconds"))
    upload_time = _pick_first(video, "uploadDate", "publishedDate", "createdDate")

    return VideoRecord(
        asin=asin,
        video_title=str(_pick_first(video, "videoTitle", "title", "name")),
        video_duration=duration,
        video_url=str(video_url),
        creator=str(creator),
        creator_type=str(creator_type),
        creator_profile=str(creator_profile),
        upload_time=str(upload_time),
    )


def extract_product_videos(html: str, product_url: str) -> list[VideoRecord]:
    asin = extract_asin(product_url, html)
    dedupe: set[tuple[str, str]] = set()
    records: list[VideoRecord] = []

    for obj in collect_json_candidates(html):
        for video_dict in find_video_dicts(obj):
            record = normalize_record(video_dict, asin)
            if not any([record.video_title, record.video_url, record.upload_time]):
                continue
            key = (record.video_title, record.video_url)
            if key in dedupe:
                continue
            dedupe.add(key)
            records.append(record)

    return records


def to_markdown_table(records: list[VideoRecord]) -> str:
    headers = [
        "产品ASIN",
        "视频标题",
        "视频时长",
        "视频链接",
        "创建者",
        "创建者类型",
        "创建者主页",
        "上传时间",
    ]

    lines = [" | ".join(headers), " | ".join(["---"] * len(headers))]
    for r in records:
        lines.append(
            " | ".join(
                [
                    r.asin,
                    r.video_title,
                    r.video_duration,
                    r.video_url,
                    r.creator,
                    r.creator_type,
                    r.creator_profile,
                    r.upload_time,
                ]
            )
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="提取 Amazon Product Video 模块信息")
    parser.add_argument("url", help="亚马逊产品 URL")
    parser.add_argument("--html", help="从本地 HTML 文件读取，而不是请求页面")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    args = parser.parse_args()

    html = open(args.html, "r", encoding="utf-8").read() if args.html else fetch_html(args.url)
    rows = extract_product_videos(html, args.url)

    if args.json:
        print(json.dumps([asdict(r) for r in rows], ensure_ascii=False, indent=2))
    else:
        print(to_markdown_table(rows))


if __name__ == "__main__":
    main()
