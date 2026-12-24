# -*- coding: UTF-8 -*-

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import List, Optional, Tuple

Bounds = Tuple[int, int, int, int]
Point = Tuple[int, int]


DETAIL_CTA_IDS = frozenset(
    {
        "cn.damai:id/trade_project_detail_purchase_status_bar_container_fl",
        "trade_project_detail_purchase_status_bar_container_fl",
    }
)
DETAIL_BUTTON_IDS = frozenset(
    {"cn.damai:id/btn_buy_view", "btn_buy_view"}
)
SKU_CONFIRM_IDS = frozenset({"cn.damai:id/btn_buy_view", "btn_buy_view"})
SKU_MARKER_IDS = frozenset(
    {
        "cn.damai:id/layout_sku",
        "cn.damai:id/project_detail_perform_price_flowlayout",
        "cn.damai:id/id_sku_bottom_bar_container",
    }
)
COUNTDOWN_IDS = frozenset(
    {
        "cn.damai:id/id_project_count_down_layout",
        "cn.damai:id/id_project_count_sell_time",
        "cn.damai:id/project_item_bottom_time_stagory",
        "cn.damai:id/id_project_count_down_remind_layout",
    }
)

DETAIL_SAFE_LABELS = frozenset(
    {
        "立即购买",
        "立即购票",
        "立即抢票",
        "立即预订",
        "立即预定",
        "选座购买",
        "booknow",
    }
)
SKU_SAFE_LABELS = frozenset(
    {
        "确定",
        "立即购买",
        "立即购票",
        "立即抢票",
        "立即预订",
        "立即预定",
        "提交订单",
        "确认购买",
        "booknow",
    }
)
BLOCKED_LABELS = (
    "预约抢票",
    "已预约",
    "预约",
    "预售",
    "即将开抢",
    "待开售",
    "未开售",
    "暂不可售",
    "暂未开售",
    "已售罄",
    "售罄",
    "无票",
    "缺货",
)

_BOUNDS_RE = re.compile(r"^\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]$")
_SPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class ControlResolution:

    ready: bool
    reason: str
    point: Optional[Point] = None
    bounds: Optional[Bounds] = None
    source: str = ""
    label: str = ""

    @property
    def status(self) -> str:
        return "ready" if self.ready else self.reason


def _parse_bounds(value: Optional[str]) -> Optional[Bounds]:
    match = _BOUNDS_RE.match(value or "")
    if not match:
        return None
    left, top, right, bottom = (int(part) for part in match.groups())
    if right <= left or bottom <= top:
        return None
    return (left, top, right, bottom)


def _screen_dimensions(
    root: ET.Element, screen_size: Optional[Tuple[int, int]]
) -> Tuple[int, int]:
    if screen_size:
        width, height = int(screen_size[0]), int(screen_size[1])
        if width > 0 and height > 0:
            return width, height
    points = [
        bounds
        for bounds in (_parse_bounds(node.get("bounds")) for node in root.iter("node"))
        if bounds is not None
    ]
    if not points:
        return (0, 0)
    return (max(b[2] for b in points), max(b[3] for b in points))


def _visible_bounds(
    node: ET.Element, width: int, height: int, require_complete: bool = True
) -> Optional[Bounds]:
    bounds = _parse_bounds(node.get("bounds"))
    if bounds is None or width <= 0 or height <= 0:
        return None
    left, top, right, bottom = bounds
    if require_complete:
        if left < 0 or top < 0 or right > width or bottom > height:
            return None
    return bounds


def _compact(value: Optional[str]) -> str:
    return _SPACE_RE.sub("", value or "").casefold()


def _label(node: ET.Element) -> str:
    return _compact(" ".join((node.get("text", ""), node.get("content-desc", ""))))


def _center(bounds: Bounds) -> Point:
    left, top, right, bottom = bounds
    return ((left + right) // 2, (top + bottom) // 2)


def _bar_point(bounds: Bounds) -> Point:
    left, top, right, bottom = bounds
    return (left + (right - left) * 3 // 4, (top + bottom) // 2)


def _inside(point: Point, width: int, height: int) -> bool:
    return 0 <= point[0] < width and 0 <= point[1] < height


def _label_resolution(
    node: ET.Element,
    bounds: Bounds,
    width: int,
    height: int,
    *,
    safe_labels: frozenset,
    source: str,
    point: Optional[Point] = None,
) -> ControlResolution:
    text = _label(node)
    candidate = point or _center(bounds)
    if not _inside(candidate, width, height):
        return ControlResolution(
            False, "point_outside_screen", None, bounds, source, text
        )
    if any(term in text for term in BLOCKED_LABELS):
        return ControlResolution(
            False, "not_on_sale", candidate, bounds, source, text
        )
    if text in safe_labels:
        return ControlResolution(True, "ready", candidate, bounds, source, text)
    if text:
        return ControlResolution(False, "unexpected_label", None, bounds, source, text)
    return ControlResolution(True, "ready", candidate, bounds, source, text)


def resolve_detail_cta(
    root: ET.Element,
    screen_size: Optional[Tuple[int, int]] = None,
) -> ControlResolution:
    width, height = _screen_dimensions(root, screen_size)
    nodes = list(root.iter("node"))
    visible: List[Tuple[ET.Element, Bounds]] = []
    for node in nodes:
        bounds = _visible_bounds(node, width, height)
        if bounds is not None:
            visible.append((node, bounds))

    for node, bounds in visible:
        if node.get("resource-id", "") in DETAIL_BUTTON_IDS:
            return _label_resolution(
                node,
                bounds,
                width,
                height,
                safe_labels=DETAIL_SAFE_LABELS,
                source="detail_btn_buy_view",
            )

    bar_node = None
    bar_bounds = None
    for node, bounds in visible:
        if node.get("resource-id", "") in DETAIL_CTA_IDS:
            bar_node, bar_bounds = node, bounds
            break

    has_countdown = any(
        node.get("resource-id", "") in COUNTDOWN_IDS for node, _ in visible
    )

    if bar_node is not None and bar_bounds is not None:
        descendants = list(bar_node.iter("node"))[1:]
        safe: List[Tuple[ET.Element, Bounds]] = []
        blocked = False
        has_label = False
        for node in descendants:
            bounds = _visible_bounds(node, width, height)
            if bounds is None:
                continue
            label = _label(node)
            if not label:
                continue
            has_label = True
            if any(term in label for term in BLOCKED_LABELS):
                blocked = True
            if label in DETAIL_SAFE_LABELS:
                safe.append((node, bounds))

        if blocked:
            return ControlResolution(
                False,
                "not_on_sale",
                _bar_point(bar_bounds),
                bar_bounds,
                "detail_bar_blocked_label",
                "",
            )
        if safe:
            node, bounds = max(
                safe, key=lambda item: (item[1][2] - item[1][0]) * (item[1][3] - item[1][1])
            )
            return ControlResolution(
                True,
                "ready",
                _center(bounds),
                bounds,
                "detail_bar_text",
                _label(node),
            )
        if has_label:
            return ControlResolution(
                False,
                "unexpected_label",
                None,
                bar_bounds,
                "detail_bar",
                "",
            )

        point = _bar_point(bar_bounds)
        if not _inside(point, width, height):
            return ControlResolution(
                False, "point_outside_screen", None, bar_bounds, "detail_bar", ""
            )
        if has_countdown:
            return ControlResolution(
                False,
                "not_on_sale",
                point,
                bar_bounds,
                "detail_bar_countdown",
                "",
            )
        return ControlResolution(
            True, "ready", point, bar_bounds, "detail_bar_canvas", ""
        )

    matches: List[Tuple[ET.Element, Bounds]] = []
    min_top = int(height * 0.6)
    for node, bounds in visible:
        if bounds[1] >= min_top and _label(node) in DETAIL_SAFE_LABELS:
            matches.append((node, bounds))
    if matches:
        node, bounds = max(
            matches,
            key=lambda item: (item[1][3], (item[1][2] - item[1][0]) * (item[1][3] - item[1][1])),
        )
        return ControlResolution(
            True,
            "ready",
            _center(bounds),
            bounds,
            "detail_safe_text",
            _label(node),
        )

    return ControlResolution(False, "not_found")


def looks_like_sku_page(root: ET.Element) -> bool:
    return any(
        node.get("resource-id", "") in SKU_MARKER_IDS
        for node in root.iter("node")
    )


def resolve_sku_confirm(
    root: ET.Element,
    screen_size: Optional[Tuple[int, int]] = None,
    *,
    require_sku_marker: bool = True,
) -> ControlResolution:
    width, height = _screen_dimensions(root, screen_size)
    nodes = list(root.iter("node"))
    visible: List[Tuple[ET.Element, Bounds]] = []
    for node in nodes:
        bounds = _visible_bounds(node, width, height)
        if bounds is not None:
            visible.append((node, bounds))

    for node, bounds in visible:
        if node.get("resource-id", "") in SKU_CONFIRM_IDS:
            return _label_resolution(
                node,
                bounds,
                width,
                height,
                safe_labels=SKU_SAFE_LABELS,
                source="sku_btn_buy_view",
            )

    if require_sku_marker and not looks_like_sku_page(root):
        return ControlResolution(False, "not_sku_page")

    matches: List[Tuple[ET.Element, Bounds]] = []
    min_top = int(height * 0.6)
    for node, bounds in visible:
        if bounds[1] >= min_top and _label(node) in SKU_SAFE_LABELS:
            matches.append((node, bounds))
    if not matches:
        return ControlResolution(False, "not_found")

    node, bounds = max(
        matches,
        key=lambda item: (
            item[1][3],
            (item[1][2] - item[1][0]) * (item[1][3] - item[1][1]),
        ),
    )
    return ControlResolution(
        True,
        "ready",
        _center(bounds),
        bounds,
        "sku_safe_text",
        _label(node),
    )


def describe_resolution(page: str, resolution: ControlResolution) -> dict:
    return {
        "page": page,
        "ready": resolution.ready,
        "status": resolution.status,
        "point": list(resolution.point) if resolution.point else None,
        "bounds": list(resolution.bounds) if resolution.bounds else None,
        "source": resolution.source,
        "label": resolution.label,
    }
