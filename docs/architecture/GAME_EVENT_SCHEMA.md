# Astro Rescue event schema v1

The downloadable demo record is UTF-8 JSON. It contains `schemaVersion: 1`, `purpose: "synthetic_demo"`, the protocol version, rule and block configurations, session `status`, ordered raw `events` and optional derived `blocks` scores. No name, participant ID, age, hardware identifier or wall-clock time is recorded. Tutorial and practice actions are outside the export. No browser storage or back-end transfer is used.

| Field | Meaning |
| --- | --- |
| `seq` | One-based integer sequence across the session. It breaks ties between equal clock readings. |
| `blockId` | Configured block key. Blocks must have unique IDs. |
| `tMs` | Finite elapsed milliseconds from the page's monotonic session origin, set when entering tutorial. |
| `type` | `block_start`, `toggle`, `timeout`, or `interruption`. |
| `itemId` and `input` | For toggles, a grid-position key such as `cell-1` and the best available input class (`pointer` or `keyboard_or_assistive`). |
| `reason` | For interruptions, `hidden`, `page_exit`, `operator_stop`, or `layout_change`. |

`block_start` is captured in the animation-frame callback after DOM insertion and just before enabling inputs. It approximates display onset. Toggle time is handler receipt, which includes device/browser event latency. Hardware onset, physical click time, and clock synchronization are outside this schema. The scorer uses the half-open interval from start through start + duration. For timeout, the raw event stores when expiry was noticed. The derived end uses the exact planned deadline. Delay in timer dispatch cannot extend the response interval. Hidden tabs are interruptions when observed, since browsers may suspend timing callbacks. A closed or crashed page may make the whole log unavailable. [Monotonic clock](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now) · [Animation frames](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame) · [Page visibility](https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API)

## Replay

Use the archived config and its matching `protocol.js` version to regenerate the exact board in position order. Group raw events by `blockId`, preserving sequence. Call `scoreBlock(board, durationMs, events)` from `scoring.js`. A valid toggle selects an unselected cell or deselects a selected one. For a completed block, `interaction_rate` divides the number of distinct toggled cells by the planned block duration in minutes. It includes cells later deselected and counts repeated toggles of the same cell once. The score exposes all reconstructed toggle actions and the first selection time of each touched target, including targets later deselected. The scorer rejects timestamp order violations, unknown cells and invalid or post-terminal transitions. Ties at the deadline fall outside the response window.

A block is `completed` on timeout, `interrupted` on an explicit interruption, and otherwise `incomplete`. If the start marker is missing, no target exposure is established. In partial blocks, final-as-observed hit and commission counts are provisional, and omissions and `interaction_rate` are null. Session completion requires every configured block to time out normally. A screen exposure leaves no evidence of individual fixation or visual inspection. A valid full block with zero clicks has an interaction rate of zero.
