from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional
import xml.etree.ElementTree as ET


@dataclass(frozen=True)
class ConfirmationSelection:
    price_digits: int
    quantity: int
    price_text: str


def _texts(root):
    values = []
    for node in root.iter("node"):
        for attr in ("text", "content-desc"):
            value = (node.get(attr) or "").strip()
            if value:
                values.append(value)
    return values


def _digits(value):
    try:
        return int(
            Decimal(value.replace(",", "")).to_integral_value()
        )
    except Exception:
        return None


def parse_price_digits(value):
    if not isinstance(value, str):
        return None
    match = re.search(r"\d[\d,]*(?:\.\d+)?", value)
    if not match:
        return None
    return _digits(match.group(0))


def extract_confirmation_selection(root: Optional[ET.Element]):
    if root is None:
        return None
    blob = re.sub(r"\s+", " ", " ".join(_texts(root)))
    price_text = None
    for pattern in (
        r"[¥￥]\s*(\d[\d,]*(?:\.\d+)?)\s*(?:元)?\s*(?:票档|档位)",
        r"(?:票档|档位)\s*[：:]?\s*[¥￥]\s*(\d[\d,]*(?:\.\d+)?)",
        r"(?<!\d)(\d{2,6}(?:\.\d+)?)\s*(?:元)?\s*(?:票档|档位)",
    ):
        match = re.search(pattern, blob, flags=re.IGNORECASE)
        if match:
            price_text = match.group(0)
            price_digits = _digits(match.group(1))
            break
    else:
        return None

    quantity = None
    for pattern in (
        r"[×xX]\s*([1-9]\d*)\s*张",
        r"(?:票档|档位)[^0-9]{0,12}([1-9]\d*)\s*张",
        r"([1-9]\d*)\s*张[^¥￥]{0,8}(?:票档|档位)",
    ):
        match = re.search(pattern, blob)
        if match:
            quantity = int(match.group(1))
            break
    if price_digits is None or quantity is None:
        return None
    return ConfirmationSelection(
        price_digits=price_digits,
        quantity=quantity,
        price_text=price_text,
    )


def extract_price_digits_for_card(root: ET.Element, price_index: int):
    if root is None or not isinstance(price_index, int) or price_index < 1:
        return None
    for container_id in (
        "cn.damai:id/project_detail_perform_price_flowlayout",
        "cn.damai:id/layout_price",
    ):
        for node in root.iter("node"):
            if node.get("resource-id") != container_id:
                continue
            cards = [
                child
                for child in node
                if child.get("class") == "android.widget.FrameLayout"
            ]
            position = price_index - 1
            if not 0 <= position < len(cards):
                continue
            card_text = " ".join(
                value
                for child in cards[position].iter("node")
                for value in (
                    (child.get("text") or "").strip(),
                    (child.get("content-desc") or "").strip(),
                )
                if value
            )
            for pattern in (
                r"[¥￥]\s*(\d[\d,]*(?:\.\d+)?)",
                r"(?<!\d)(\d{2,6})\s*元",
            ):
                match = re.search(pattern, card_text)
                if match:
                    return _digits(match.group(1))
    return None
