import unittest
import xml.etree.ElementTree as ET

from mobile.preselected_controls import (
    resolve_detail_cta,
    resolve_sku_confirm,
)


def _root(nodes):
    return ET.fromstring(
        '<hierarchy rotation="0">'
        '<node resource-id="" text="" class="android.widget.FrameLayout" '
        'bounds="[0,0][1080,2400]" clickable="false">'
        + "".join(nodes)
        + "</node></hierarchy>"
    )


def _node(resource_id="", text="", bounds="[0,0][10,10]", clickable="false"):
    return (
        '<node resource-id="%s" text="%s" content-desc="" class="android.widget.FrameLayout" '
        'bounds="%s" clickable="%s" enabled="true"/>'
        % (resource_id, text, bounds, clickable)
    )


IQOO_CTA = "cn.damai:id/trade_project_detail_purchase_status_bar_container_fl"
IQOO_COUNTDOWN = "cn.damai:id/id_project_count_down_layout"
IQOO_SKU_MARKER = "cn.damai:id/layout_sku"
BTN_BUY = "cn.damai:id/btn_buy_view"


class DetailControlTests(unittest.TestCase):
    def test_iqoo_presale_canvas_never_becomes_a_click(self):
        root = _root(
            [
                _node(IQOO_COUNTDOWN, bounds="[222,2002][858,2168]"),
                _node(IQOO_CTA, bounds="[315,2238][1050,2373]"),
            ]
        )
        result = resolve_detail_cta(root, (1080, 2400))

        self.assertFalse(result.ready)
        self.assertEqual(result.reason, "not_on_sale")
        self.assertEqual(result.bounds, (315, 2238, 1050, 2373))
        self.assertEqual(result.point, (866, 2305))
        self.assertFalse(315 <= 810 < 1050 and 2238 <= 2208 < 2373)
        self.assertTrue(315 <= result.point[0] < 1050)
        self.assertTrue(2238 <= result.point[1] < 2373)

    def test_iqoo_canvas_after_countdown_is_resolved_from_container(self):
        root = _root([_node(IQOO_CTA, bounds="[315,2238][1050,2373]")])
        result = resolve_detail_cta(root, (1080, 2400))

        self.assertTrue(result.ready)
        self.assertEqual(result.point, (866, 2305))
        self.assertEqual(result.source, "detail_bar_canvas")

    def test_readable_detail_label_wins_over_bar_geometry(self):
        root = _root(
            [
                '<node resource-id="%s" text="" bounds="[315,2238][1050,2309]">'
                % IQOO_CTA
                + _node(text="立即购买", bounds="[700,2240][1030,2300]")
                + "</node>"
            ]
        )
        result = resolve_detail_cta(root, (1080, 2400))

        self.assertTrue(result.ready)
        self.assertEqual(result.point, (865, 2270))
        self.assertEqual(result.source, "detail_bar_text")

    def test_cancelled_or_reserved_label_is_blocked(self):
        root = _root(
            [
                '<node resource-id="%s" text="" bounds="[315,2238][1050,2309]">'
                % IQOO_CTA
                + _node(text="已预约", bounds="[700,2240][1030,2300]")
                + "</node>"
            ]
        )
        result = resolve_detail_cta(root, (1080, 2400))
        self.assertFalse(result.ready)
        self.assertEqual(result.reason, "not_on_sale")

    def test_legacy_button_uses_its_own_centre(self):
        root = _root(
            [
                _node(BTN_BUY, text="立即抢票", bounds="[640,2190][1040,2290]"),
                _node(IQOO_CTA, text="", bounds="[315,2238][1050,2309]"),
            ]
        )
        result = resolve_detail_cta(root, (1080, 2400))
        self.assertTrue(result.ready)
        self.assertEqual(result.point, (840, 2240))
        self.assertEqual(result.source, "detail_btn_buy_view")

    def test_missing_or_hidden_control_is_not_a_fallback_to_screen_ratio(self):
        root = _root([_node(IQOO_CTA, bounds="[0,0][0,0]")])
        result = resolve_detail_cta(root, (1080, 2400))
        self.assertFalse(result.ready)
        self.assertEqual(result.reason, "not_found")
        self.assertIsNone(result.point)


class SkuControlTests(unittest.TestCase):
    def test_sku_button_is_independent_of_detail_cta(self):
        root = _root(
            [
                _node(IQOO_SKU_MARKER, bounds="[0,1000][1080,2000]"),
                _node(BTN_BUY, text="确定", bounds="[690,2180][1030,2260]"),
            ]
        )
        result = resolve_sku_confirm(root, (1080, 2400))
        self.assertTrue(result.ready)
        self.assertEqual(result.point, (860, 2220))
        self.assertEqual(result.source, "sku_btn_buy_view")

    def test_sku_text_fallback_requires_sku_page_marker(self):
        nodes = [_node(text="确定", bounds="[690,2180][1030,2260]")]
        wrong_page = resolve_sku_confirm(_root(nodes), (1080, 2400))
        self.assertFalse(wrong_page.ready)
        self.assertEqual(wrong_page.reason, "not_sku_page")

        sku_root = _root(
            [
                _node(IQOO_SKU_MARKER, bounds="[0,1000][1080,2000]"),
            ]
            + nodes
        )
        result = resolve_sku_confirm(sku_root, (1080, 2400))
        self.assertTrue(result.ready)
        self.assertEqual(result.point, (860, 2220))
        self.assertEqual(result.source, "sku_safe_text")

    def test_sold_out_sku_button_is_not_clicked(self):
        root = _root(
            [
                _node(IQOO_SKU_MARKER, bounds="[0,1000][1080,2000]"),
                _node(BTN_BUY, text="无票", bounds="[690,2180][1030,2260]"),
            ]
        )
        result = resolve_sku_confirm(root, (1080, 2400))
        self.assertFalse(result.ready)
        self.assertEqual(result.reason, "not_on_sale")

    def test_top_confirm_label_is_not_treated_as_bottom_purchase_button(self):
        root = _root(
            [
                _node(IQOO_SKU_MARKER, bounds="[0,1000][1080,2000]"),
                _node(text="确定", bounds="[690,200][1030,280]"),
            ]
        )
        result = resolve_sku_confirm(root, (1080, 2400))
        self.assertFalse(result.ready)
        self.assertEqual(result.reason, "not_found")


if __name__ == "__main__":
    unittest.main()
