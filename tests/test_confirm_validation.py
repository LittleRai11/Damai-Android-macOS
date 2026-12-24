import time
import unittest
import xml.etree.ElementTree as ET
from types import SimpleNamespace

from mobile.fast_pipeline import FastPipeline
from mobile.order_confirmation import (
    extract_confirmation_selection,
    extract_price_digits_for_card,
)


def confirmation_xml(price="¥ 580.00", quantity="票档 ×2张"):
    return ET.fromstring(
        '<hierarchy rotation="0"><node resource-id="" text="确认购买" '
        'bounds="[0,0][1080,2400]">'
        '<node resource-id="" text="%s" bounds="[10,10][100,50]"/>'
        '<node resource-id="" text="%s" bounds="[10,50][300,90]"/>'
        '<node resource-id="" text="立即提交" bounds="[800,2200][1000,2300]"/>'
        "</node></hierarchy>" % (price, quantity)
    )


class ConfirmBot:
    def __init__(self, selected=2, required=2):
        self.selected = selected
        self.required = required
        self.xml = confirmation_xml()
        self.ensure_result = True
        self.ensure_calls = []
        self.submit_calls = 0
        self.terminal = None
        self.outcome = None

    def _attendee_checkbox_elements(self):
        return [object() for _ in range(max(self.required, 1))]

    def _attendee_selected_count(self, checkbox_elements=None):
        return self.selected

    def _attendee_required_count_on_confirm_page(self):
        return self.required

    def _ensure_attendees_selected_on_confirm_page(
        self, require_attendee_section=False
    ):
        self.ensure_calls.append(require_attendee_section)
        if self.ensure_result:
            self.selected = self.required
        return self.ensure_result

    def _dump_hierarchy_xml(self):
        return self.xml

    def _set_terminal_failure(self, reason):
        self.terminal = reason

    def _set_run_outcome(self, outcome):
        self.outcome = outcome

    def _submit_order_fast(self, submit_selectors):
        self.submit_calls += 1
        return "success"

    def _finalize_submit_result(self, result, start_time=None):
        return result == "success"


class ConfirmValidationTests(unittest.TestCase):
    def make_pipeline(
        self,
        *,
        skip_attendee=True,
        commit=True,
        selected=2,
        required=2,
        expected_price=None,
        xml=None,
    ):
        config = SimpleNamespace(
            skip_attendee_selection=skip_attendee,
            if_commit_order=commit,
            users=["a", "b"],
            price="",
        )
        bot = ConfirmBot(selected=selected, required=required)
        if xml is not None:
            bot.xml = xml
        pipeline = FastPipeline(None, config, None, None)
        pipeline.set_bot(bot)
        pipeline._expected_price_digits = expected_price
        return pipeline, bot

    def test_parse_separate_price_and_quantity_nodes(self):
        result = extract_confirmation_selection(confirmation_xml())
        self.assertIsNotNone(result)
        self.assertEqual(result.price_digits, 580)
        self.assertEqual(result.quantity, 2)

    def test_parse_combined_price_and_quantity_text(self):
        result = extract_confirmation_selection(
            confirmation_xml(price="¥580.00票档", quantity="×2张")
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.price_digits, 580)
        self.assertEqual(result.quantity, 2)

    def test_parse_returns_none_when_ticket_summary_missing(self):
        root = ET.fromstring(
            '<hierarchy><node text="确认购买"/><node text="立即提交"/></hierarchy>'
        )
        self.assertIsNone(extract_confirmation_selection(root))

    def test_expected_price_from_selected_sku_card(self):
        root = ET.fromstring(
            '<hierarchy><node resource-id="cn.damai:id/project_detail_perform_price_flowlayout">'
            '<node class="android.widget.FrameLayout"><node text="¥680.00"/></node>'
            "</node></hierarchy>"
        )
        self.assertEqual(extract_price_digits_for_card(root, 1), 680)
        self.assertIsNone(extract_price_digits_for_card(root, 2))

    def test_attendee_preselection_mismatch_blocks_submit(self):
        pipeline, bot = self.make_pipeline(
            skip_attendee=True, selected=1, required=2
        )
        result = pipeline._finish_confirm(time.time())
        self.assertFalse(result)
        self.assertEqual(bot.terminal, "attendee_unselected")
        self.assertEqual(bot.submit_calls, 0)

    def test_attendee_auto_selection_failure_blocks_submit(self):
        pipeline, bot = self.make_pipeline(
            skip_attendee=False, selected=1, required=2
        )
        bot.ensure_result = False
        result = pipeline._finish_confirm(time.time())
        self.assertFalse(result)
        self.assertEqual(bot.terminal, "attendee_unselected")
        self.assertEqual(bot.ensure_calls, [True])
        self.assertEqual(bot.submit_calls, 0)

    def test_attendee_auto_selection_does_not_submit_until_count_matches(self):
        pipeline, bot = self.make_pipeline(
            skip_attendee=False, selected=0, required=2
        )
        bot.ensure_result = True
        result = pipeline._finish_confirm(time.time())
        self.assertTrue(result)
        self.assertEqual(bot.ensure_calls, [True])
        self.assertEqual(bot.selected, 2)
        self.assertEqual(bot.submit_calls, 1)

    def test_missing_ticket_summary_blocks_submit(self):
        xml = ET.fromstring(
            '<hierarchy><node text="确认购买"/><node text="立即提交"/></hierarchy>'
        )
        pipeline, bot = self.make_pipeline(xml=xml)
        result = pipeline._finish_confirm(time.time())
        self.assertFalse(result)
        self.assertEqual(bot.terminal, "selection_unconfirmed")
        self.assertEqual(bot.submit_calls, 0)

    def test_quantity_mismatch_blocks_submit(self):
        pipeline, bot = self.make_pipeline(
            selected=2, required=2, xml=confirmation_xml(quantity="票档 ×1张")
        )
        result = pipeline._finish_confirm(time.time())
        self.assertFalse(result)
        self.assertEqual(bot.terminal, "quantity_mismatch")
        self.assertEqual(bot.submit_calls, 0)

    def test_price_mismatch_blocks_submit(self):
        pipeline, bot = self.make_pipeline(
            expected_price=580,
            xml=confirmation_xml(price="¥ 680.00", quantity="票档 ×2张"),
        )
        result = pipeline._finish_confirm(time.time())
        self.assertFalse(result)
        self.assertEqual(bot.terminal, "price_mismatch")
        self.assertEqual(bot.submit_calls, 0)

    def test_valid_confirmation_reaches_submit(self):
        pipeline, bot = self.make_pipeline(expected_price=580)
        result = pipeline._finish_confirm(time.time())
        self.assertTrue(result)
        self.assertEqual(bot.submit_calls, 1)
        self.assertIsNone(bot.terminal)


if __name__ == "__main__":
    unittest.main()
