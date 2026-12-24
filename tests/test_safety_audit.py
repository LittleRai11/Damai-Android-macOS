import unittest
from types import SimpleNamespace
from unittest.mock import patch

from mobile.damai_app.orchestrator import DamaiBot
from mobile.page_probe import PageProbe


CONTROL_FLAGS = {
    "_order_submit_progress_seen": False,
    "_order_retry_last_click_at": 0.0,
    "_order_resubmit_ready": False,
    "_order_submit_last_click_at": 0.0,
    "_order_confirm_since": 0.0,
}


class VisibleOrderBot(DamaiBot):
    def __init__(self, texts):
        self.texts = tuple(texts)
        self.clicks = []
        for name, value in CONTROL_FLAGS.items():
            setattr(self, name, value)

    def _get_current_activity(self):
        return "DmOrderActivity"

    def _has_element(self, by, value):
        return any(text in value for text in self.texts)

    def ultra_fast_click(self, by, value, timeout=0):
        self.clicks.append(value)
        return True


class Selector:
    def __init__(self, exists):
        self.exists = exists


class ProbeDevice:
    def __init__(self, activity, texts):
        self.activity = activity
        self.texts = texts

    def app_current(self):
        return {"activity": self.activity}

    def __call__(self, **kwargs):
        text = kwargs.get("textContains")
        return Selector(text in self.texts if text else False)


class SafetyAuditTests(unittest.TestCase):
    def test_expired_overrides_retry_button(self):
        bot = VisibleOrderBot(("当前访问页面失效", "继续尝试"))
        with patch("mobile.damai_app.orchestrator.time.sleep"):
            result = bot.verify_order_result(timeout=0.1)
        self.assertEqual(result, "expired")
        self.assertEqual(bot.clicks, [])

    def test_captcha_overrides_retry_button(self):
        bot = VisibleOrderBot(("滑块", "继续尝试"))
        with patch("mobile.damai_app.orchestrator.time.sleep"):
            result = bot.verify_order_result(timeout=0.1)
        self.assertEqual(result, "captcha")
        self.assertEqual(bot.clicks, [])

    def test_pending_order_overrides_retry_button(self):
        bot = VisibleOrderBot(("未支付订单", "继续尝试"))
        with patch("mobile.damai_app.orchestrator.time.sleep"):
            result = bot.verify_order_result(timeout=0.1)
        self.assertEqual(result, "existing_order")
        self.assertEqual(bot.clicks, [])

    def test_sold_out_overrides_retry_button(self):
        bot = VisibleOrderBot(("库存不足", "继续尝试"))
        with patch("mobile.damai_app.orchestrator.time.sleep"):
            result = bot.verify_order_result(timeout=0.1)
        self.assertEqual(result, "sold_out")
        self.assertEqual(bot.clicks, [])

    def test_network_error_does_not_click_retry_button(self):
        bot = VisibleOrderBot(("网络开小差", "继续尝试"))
        with patch("mobile.damai_app.orchestrator.time.sleep"):
            result = bot.verify_order_result(timeout=0.1)
        self.assertEqual(result, "timeout")
        self.assertEqual(bot.clicks, [])
        self.assertFalse(bot._order_submit_progress_seen)

    def test_submit_exception_is_not_retryable(self):
        bot = DamaiBot.__new__(DamaiBot)
        bot.config = SimpleNamespace(preselected_sku=False, probe_only=False)
        bot._submit_attempted = True
        bot._terminal_failure_reason = None
        bot._last_run_outcome = None

        bot._handle_unexpected_run_error(RuntimeError("device offline"))

        self.assertEqual(bot._terminal_failure_reason, "submit_unverified")

    def test_exception_before_submit_does_not_claim_submit_unverified(self):
        bot = DamaiBot.__new__(DamaiBot)
        bot.config = SimpleNamespace(preselected_sku=False, probe_only=False)
        bot._submit_attempted = False
        bot._terminal_failure_reason = None

        bot._handle_unexpected_run_error(RuntimeError("device offline"))

        self.assertIsNone(bot._terminal_failure_reason)

    def test_preexisting_pending_order_is_not_success(self):
        for probe_only in (False, True):
            bot = DamaiBot.__new__(DamaiBot)
            bot.config = SimpleNamespace(preselected_sku=False, probe_only=probe_only)
            bot._terminal_failure_reason = None
            bot._last_run_outcome = None

            self.assertFalse(bot._report_pending_order_dialog())
            self.assertEqual(bot._terminal_failure_reason, "preexisting_pending_order")
            self.assertEqual(bot._last_run_outcome, "preexisting_pending_order")

    def test_captcha_finalization_is_terminal(self):
        bot = DamaiBot.__new__(DamaiBot)
        bot._last_run_outcome = None
        bot._terminal_failure_reason = None

        self.assertFalse(bot._finalize_submit_result("captcha"))
        self.assertEqual(bot._terminal_failure_reason, "captcha_required")

    def test_timeout_finalization_is_terminal(self):
        bot = DamaiBot.__new__(DamaiBot)
        bot._last_run_outcome = None
        bot._terminal_failure_reason = None

        self.assertFalse(bot._finalize_submit_result("timeout"))
        self.assertEqual(bot._terminal_failure_reason, "submit_unverified")

    def test_fast_and_full_probe_detect_pending_over_activity(self):
        for fast in (True, False):
            for activity in (
                "cn.damai.trade.ProjectDetailActivity",
                "cn.damai.trade.NcovSkuActivity",
                "cn.damai.MainActivity",
            ):
                device = ProbeDevice(activity, {"未支付订单"})
                probe = PageProbe(device)
                result = probe.probe_current_page(fast=fast)
                self.assertEqual(result["state"], "pending_order_dialog")
                self.assertTrue(result["pending_order_dialog"])

    def test_generic_dialog_confirm_id_alone_is_not_pending_order(self):
        class ResourceOnlyDevice:
            def app_current(self):
                return {"activity": "cn.damai.MainActivity"}

            def __call__(self, **kwargs):
                return Selector(
                    kwargs.get("resourceId")
                    == "cn.damai:id/damai_theme_dialog_confirm_btn"
                )

        for fast in (True, False):
            probe = PageProbe(ResourceOnlyDevice())
            result = probe.probe_current_page(fast=fast)
            self.assertNotEqual(result["state"], "pending_order_dialog")
            self.assertFalse(result["pending_order_dialog"])

    def test_generic_dialog_confirm_id_alone_is_not_existing_order(self):
        class DialogIdBot(DamaiBot):
            def __init__(self):
                for name, value in CONTROL_FLAGS.items():
                    setattr(self, name, value)
                self.clicks = []

            def _get_current_activity(self):
                return "DmOrderActivity"

            def _has_element(self, by, value):
                return "damai_theme_dialog_confirm_btn" in value

            def ultra_fast_click(self, by, value, timeout=0):
                self.clicks.append(value)
                return True

        bot = DialogIdBot()
        with patch("mobile.damai_app.orchestrator.time.sleep"):
            result = bot.verify_order_result(timeout=0.1)
        self.assertEqual(result, "timeout")
        self.assertEqual(bot.clicks, [])


if __name__ == "__main__":
    unittest.main()
