import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from mobile.fast_pipeline import FastPipeline


CTA_ID = "cn.damai:id/trade_project_detail_purchase_status_bar_container_fl"
COUNTDOWN_ID = "cn.damai:id/id_project_count_down_layout"
SKU_MARKER_ID = "cn.damai:id/layout_sku"
BUY_ID = "cn.damai:id/btn_buy_view"


def detail_xml(left=315, top=2238, right=1050, bottom=2373, presale=False):
    countdown = (
        '<node resource-id="%s" text="" bounds="[222,2002][858,2168]"/>'
        % COUNTDOWN_ID
        if presale
        else ""
    )
    return (
        '<hierarchy rotation="0">'
        '<node resource-id="" text="" bounds="[0,0][1080,2400]">'
        + countdown
        + '<node resource-id="%s" text="" bounds="[%d,%d][%d,%d]"/>'
        % (CTA_ID, left, top, right, bottom)
        + "</node></hierarchy>"
    )


def sku_xml(button=True):
    button_xml = (
        '<node resource-id="%s" text="确定" bounds="[700,2150][1040,2220]"/>'
        % BUY_ID
        if button
        else ""
    )
    return (
        '<hierarchy rotation="0">'
        '<node resource-id="" text="" bounds="[0,0][1080,2400]">'
        '<node resource-id="%s" text="" bounds="[0,1000][1080,2000]"/>'
        % SKU_MARKER_ID
        + button_xml
        + "</node></hierarchy>"
    )


class FakeDevice:
    def __init__(self, activity=".trade.ProjectDetailActivity"):
        self.activity = activity

    def shell(self, command):
        if command.startswith("dumpsys window"):
            return "mCurrentFocus=Window{1 u0 cn.damai/%s}" % self.activity
        raise AssertionError("unexpected shell command: %s" % command)

    def window_size(self):
        return (1080, 2400)


class FakeBot:
    def __init__(self):
        self.state = "detail_page"
        self.detail_xml = detail_xml()
        self.sku_xml = sku_xml()
        self.failure = None
        self.confirmed = False

    def _dump_hierarchy_xml(self):
        import xml.etree.ElementTree as ET

        return ET.fromstring(
            self.detail_xml if self.state == "detail_page" else self.sku_xml
        )

    def _set_terminal_failure(self, reason):
        self.failure = reason


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.device = FakeDevice()
        self.bot = FakeBot()
        self.config = SimpleNamespace(
            preselected_sku=True,
            fast_retry_count=1,
            fast_retry_interval_ms=1,
        )
        self.pipeline = FastPipeline(self.device, self.config, False, None)
        self.pipeline.set_bot(self.bot)
        self.pipeline._capture_failure = lambda stage: None
        self.pipeline._finish_confirm = lambda start: True
        self.events = []

        def wait(target, deadline):
            state = self.pipeline._preselected_state()
            if state == "order_confirm_page":
                return {"state": state}
            if target == "sku" and state == "sku_page":
                return {"state": state}
            return None

        self.pipeline._wait_for_preselected_state = wait

    def _set_state(self, state):
        self.bot.state = state
        self.device.activity = {
            "detail_page": ".trade.ProjectDetailActivity",
            "sku_page": ".trade.NcovSkuActivity",
            "order_confirm_page": ".trade.DmOrderActivity",
        }[state]

    def test_each_page_uses_its_own_live_button_coordinates(self):
        def fake_tap(device, coordinates):
            self.events.append(tuple(coordinates[0]))
            if len(self.events) == 1:
                self._set_state("sku_page")
            elif len(self.events) == 2:
                self._set_state("order_confirm_page")

        with patch("mobile.fast_pipeline.batch_shell_taps", side_effect=fake_tap):
            result = self.pipeline._run_preselected_dynamic_validation(time.time())

        self.assertTrue(result)
        self.assertEqual(self.events, [(866, 2305), (870, 2185)])
        self.assertNotEqual(self.events[0], self.events[1])
        self.assertEqual(self.pipeline._cached_coords["preselected_sku"], (870, 2185))
        self.assertNotIn("preselected_detail", self.pipeline._cached_coords)
        self.assertNotIn("detail_buy", self.pipeline._cached_coords)
        self.assertNotIn("preselected_common", self.pipeline._cached_coords)
        self.assertIsNone(self.bot.failure)

    def test_presale_countdown_blocks_all_taps(self):
        self.bot.detail_xml = detail_xml(presale=True)

        with patch("mobile.fast_pipeline.batch_shell_taps") as tap:
            result = self.pipeline._run_preselected_dynamic_validation(time.time())

        self.assertFalse(result)
        tap.assert_not_called()
        self.assertEqual(self.bot.failure, "preselected_not_on_sale")

    def test_detail_retry_re_resolves_moved_cta(self):
        def fake_tap(device, coordinates):
            self.events.append(tuple(coordinates[0]))
            if len(self.events) == 1:
                self.bot.detail_xml = detail_xml(
                    left=330, top=2260, right=1080, bottom=2350
                )
            elif len(self.events) == 2:
                self._set_state("sku_page")
            elif len(self.events) == 3:
                self._set_state("order_confirm_page")

        with patch("mobile.fast_pipeline.batch_shell_taps", side_effect=fake_tap):
            result = self.pipeline._run_preselected_dynamic_validation(time.time())

        self.assertTrue(result)
        self.assertEqual(
            self.events,
            [(866, 2305), (892, 2305), (870, 2185)],
        )

    def test_missing_sku_confirm_stops_without_reusing_detail_point(self):
        self.bot.sku_xml = sku_xml(button=False)

        def fake_tap(device, coordinates):
            self.events.append(tuple(coordinates[0]))
            if len(self.events) == 1:
                self._set_state("sku_page")

        with patch("mobile.fast_pipeline.batch_shell_taps", side_effect=fake_tap):
            result = self.pipeline._run_preselected_dynamic_validation(time.time())

        self.assertFalse(result)
        self.assertEqual(self.events, [(866, 2305)])
        self.assertEqual(self.bot.failure, "preselected_sku_confirm_missing")


if __name__ == "__main__":
    unittest.main()
