import unittest
from unittest.mock import patch

from selenium.webdriver.common.by import By

from mobile.damai_app.orchestrator import DamaiBot
from mobile.damai_app.purchase_flow import PurchaseFlowMixin
from mobile.ui_primitives import ANDROID_UIAUTOMATOR


SUBMIT_SELECTORS = [
    (ANDROID_UIAUTOMATOR, 'new UiSelector().text("立即提交")'),
    (ANDROID_UIAUTOMATOR, 'new UiSelector().textMatches(".*提交.*|.*确认.*")'),
    (By.XPATH, '//*[contains(@text,"提交")]'),
]


class PopupBot(DamaiBot):
    def __init__(self):
        self.retry_clicks = 0
        self.submit_clicks = 0
        self._order_submit_progress_seen = False
        self._order_retry_last_click_at = 0.0

    def _get_current_activity(self):
        if self.retry_clicks >= 2:
            return "AlipayClientActivity"
        return "DmOrderActivity"

    def _has_element(self, by, value):
        if "继续尝试" in value and "clickable" not in value:
            return self.retry_clicks < 2
        if 'text("立即提交")' in value:
            return True
        return False

    def ultra_fast_click(self, by, value, timeout=0):
        if "继续尝试" in value:
            self.retry_clicks += 1
            return True
        if "立即提交" in value:
            self.submit_clicks += 1
            return True
        return False


class SubmitBot(PurchaseFlowMixin):
    def __init__(self, progress):
        self.progress = progress
        self.submit_clicks = 0
        self.verify_calls = []
        self._order_submit_progress_seen = False
        self._order_retry_last_click_at = 0.0

    def ultra_fast_click(self, by, value, timeout=0):
        if "立即提交" in value:
            self.submit_clicks += 1
            return True
        return False

    def smart_wait_and_click(self, *args, **kwargs):
        raise AssertionError("submit fallback should not be reached")

    def verify_order_result(self, timeout=5, submit_selectors=None):
        self.verify_calls.append(timeout)
        if self.progress:
            return "success"
        return "timeout"


class OrderRetryTests(unittest.TestCase):
    def test_submit_then_popup_does_not_click_submit_again(self):
        bot = PopupBot()
        with patch("mobile.damai_app.purchase_flow.ORDER_SUBMIT_VERIFY_TIMEOUT_S", 2.0):
            with patch("mobile.damai_app.orchestrator.ORDER_RETRY_CLICK_INTERVAL_S", 0.0):
                with patch("mobile.damai_app.orchestrator.time.sleep"):
                    result = PurchaseFlowMixin._submit_order_fast(bot, SUBMIT_SELECTORS)

        self.assertEqual(result, "success")
        self.assertEqual(bot.submit_clicks, 1)
        self.assertEqual(bot.retry_clicks, 2)

    def test_popup_clicks_continue_until_payment_page(self):
        bot = PopupBot()
        with patch("mobile.damai_app.orchestrator.ORDER_RETRY_CLICK_INTERVAL_S", 0.0):
            with patch("mobile.damai_app.orchestrator.time.sleep"):
                result = bot.verify_order_result(timeout=2)

        self.assertEqual(result, "success")
        self.assertEqual(bot.retry_clicks, 2)
        self.assertEqual(bot.submit_clicks, 0)
        self.assertTrue(bot._order_submit_progress_seen)

    def test_submit_verification_owns_the_remaining_window(self):
        bot = SubmitBot(progress=True)
        result = PurchaseFlowMixin._submit_order_fast(bot, SUBMIT_SELECTORS)

        self.assertEqual(result, "success")
        self.assertEqual(bot.submit_clicks, 1)
        self.assertEqual(len(bot.verify_calls), 1)
        self.assertGreater(bot.verify_calls[0], 1.0)

    def test_no_progress_does_not_reclick_submit(self):
        bot = SubmitBot(progress=False)
        result = PurchaseFlowMixin._submit_order_fast(bot, SUBMIT_SELECTORS)

        self.assertEqual(result, "timeout")
        self.assertEqual(bot.submit_clicks, 1)
        self.assertEqual(len(bot.verify_calls), 1)

    def test_progress_message_without_button_does_not_click(self):
        class MessageOnlyBot(DamaiBot):
            def __init__(self):
                self._order_submit_progress_seen = False
                self._order_retry_last_click_at = 0.0
                self.clicked = False

            def _get_current_activity(self):
                return "DmOrderActivity"

            def _has_element(self, by, value):
                return "继续尝试别放弃" in value

            def ultra_fast_click(self, *args, **kwargs):
                self.clicked = True
                return True

        bot = MessageOnlyBot()
        with patch("mobile.damai_app.orchestrator.time.sleep"):
            result = bot.verify_order_result(timeout=0.05)

        self.assertEqual(result, "timeout")
        self.assertFalse(bot.clicked)
        self.assertTrue(bot._order_submit_progress_seen)

    def test_submitting_overlay_blocks_retry_click(self):
        class LoadingBot(DamaiBot):
            def __init__(self):
                self._order_submit_progress_seen = False
                self._order_retry_last_click_at = 0.0
                self.clicked = False

            def _get_current_activity(self):
                return "DmOrderActivity"

            def _has_element(self, by, value):
                return "尝试提交中" in value or "继续尝试" in value

            def ultra_fast_click(self, *args, **kwargs):
                self.clicked = True
                return True

        bot = LoadingBot()
        with patch("mobile.damai_app.orchestrator.time.sleep"):
            result = bot.verify_order_result(timeout=0.05)

        self.assertEqual(result, "timeout")
        self.assertFalse(bot.clicked)
        self.assertTrue(bot._order_submit_progress_seen)

    def test_confirm_page_after_retry_resubmits(self):
        class ResubmitBot(DamaiBot):
            def __init__(self):
                self.state = "retry"
                self.retry_clicks = 0
                self.submit_clicks = 0
                self._order_submit_progress_seen = False
                self._order_retry_last_click_at = 0.0
                self._order_resubmit_ready = False
                self._order_submit_last_click_at = 0.0

            def _get_current_activity(self):
                if self.state == "paid":
                    return "AlipayClientActivity"
                return "DmOrderActivity"

            def _has_element(self, by, value):
                if "继续尝试" in value:
                    return self.state == "retry"
                if 'text("立即提交")' in value:
                    return self.state == "confirm"
                if "尝试提交中" in value:
                    return self.state == "loading"
                return False

            def ultra_fast_click(self, by, value, timeout=0):
                if "继续尝试" in value:
                    self.retry_clicks += 1
                    self.state = "confirm"
                    return True
                if "立即提交" in value:
                    self.submit_clicks += 1
                    self.state = "paid"
                    return True
                return False

        bot = ResubmitBot()
        with patch("mobile.damai_app.orchestrator.ORDER_RETRY_CLICK_INTERVAL_S", 0.0):
            with patch("mobile.damai_app.orchestrator.ORDER_CONFIRM_STABLE_S", 0.05):
                result = bot.verify_order_result(
                    timeout=2, submit_selectors=SUBMIT_SELECTORS
                )

        self.assertEqual(result, "success")
        self.assertEqual(bot.retry_clicks, 1)
        self.assertEqual(bot.submit_clicks, 1)

    def test_expired_page_returns_terminal_style_result(self):
        class ExpiredBot(DamaiBot):
            def __init__(self):
                self._order_submit_progress_seen = False
                self._order_retry_last_click_at = 0.0

            def _get_current_activity(self):
                return "DmOrderActivity"

            def _has_element(self, by, value):
                return "当前访问页面失效" in value

        bot = ExpiredBot()
        with patch("mobile.damai_app.orchestrator.time.sleep"):
            result = bot.verify_order_result(timeout=0.05)

        self.assertEqual(result, "expired")

    def test_expired_page_stops_without_success_outcome(self):
        bot = DamaiBot.__new__(DamaiBot)
        bot._last_run_outcome = None
        bot._terminal_failure_reason = None

        self.assertFalse(bot._finalize_submit_result("expired"))
        self.assertEqual(bot._last_run_outcome, "expired")
        self.assertEqual(bot._terminal_failure_reason, "order_page_expired")


if __name__ == "__main__":
    unittest.main()
