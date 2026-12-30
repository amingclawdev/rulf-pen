# Six tests of a simulated pen-spinning hand

Can a change rescue a dropped pen while keeping the starts that already work? In round two the new controller passed 20 more pairs, yet lost 80 earlier wins. In round six it added three pairs and kept every earlier win **on that batch**.

## Read across each row

Each round used fresh held-out starts after the controller was frozen. For each start, each controller faced a 16 mm pen and a 17.6 mm pen in separate MuJoCo simulations. A pair passes only if **both** trials are valid and each pen touches the hand, stays off the floor throughout 60 seconds and makes at least ten effective net turns. Reverse motion cancels forward motion. Brief losses of contact are allowed.

| Round | Baseline | Pairs | Before | After | Retained | Gained | Lost | Both failed |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Public fixed loop | 128 | 108 | 107 | 100 | 7 | 8 | 13 |
| 2 | Public fixed loop | 1,024 | 806 | 826 | 726 | 100 | 80 | 118 |
| 3 | Round 2 fixed loop | 1,024 | 816 | 982 | 816 | 166 | 0 | 42 |
| 4 | Round 3 feedback | 1,024 | 994 | 1,011 | 994 | 17 | 0 | 13 |
| 5 | Round 4 recovery | 1,024 | 1,011 | 1,019 | 1,011 | 8 | 0 | 5 |
| 6 | Round 5 slow-spin warning | 1,024 | 1,017 | 1,020 | 1,017 | 3 | 0 | 4 |

Retained and lost add up to the baseline passes. Retained and gained add up to the new passes. “Both failed” means neither controller passed the pair. Either pen can cause a failure. Each row compares two controllers on the **same** starts. Round five's 1,019 and round six's 1,020 came from different batches. The round-six comparison starts at 1,017.

[results.csv](results.csv) preserves the website table. The counts were independently recomputed from the original records. Only round six includes [individual outcome flags](round6.csv). The pair labels are row identifiers. Seeds, raw observations and private logs are omitted.

## What changed

The original task called for a from-scratch solution using one noisy observation at release, a 16 mm pen and independent GPU evaluation. These experiments used published starting code, multiple proposal sessions and CPU simulation. The first two controllers remained 365 bytes and used one observation without knowing the pen size. From round three the challenger had **exact simulator state, known pen size and a model of the dynamics**. The 365-byte loop was then only a component.

1. **Timing and grip.** Could the same loop handle both diameters better? Timing and joint-angle proposals improved development pairs from 24 to 29 out of 32. On new starts the loop lost one pair overall.
2. **Candidate selection.** Agents revised the search plan and selection criteria after seeing development failures. One candidate tied both per-size counts but lost six individual wins, so the incumbent stayed. The frozen controller met the batch target of preserving the standard count and raising the lower per-size count. The paired 95% interval for the change in joint passes included zero.
3. **Feedback.** Could forecasting a drop and changing rhythm or thumb motion save the spin? A state check every 0.96 seconds allowed forecasts up to 2.88 seconds ahead. Safety alone reached 985 pairs, below the 1,014 target. Three more pairs fell short on turns. The forecast and the trial used the same deterministic dynamics.
4. **Recovery.** Would an intervention leave room for another correction? The search considered six-second recovery, continued rotation and backup moves. Four repeated recoveries came from only three thick-pen trials. Safety and complete passes both reached 1,011 pairs, three below the safety target.
5. **Slow spin.** Early low rotation could trigger a longer preview even without an imminent drop. Nine changed pen trials rescued eight pairs. Six individual trials still hit the floor during the catch. The batch cleared 99%, but the population rate remains uncertain.
6. **Two moves.** If all 195 single moves failed screening and a drop was imminent at release, the controller could preview two moves in sequence. Four individual rescues added three pairs because both pens improved in one pair. Six individual failures remained across four pairs. The gain was 0.293 percentage points, with a conservative paired 95% interval from −0.381 to +0.948 points.

Development sets could include earlier failures. A fixed scoring rule judged held-out starts. The common score above differs from some development rankings and safety targets. These comparisons cannot isolate the effect of a single rule, prove performance on a physical hand or establish indefinite spinning.

## Two separate checks in round six

Of 2,048 pen trials, all 2,038 prior passes kept matching recorded trajectory digests. The two controllers could share computation while their decisions agreed and branch at divergence. The history flags report digest equality. They do not imply independent reruns. In the CSVs, 1 means true and 0 means false.

[menu-change.json](menu-change.json) compares **two development drafts within round six**. Both passed 58 of 60 development pairs. The revision used 888 combination previews versus 933. Both already allowed the 300 ms switch. The revision added a 380 ms option and changed the search order.

[checks.csv](checks.csv) covers verification of that revision. A changed rule, its bound step and three processes needed rechecking. Reusing 25 other results reduced executed case rows from 364 to 27. A forced full check agreed on all 30 outcomes and eligibility decisions. Cases at a rule and its bound step count separately. K0 verification calls took 1.266 seconds incrementally and 18.083 seconds in full. These timers exclude installation, publication, proposals, simulation and event replay. Event replay checks recorded transitions. A separate physics comparison matched decisions, forecasts and final trajectory digests for 120 development trials.

## Clocks and estimates

[costs.csv](costs.csv) records 49 metered GPT-6.2-sol medium proposal calls, 735,583 tokens and an estimated **$1.53**. Each call counts input including cache reads and output including reasoning once. Historical USD rates per million tokens were $2 for fresh input, $0.10 for cache reads and $10 for output. No cache writes were recorded. There was no invoice. Coordination, independent review, tools and local computing are outside the estimate.

Development runs from the first metered proposal to version lock, counting elapsed time once across overlapping work, checks and waits. Held-out time covers the subsequent simulations, rounded to seconds. Blank verification times mean no comparable measurement. The verification clock overlaps development. Workloads, parallelism and batches varied, so these times do not establish an end-to-end speedup.

Run `python3 check.py` here for a standard-library consistency check of these tables. It does not run a simulator, verify private records or regenerate proposals.

## Reader exercise

[Reproduction receipts](acceptance.json) summarize a separate clean-install test on three disclosed pairs. They cover direct simulation, K0 decisions and a later selector edit. The trajectories in this exercise were chosen after evaluation. They cannot be used to estimate success rates.
