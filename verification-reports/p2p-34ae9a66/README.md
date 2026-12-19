# P2P benchmark evidence for HEAD 34ae9a66

Generated on 2026-12-18 with the working tree based on
`34ae9a66ff664fd973b413f969d7b116fd90286f`.

The 4 and 8 participant runs use the same 100-tick scenario. Each pair is an
independent active session, so the runs exercise 2 and 4 sessions respectively.
The native harness and Chromium SharedWorker harness both restored every
session and verified matching player revisions. Each reported 100 successful
ticks, with no failed or timed out samples. The runtime budget remains 100 ms
CPU p95 per host tick; no thresholds were changed.

| Participants | Native CPU p95 | Native wall p95 | Pyodide CPU p95 | Pyodide wall p95 | Budget result |
| ---: | ---: | ---: | ---: | ---: | --- |
| 4 | 78.125 ms | 114.016 ms | 52.6 ms | 56 ms | All existing comparison budgets met |
| 8 | 140.625 ms | 187.1851 ms | 93.4 ms | 96.9 ms | Native CPU p95 exceeds 100 ms; Pyodide remains below it |

The native 8 participant run was repeated: CPU p95 was 140.625 ms and wall
p95 was 151.81 ms. The final harness run measured a wall p95 of 187.1851 ms.
The CPU p95 exceedance is reproducible in this environment. Wall p95 varied
between runs; the comparator's configured CPU budget is the relevant 100 ms
limit. Both runs stayed below the 200 ms tick interval asserted by the
benchmark test, which is a separate, looser condition.

Pyodide was measured in disposable Playwright Chromium headless contexts on
Windows 11 (HeadlessChrome 141, Node 24.21.0, Pyodide Python 3.14.2). The
browser reported storage estimates after each run; those observations do not
exercise physical quota exhaustion. No actual eviction, private browsing, or
manual site-data deletion was performed. The context was ephemeral and did not
use the user's personal browser profile.

The earlier two participant figures (native CPU p95 62.5 ms, Pyodide CPU p95
71.9 ms, 100 ticks) are historical measurements supplied for this mission;
their original raw reports were not part of this campaign.

## Raw reports

- `native-4.json`, `pyodide-4.json`, `comparison-4.json`
- `native-8.json`, `pyodide-8.json`, `comparison-8.json`
- `native-8-repeat.json`
- `scenario-4.json`, `scenario-8.json`

`comparison-8.json` has a nonzero command exit because the official comparator
correctly reports the native 100 ms CPU p95 budget violation. The raw report is
retained as evidence of that failure.
