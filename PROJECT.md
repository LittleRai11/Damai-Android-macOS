# Project Notes

## Core Rules
- The public repository contains templates only. Device serials, attendee names, event identifiers and result logs remain local.
- `price_index` and `session_index` are verified by a rehearsal before a formal run.
- `if_commit_order=true` only submits an order. Payment remains a manual user action.
- Two public paths are supported: `preselected_sku=true` for direct rapid taps after reservation, and `preselected_sku=false` for index-based session/ticket-tier selection.
- User-facing indexes are one-based and counted left-to-right across the visible cards; they must be confirmed by rehearsal. Price text is not used on the sale-critical path.
- Default templates assume the user is already on the detail page; event metadata is optional unless `auto_navigate=true`.
- The recommended entry is `start-console.bat`. The console generates ignored local files and launches the Python module with allowlisted configuration paths.
- Formal controls stay separate from rehearsal controls and require an explicit no-payment confirmation.
- The status area should answer the next user decision: show “演练是否就绪” with “可以开始 / 进行中 / 等待环境”, not only an internal process state.
- The reservation-ready path resolves the detail CTA and the SKU confirm button separately from the live UIAutomator hierarchy before each tap. It must not reuse one full-screen ratio point across pages. Countdown/预约 labels block the tap; retries re-read the current page and bounds.
- Current-device verification: on an iQOO Z5 (V2148A, Android 13, 1080x2400), the 2026-12-24 detail CTA bounds were `[315,2238][1050,2373]` and the resolver chose `(866, 2305)`. The former `(810, 2208)` point was outside. The page was pre-sale, so post-sale transitions and SKU-page bounds remain to be rehearsed on this phone.
- Keep scheduled rehearsal and formal delay settings identical. Log the planned time and computer dispatch time in Beijing time. These timestamps cannot measure the platform clock.
- A reservation is a selection preference. Neither a zero total nor a sold-out sibling card proves that the chosen price is sold out. Stop on an invalid selection without substituting a different tier.

## Release Check
- No real `config/*.jsonc` files are tracked.
- No `logs/`, `.venv/`, or test artifacts are tracked.
- Documentation describes Android UIAutomator2 only.
- Documentation names the four user-facing flows: extra-selection rehearsal/formal and preselected rehearsal/formal.
- The console binds only to `127.0.0.1` and displays environment, device, config and process status.
- The run handler must declare the shared process handle as global; otherwise saving succeeds but every launch fails before starting the BAT file.
- The beginner guide should follow the console's visible labels and decisions, not expose internal JSON fields unless the user chooses the direct BAT path.
- README is the low-friction public entry page: keep it to the console workflow, capabilities and boundaries; put implementation details in a separate technical note.
- Check that formal launches require a future time, the default delay is zero and the active target agrees with the selected delay.
- Check that an unavailable card keeps its original position and that a skipped selection never authorizes a different order.
