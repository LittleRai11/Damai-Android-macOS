#!/usr/bin/env python3
# -*- coding: UTF-8 -*-

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mobile.preselected_controls import (
    DETAIL_CTA_IDS,
    describe_resolution,
    looks_like_sku_page,
    resolve_detail_cta,
    resolve_sku_confirm,
)


def _parse_screen(value):
    if not value:
        return None
    width, sep, height = value.lower().partition("x")
    if not sep:
        raise argparse.ArgumentTypeError("screen size must look like 1080x2400")
    try:
        return (int(width), int(height))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("screen size must be two integers") from exc


def _load_live(serial):
    try:
        import uiautomator2 as u2
    except ImportError as exc:
        raise SystemExit(
            "uiautomator2 is not installed. Run the probe inside the project "
            "virtual environment or pass --xml for an offline snapshot."
        ) from exc

    device = u2.connect(serial) if serial else u2.connect()
    hierarchy = device.dump_hierarchy()
    screen = None
    try:
        size = device.window_size()
        screen = (int(size[0]), int(size[1]))
    except Exception:
        pass
    return hierarchy, screen


def _load_xml(path):
    return Path(path).read_text(encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(
        description="Read-only preview of the Damai detail/SKU control targets."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--serial", help="ADB serial for a live, read-only dump")
    source.add_argument("--xml", help="saved UIAutomator hierarchy XML")
    parser.add_argument(
        "--screen",
        type=_parse_screen,
        help="override screen size, for example 1080x2400",
    )
    parser.add_argument(
        "--output-dir",
        help="also write hierarchy.xml and report.json to this directory",
    )
    args = parser.parse_args()

    if args.xml:
        hierarchy = _load_xml(args.xml)
    else:
        hierarchy, live_screen = _load_live(args.serial)
        if args.screen is None:
            args.screen = live_screen

    root = ET.fromstring(hierarchy)
    is_detail = any(
        node.get("resource-id", "") in DETAIL_CTA_IDS
        for node in root.iter("node")
    )
    page = "sku" if looks_like_sku_page(root) and not is_detail else "detail"
    resolution = (
        resolve_detail_cta(root, args.screen)
        if page == "detail"
        else resolve_sku_confirm(root, args.screen)
    )
    report = describe_resolution(page, resolution)
    report["screen"] = list(args.screen) if args.screen else None
    report["clicked"] = False
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)

    if args.output_dir:
        out = Path(args.output_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "hierarchy.xml").write_text(hierarchy, encoding="utf-8")
        (out / "report.json").write_text(text + "\n", encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
