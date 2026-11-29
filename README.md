# Seoul Customer Moments

A toy Seoul where every resident is an AI agent with hidden traits. A fictional grocer sends them messages, a real martech stack records what they do, and because the truth is known you can check what the dashboard gets wrong.

![The neighbourhood at noon: the message leaves the market, residents react, clicks thread back to the shop](docs/preview.jpg)

**Open the page:** https://whatsupkr.github.io/SCM---Seoul-Customer-Moments/ (source in [`docs/`](docs/index.html)). English and Korean.

**This is a simulation.** No real customer data. It says nothing about real customers.

## What you can do on the page

- **Watch the week.** Five days, one message at noon, each resident reacting through its own model call. Drag the week strip to move through time.
- **Change the lens.** The dashboard view (what the brand records), then three layers the brand never sees: annoyance, trust, shopping plan.
- **Open a resident.** The week as it reached their phone, what they thought, what the grocer never learns about them.
- **Guess, then reveal.** How many of the purchases credited to clicks did the messages really cause?
- **Run your own silence test.** Draw a random silent group, replay the week with it, then repeat the draw 300 times and see how the answers spread around the truth, next to what click attribution says.
- **Send your own message** (Claude artifact version only). Residents react live, one request per resident on the viewer's own Claude account.

## The question

**When is a message worth its cost, and when does it destroy value compared with saying nothing?** Season 2 asks it of five real decisions: coupon or not, tone, channel, how many messages, and who gets the last one.

In real CRM you never see what would have happened without the message. Here you do: each agent carries a hidden flag, "was going to shop anyway", drawn at random and locked before any message is sent. So the world can grade the two things a brand has to get right: the value of a message against silence, and whether its own test could ever see that value.

**What SCM answers, and what it does not.** It gives the method: the value equation, the break-even, and the size of silent group needed to see an effect. It does not give a market answer: purchases follow a hand-written rule, and the sign of the result flips inside plausible assumptions (see the sensitivity line below).

## Season 2 (29 Nov 2026): what to send, to whom, how often

One run, five tests. 400 households (KOSIS 2025 census), 64 kept silent all week; every other household got its own week, drawn at random: a 10% coupon or recipes with no discount, a formal (합쇼체) or friendly (해요체) tone, a Kakao brand message or an LMS text (both with the "(광고)" label the law requires), 2 to 5 messages, a message letting them choose to hear less, and the last message of the week withheld from a random half. The persona no longer tells the model whether the household planned to shop, only how full its fridge is. Scripts: `season2/run.py`, `season2/analyse.py`; report: `results/s2_live_report.json`.

Value per household against the same week in silence, KRW (purchases averaged over the dice; a lost contact priced at 26 weeks of Season 1's gain, 3,796 KRW; 95% bootstrap ranges over households):

| Test | Arm | Value | 95% range | Click rate |
|---|---|---|---|---|
| Coupon or not | **10% coupon** | **−1,517** | −1,855 to −1,197 | **43%** |
| | Recipes, no discount | −69 | −210 to +63 | 27% |
| Tone | Formal (합쇼체) | −885 | −1,217 to −586 | 38% |
| | Friendly (해요체) | −731 | −993 to −483 | 33% |
| Channel | Kakao brand message | −682 | −965 to −411 | 35% |
| | LMS text | −946 | −1,218 to −676 | 36% |
| Choice to hear less | Offered | −648 | −921 to −385 | 33% |
| | Not offered | −994 | −1,316 to −678 | 38% |

**1. The coupon wins the dashboard and loses the money.** It gets the most clicks of any arm (43% against 27%), and it is the only clear loser: 10% of the basket goes to households who would have shopped anyway. Recipes with no discount cost almost nothing against silence.

**2. Each extra message is worth less, then worth less than nothing.** Exact value of the last message of the week (it was withheld from a random half, and nothing came after it): 2nd message +67 KRW per household, 3rd about 0, 4th −106, 5th −288. In this world, the cap is two messages a week.

**3. Asked, half the customers want less.** 54% of households offered the choice picked one weekly summary. Those weeks sent fewer messages (2.3 against 3.0), lost fewer contacts (1% against 2%) and did better (−648 against −994), though the ranges overlap.

**4. Who should get the last message?** Value per 1,000 reachable households: everyone −69,147 KRW; past clickers only (common practice) −34,368; no one 0; perfect targeting +23,360. The last message loses value in every segment the brand can see, so the best policy a brand can run is not to send it. Its own test, on groups of 26 to 54, points at the wrong segment: it says the message pays among households who ignored the earlier ones.

**5. Tone and channel: no clear winner.** The friendly tone and the Kakao brand message do a little better, but the ranges overlap. Kakao's edge is partly its lower cost (30 KRW against 39 for LMS).

**Limits.** Purchases still follow the hand-written rule, the fridge cue still nudges the model, and 25 of 890 answers (2.8%) were unreadable. The arms differ by the agents' own reactions, which is what Season 2 adds.

## Season 1, the value of the week (run of 29 Nov 2026)

300 households (KOSIS 2025 census), 59 kept silent all week, and each message withheld at random from another 20% of the rest (a silent group per message). Purchase rule v2: one weekly shop, each clicked message rolls its own die. Scripts: `join1/value.py` and `join1/scale.py`; reports in `results/`.

**The value equation**, per week, against the same week in silence:

net = (purchases caused − purchases destroyed) × margin per order − sending cost − unsubscribes × value of a reachable customer

| Term | Value | Source |
|---|---|---|
| Margin per order | 12,440 KRW | basket 40,000 KRW (assumption) × 31.1% gross margin (E-mart, Q3 2025 IR) |
| Sending cost | Kakao brand message 30 KRW, app push 0.55 KRW, email ~0 | Hackle price list (Jan 2026, 25–35 KRW), LG U+ Message Hub, Ncloud Outbound Mailer |
| Reachable customer | what the messages add per customer and per week (146 KRW here), over a horizon | the run's own figure; the horizon is an assumption |

Purchases are counted on average over the purchase dice (exact, `expected_truth`), not on the run's single draw: with 241 customers one draw is noisy (here 2 caused and 3 destroyed, against 4.5 and 1.2 on average).

**1. The week pays only if a lost contact is worth little.** 4.5 purchases caused, 1.2 destroyed by annoyed planners, 6,095 KRW of sending: +35,191 KRW before unsubscribes. 8 customers unsubscribed, so the week creates value only if a reachable customer is worth less than 4,399 KRW, about 30 weeks of what the messages add. Priced at 13 weeks the week earns 20,005 KRW; at 52 weeks it loses 25,553 KRW. Click attribution credits the same week with 72 purchases.

**2. Message by message:**

| Message | Channel | Sent | Cost (KRW) | Unsubscribes | Truth: extra purchases | Net, unsubscribes priced at 26 weeks (KRW) | Brand's own test (95% range) |
|---|---|---|---|---|---|---|---|
| m1 promo | push | 194 | 107 | 0 | +1.7 | +21,041 | +12.8 (−17.0 to +42.7) |
| m2 reminder | email | 191 | 0 | 0 | +0.2 | +2,488 | −15.7 (−45.3 to +13.9) |
| m3 moving house | kakao | 196 | 5,880 | 2 | +0.5 | −6,879 | **−39.2 (−70.5 to −8.0)** |
| m4 content | email | 200 | 0 | 1 | +1.3 | +12,500 | −10.3 (−44.4 to +23.8) |
| m5 third push | push | 197 | 108 | 5 | −0.6 | −26,552 | +6.1 (−26.3 to +38.5) |

- The third push destroys the most value: free to send, but 5 of the 8 unsubscribes, and it costs purchases.
- The moving-house message sent to everyone barely pays its Kakao cost (+713 KRW before unsubscribes), then loses money on its 2 unsubscribes. Sent only to the 26 customers with a new delivery address (Join 4), it would cost an eighth as much.
- The brand's own test on m3 looks significant (the range excludes zero) and is wrong: the 45 customers it was withheld from happened to hold 53% planned shoppers, against 36% among those who got it. Five tests on groups of about 45: one false alarm is what chance predicts.

**3. How big must the base be to see it?** The run's own customers, resampled with fresh dice into bases of every size (no model call, `join1/scale.py`), 20% kept silent. Truth: +13.8 purchases per 1,000 messaged customers; clicks claim 311.

| Customers | 300 | 3,000 | 10,000 | 30,000 | 100,000 | 300,000 |
|---|---|---|---|---|---|---|
| Test answers, 90% of tests (per 1,000) | −103 to +132 | −26 to +49 | −5 to +33 | +2 to +26 | +7 to +20 | +10 to +17 |
| Tests that confidently see the gain | 4% | 7% | 19% | 49% | 94% | 100% |

Below about 30,000 customers, a silence test on this week is a coin toss that mostly says "can't tell". What a brand sees at once, at any size, is the cost side: unsubscribes and sending cost per message. Those alone condemn m5.

**4. The sign depends on the assumptions.** Across 324 plausible settings (click lift 0.10–0.40, share of annoyed planners who still shop 0.5–0.9, Kakao 25–35 KRW, basket 20,000–60,000 KRW, margin 25–31.1%, horizon 13–52 weeks), the week creates value in 56% of them.

**What a CRM lead can take from it:** price unsubscribes before sending, because they decide the sign; treat the third push of a week as a cost, not a free extra; send a paid Kakao message only to the audience it was written for; and size the silent group from the lift you need to see, or the test produces noise that looks like proof.

## Earlier findings (run of 28 Nov 2026, afternoon, rule v1)

First run on the KOSIS-calibrated population. 300 households, 5 messages in one week, 59 of them drawn at random and kept silent. Three questions a CRM lead asks, what the run answers, and what it cannot.

### 1. How many sales did the week of messages create?

| Method | Purchases credited to the messages | Who can compute it |
|---|---|---|
| Click attribution | 78 | the brand: orders + clicks |
| Silent control group | 14.1 (95% range −19.2 to +47.5) | the brand: orders + who was kept silent |
| The truth | 3 (3 caused, none lost) | only this simulation |

- **What it supports:** stop reading clicks as sales. 73 of the 78 click-and-buy agents were going to shop anyway.
- **What 59 silent agents can and cannot do:** they cannot size the lift (the range runs from −19.2 to +47.5), but 78 sits outside that range. A small silent group is enough to reject click attribution, not to measure what the messages add.
- **Why the clickers were already buyers:** agents that plan to shop are more engaged, as customers with intent are in real life. The world shows how each method behaves under that bias. It does not measure how strong the bias is in a real base.
- **Checked twice:** both brand figures are recomputed in BigQuery from the brand's own tables (`join3/`) and must match `join1/measure.py`, or the load fails.

### 2. Who should get the "moving house" message?

Wednesday, KakaoTalk: "Settling into a new home? We put together moving essentials."

| Recipients | Received | Clicked | Wanted to unsubscribe | Average annoyance |
|---|---|---|---|---|
| Had just moved | 36 | 12 | 14 | 4.6 / 10 |
| Everyone else | 204 | 0 | 109 | 5.7 / 10 |

- **What it supports:** send a life-moment message only on a moment signal. Every click came from the 36 who had just moved. For the other 204 it was pure cost.
- **Limit:** true by construction, since the persona says "just moved". It shows what targeting is worth, not how to detect the moment. A real brand needs a signal, such as a new delivery address; this world does not give the brand one yet.

### 3. When do customers leave?

- Left to the model, 54% of messaged agents chose "unsubscribe" during the week. The prompt tells agents that unsubscribing is easy, which likely inflates it, and no real programme loses half its base in five messages.
- So the model's choice is not used as is: dice anchored on a benchmark decide who actually leaves. Result: 2% left, against 4% for the benchmark alone.
- The model's wish stays as a hidden signal ("wanted out, did not get round to it"). Read it as annoyance, not as a churn forecast.

### 4. Can the brand find the movers itself?

The moving-house message only works on people who just moved, and no brand sees a move. It can see a side effect: a new delivery address. Join 3 now stores that signal in the brand's dataset, and Join 4 turns it into an audience:

| Step | Where | What happens |
|---|---|---|
| Signal | `scm_brand.customers.new_address_signal` | the brand sees a new address for 60% of movers and 2% of everyone else (assumptions, `agents/signals.py`) |
| Audience | one SQL query in BigQuery | new address and not in the silent group |
| Activation | OneSignal tags, by external ID | `scm_moving_audience`, `scm_new_address`, `scm_control`, `scm_district` |

In the run of 28 Nov: 35 customers show a new address (33 of them real movers), 26 form the audience once the silent group is set aside. The hidden truth is never read and never synced; a test fails if a hidden trait reaches a payload. No message is sent: the OneSignal app has no channel switched on. Sending the moving message to this audience only, and measuring what it saves, is Join 5.

### What a brand can actually see

| Channel | Open | Click | Unsubscribe |
|---|---|---|---|
| Push | only a tap ("direct open"); reading without tapping leaves no trace | the tap | notification setting |
| Email | recorded, but inflated by Apple Mail Privacy Protection (not simulated) | reliable | unsubscribe link |
| KakaoTalk brand message | read and click data reach the advertiser | yes | channel block or 080 number |

The events sent to Amplitude and BigQuery follow this table: a push read without a tap produces no "opened" event, and on the page's dashboard view it shows as no response.

Sources: [Braze, influenced opens](https://braze.com/docs/user_guide/analytics/tracking/influenced_opens) · [Twilio SendGrid, Mail Privacy Protection](https://www.twilio.com/en-us/resource-center/apple-mail-privacy-protection-email-senders-adapt) · [Kyunghyang, 12 Oct 2026](https://khan.co.kr/article/202610121456001) · [DI Today, brand message launch](https://ditoday.com/?p=125509)

### Data quality

37 of 1,197 model answers (3.1%) were unreadable: empty or broken JSON, even after three attempts per call. They count as delivered with no reaction. The sanity check asks for under 2%, so it still fails (6 of 7 pass).

Earlier runs, on the uniform placeholder population: 28 Nov 2026 morning: click attribution 91, silent group 12, truth 3. 15 Nov 2026 (300 agents, one attempt per call): click attribution 87, silent group 10, truth 1, 6.6% unreadable. 12 Nov 2026 (30 agents): click attribution 12, truth 0.

## What is built

- [x] **Join 1** — 300 agents react to 5 messages, each through its own model call (`join1/run.py`)
- [x] **Join 2** — reactions replayed as events: script → Segment → Amplitude (`join2/send_to_amplitude.py`)
- [x] **Measurement check** — clicks vs silent group vs the truth (`join1/measure.py`)
- [x] **Replay page** (`docs/`) with a playable silence test, and tests for both the world and the page (`tests/`)
- [x] **Population calibrated on KOSIS** — district × householder age × household type, 2025 census (`agents/population.py`, `data/`)
- [x] **Join 3** — events and orders → BigQuery, two datasets kept apart: what the brand sees (`scm_brand`: customers with their control-group flag, events, orders) and the hidden truth used to grade it (`scm_truth`). The load recomputes click attribution and the control-group estimate in SQL and stops if they differ from the report (`join3/load_bigquery.py`)
- [x] **Join 4** — reverse ETL: the warehouse builds the audiences in SQL, a script pushes them to OneSignal as tags (`join4/sync_onesignal.py`). It does what Hightouch or Census would do; Hightouch's free plan only accepts work email addresses
- [ ] Join 5 — message → agent inbox → reaction

## How the world stays fair

- **Hidden traits stay hidden.** Trust, fatigue and "was going to shop anyway" never reach Amplitude. A test fails if they do.
- **The model does not decide who leaves.** It says how annoyed the agent is. Dice anchored on a benchmark decide who actually unsubscribes.
- **Separate dice.** People, the control group and purchases each use their own random stream, so adding a control group changes nobody.
- **Hard caps.** Each run refuses to start above a fixed number of calls. Live runs start by hand only.
- **One source for purchases.** The page reads each resident's purchase from `join1/measure.py`, and a test checks that the page and the report count the same.

## Known limits

- **Built-in answers.** The persona tells the model about the agent's trust and shopping plan, so "loyal agents click more" is true by construction. The world can test a method. It cannot discover customer behaviour.
- **Purchases follow a hand-written rule** (top of `join1/measure.py`). Who "was going to shop anyway" is drawn as 15% plus half the agent's trust: 39% of messaged agents in this run. An assumption, not a benchmark.
- **Push opt-out rate is an assumption.** The only public figure found is stated intent (12% after one push a week). Used per message it removed 37% of agents in a week. The default is now a tenth of it, flagged in `agents/fatigue.py`, until an observed rate replaces it.
- **Scale-up (`join1/scale.py`):** synthetic customers copy the traits and reactions of the run's 241 messaged agents; it shows sample size, not new behaviour.
- **Value module:** the value of a lost contact is the run's own weekly net per customer times a horizon (13 to 52 weeks), not an observed lifetime value. Purchases are averaged over the purchase dice. A message's own value is read by removing it from the week; the reactions to later messages are kept as played, an approximation. Email is costed at about 0 KRW. Runs up to 28 Nov used purchase rule v1 (the first clicked message took all the credit); each run records its rule and is rebuilt with it.
- **New-address signal:** 60% of movers seen, 2% false alarms. Hand-written, no public benchmark found.
- **KakaoTalk opt-out rate:** no public benchmark found; set equal to email.
- **Population:** each agent is one household seen through its householder. District, householder age band and household type are drawn together from the 2025 census of the six districts: 1,253,627 households, 41% living alone, 33% with a householder aged 60 or over (KOSIS, 인구총조사, table [DT_1JC1517](https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1JC1517), counts saved in `data/kosis_households_2025.json`; values KOSIS suppresses count as 0). The runs up to the morning of 28 Nov 2026 used uniform placeholders; each run records its version in its meta file and is always rebuilt with it.
- **Still uniform:** price sensitivity, trust, message fatigue and life moments are not calibrated, so a 70-year-old can still be "preparing for an exam".
- **On the page**, the map, the daily walks and the Saturday shopping trip are staging. Reactions, thoughts and hidden traits come from the run.

## How the page is made

No build step, no dependency: `docs/index.html`, one stylesheet and seven ES modules.

| File | Role |
|---|---|
| `docs/js/model.js` | The logic, as pure functions: each resident's week, the measurement, the silence test. Tested with `node --test`. |
| `docs/js/city.js` | The map: layout, scenery, residents drawn every frame on a canvas. |
| `docs/js/panels.js` | Week strip, legend, figures, the resident's phone, thoughts, week grid, Saturday question. |
| `docs/js/lab.js` | The silence test and its histogram. |
| `docs/js/live.js` | Live message test, only where the Claude artifact runtime is present. |
| `docs/js/i18n.js` | Every word, in English and Korean. |
| `viewer/build.py` | Writes `docs/data.json` from the latest run. |
| `viewer/bundle.py` | Writes `dist/seoul-customer-moments.html`, the whole page in one file. |

Colours were checked with a palette validator for colour-blind separation, and on the map shape repeats what colour says (a tick for a click, a ring for an open, a cross for an unsubscribe). The page works with a keyboard, follows light and dark themes, respects reduced motion, and only redraws while something moves.

## Run it

```bash
python -m unittest discover tests        # rules of the world and of the page data, no API call
node --test tests/js/model.test.mjs      # rules of the page logic
python join1/run.py --dry-run            # fake reactions, no API call
python join1/measure.py                  # clicks vs truth on the latest run
python viewer/build.py                   # refresh the page data
python -m http.server -d docs 8000       # open http://localhost:8000
python viewer/bundle.py                  # one-file version in dist/
```

Live runs use Claude Haiku from GitHub Actions through Workload Identity Federation: GitHub's short-lived identity token is exchanged for a short-lived Anthropic token, scoped to this repository's `main` branch. There is no API key anywhere.
