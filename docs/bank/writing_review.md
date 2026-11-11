# SE373 Group 38 — Writing bank self-review

**Review date:** 2026-11-10 (Asia/Saigon).

This is a ChatGPT-assisted self-check of newly authored practice drafts. It is not human review, examiner authorship, official status or endorsement. Every item remains `pending_human_review`, with `reviewer` and `reviewed_at` set to `null`. The three final columns below are intentionally empty for the team.

The official sources recorded as IELTS-W01, IELTS-W02 and IELTS-W03 in writing_sources.md were consulted. Following the user's request, public IELTS sample prompts were read to compare wording and presentation. They supplied no question scenarios, arguments, chart data or answers for this bank; the content develops the team's existing self-authored themes. No commercial material, past/recent/leaked question list or external dataset was used. No specific inspected prompt was identified as a close content match. This is not an exhaustive originality search: independent similarity screening remains necessary. CC-BY-4.0 applies to the new drafts, not to any reference.

## Validation outcome

- The UTF-8 JSON parses as an array of exactly 20 objects: 10 Task 1 and 10 Task 2. Exact keys and key order, nested chart and verification keys, unique IDs and unique topic strings passed validation. There are no extra JSON fields.
- Task 1 contains exactly two each of `line_graph`, `bar_chart`, `pie_chart`, `table` and `mixed_charts`. Task 2 contains exactly two each of `opinion`, `discussion`, `problem_solution`, `advantages_disadvantages` and `two_part_question`.
- All fixed metadata, time limits, minimum word counts, reference IDs and pending-review values passed. Every target range is ordered, lies within 4.0–8.0 and uses half-band increments.
- Eight items explicitly use Vietnamese settings, all in Task 1, meeting the minimum of eight. The other two Task 1 settings are fictional. Task 2 now uses broader situations without unnecessary local assumptions. Real place names provide context only; they do not imply real statistics or real organisations.
- All 12 chart specifications passed rectangular-table, numeric-type, non-negative-value, ascending-year, category-count and time-point-count checks. There are 148 numeric data cells in total; the maximum is 16 per chart, below the limit of 42. Every chart has three or four series/categories and three to five time points.
- All percentage values are within 0–100. Each of the six individual pie distributions sums to exactly 100. All data are invented and each Task 1 item contains the required data note.
- All 190 numerical tokens in the non-overview key features, including years, values, combined shares and differences, were reconstructed in code from labelled cells and arithmetic. Direction, rankings, crossovers, plateaux, peaks and exceptions were checked separately against the data. Each item has an overview first and three or four supporting numerical features.
- Each Task 1 opening is exactly one descriptive sentence followed by the two required sentences. Its visual types, setting, scope, measures, units and time span were checked against the chart specification; year strings were also checked in code.
- Each Task 2 has one to three opening sentences, the matching instruction, and the two exact required closing sentences. Every direct request is represented in required_parts. Each item has eight topic keywords. A wording and content self-check found at least two defensible positions or approaches for every item, with no specialist knowledge needed.
- The wording self-check used British-English academic spelling and a neutral register. No excluded sensitive topic was identified. These language and sensitivity checks remain subject to human judgement.

## Wording revision

All 20 prompts were revised after comparing the public sample tasks. Task 1 now gives a direct visual description; units are expressed naturally rather than repeatedly introduced with “measured in”. The required invented-data note remains separate and must be displayed beside the visual. All original numerical data and key features are unchanged and were revalidated.

Task 2 now presents an essay issue directly, with fewer hypothetical managers, detailed booking rules and procedural choices. The two-part tasks ask about reasons and effects rather than requesting an exhibition playback system or a bus-seat allocation formula. Their required_parts, keywords and practice ranges were updated to match. Each prompt separates the premise, question, reasons/examples instruction and word limit into paragraphs.

The source comparison is an editorial quality check, not official validation. Broad subject matter and familiar task instructions do not justify copying a published scenario. The numerical and schema checks cannot certify originality or authentic examination difficulty.

## Item-by-item checks

“Schema” below includes the shared metadata, required suffixes, reference resolution and pending-review checks. For Task 1 it also includes non-negative data, chart dimensions and the required invented-data note. For Task 2 it also includes reasons/examples in the response requirements. All rows remain drafts despite the checks passing.

| item_id | task | question_type | topic | checks passed | concerns | reviewer | date | decision |
|---|---|---|---|---|---|---|---|---|
| wt1-da-nang-study-spaces | task1 | line_graph | Evening study-space visits | Schema; 15 cells; years/units/title match; both rising series, computer peak and all numerical features verified. | Originality search pending. Visits can include repeat visitors; do not interpret them as unique students. |  |  |  |
| wt1-can-tho-clothing-repairs | task1 | line_graph | Clothing repair demand | Schema; 15 cells; years/units/title match; trouser rise, shirt fall, jacket dip and all numerical features verified. | Originality search pending. Values are monthly averages, not annual totals; no reasons for the changes are supplied. |  |  |  |
| wt1-hue-exercise-classes | task1 | bar_chart | Community exercise-class attendance | Schema; 12 cells; years/units/title match; dance ranking, yoga gap, gentle-exercise exception and all numerical features verified. | Originality search pending. Attendances count participation occasions, not unique people; popularity refers to attendance only. |  |  |  |
| wt1-hanoi-device-helpdesk | task1 | bar_chart | Digital helpdesk enquiries | Schema; 12 cells; years/units/title match; first crossover, lowest category and all numerical features verified. | Originality search pending. Enquiries do not measure how many people own devices or experience difficulties. |  |  |  |
| wt1-hoi-an-craft-materials | task1 | pie_chart | Craft-material spending shares | Schema; 12 cells; three pie totals = 100%; years/units/title match; shares, rankings and percentage-point changes verified. | Originality search pending. Render one pie per year column; shares do not reveal total spending or absolute spending changes. |  |  |  |
| wt1-da-nang-family-activities | task1 | pie_chart | Shared family activity time | Schema; 12 cells; three pie totals = 100%; years/units/title match; combined shares, gardening recovery and all numerical features verified. | Originality search pending. Denominator is time on the four listed shared activities, not all household time; shares do not establish total hours. |  |  |  |
| wt1-ho-chi-minh-city-parcel-waits | task1 | table | Residential parcel-collection waits | Schema; 16 cells; years/units/title match; largest reduction, ranking reversal and all numerical features verified. | Originality search pending. Building labels and waits are invented; do not infer actual service quality in the city. |  |  |  |
| wt1-alderwick-bicycle-hire | task1 | table | Bicycle-hire journey duration | Schema; 12 cells; years/units/title match; opposing duration trends, persistent ranking and all numerical features verified. | Originality search pending. Alderwick is fictional; journey duration does not establish distance or speed. |  |  |  |
| wt1-nha-trang-small-lodgings | task1 | mixed_charts | Small-lodging use and capacity | Schema; line + bar, 9 cells each; common sample/categories/years; separate units; trends, capacity contrast and all numerical features verified. | Originality search pending. Guest nights and beds have different units; capacity changes within the fixed lodging sample are possible; no causal claim is supported. |  |  |  |
| wt1-brindleford-market-stalls | task1 | mixed_charts | Neighbourhood market trading | Schema; bar + line, 12 cells each; common market/categories/years; separate units; plant-sales exception and all numerical features verified. | Originality search pending. Sales are per stall, not category totals; the two charts require separate scales. |  |  |  |
| wt2-university-peer-feedback | task2 | opinion | Peer feedback in university classes | Schema; opinion instruction; peer feedback and reduced teaching time covered; 1 opening sentence; 8 keywords; defensible agreement/disagreement. | Originality search pending. Peer revision benefits can be weighed against time for new material; a conditional position is acceptable. |  |  |  |
| wt2-grocery-substitution-delivery-fees | task2 | opinion | Delivery fees for grocery substitutions | Schema; opinion instruction; fee waiver including whole-order rejection covered; 1 opening sentence; 8 keywords; defensible agreement/disagreement. | Originality search pending. Customer consent and retailer delivery costs can support opposing positions; assess the specific fee rule, not online shopping generally. |  |  |  |
| wt2-walking-tour-photo-stops | task2 | discussion | Photography stops on guided tours | Schema; discussion instruction; both views plus own opinion covered; 2 opening sentences; 8 keywords; defensible scheduling/flexibility positions. | Originality search pending. Guide coordination and visitor freedom are both viable; no knowledge of a particular destination is needed. |  |  |  |
| wt2-neighbourhood-news-follow-ups | task2 | discussion | Follow-up reporting on local projects | Schema; discussion instruction; both reporting priorities plus own opinion covered; 2 opening sentences; 8 keywords; defensible editorial choices. | Originality search pending. New information and follow-up accountability are both viable priorities; no real outlet or project is identified. |  |  |  |
| wt2-unused-shared-desk-bookings | task2 | problem_solution | Unused shared-office desk bookings | Schema; problem/solution instruction; problems and office measures covered; 1 opening sentence; 8 keywords; multiple defensible solutions. | Originality search pending. Booking limits and flexible release/check-in systems are possible alternatives; no single office policy is prescribed. |  |  |  |
| wt2-canteen-meal-take-up | task2 | problem_solution | Workplace canteen meal choices | Schema; cause/solution instruction; possible causes and employer measures covered; 1 opening sentence; 8 keywords; multiple defensible explanations. | Originality search pending. Price, taste, access or service may explain choices; no nutritional expertise or judgement of employees is required. |  |  |  |
| wt2-returnable-plant-pots | task2 | advantages_disadvantages | Returnable plant pots | Schema; advantages/disadvantages instruction; benefits and costs for both parties covered; 1 opening sentence; 8 keywords; balanced evaluation possible. | Originality search pending. Reuse and customer loyalty can be weighed against deposits, returns and handling; cover the shop and customers. |  |  |  |
| wt2-family-shared-digital-calendar | task2 | advantages_disadvantages | Shared household digital calendars | Schema; outweigh instruction; advantages, disadvantages and overall judgement covered; 1 opening sentence; 8 keywords; either judgement defensible. | Originality search pending. Coordination can be weighed against privacy and upkeep; no particular family arrangement should be assumed superior. |  |  |  |
| wt2-makers-audio-exhibitions | task2 | two_part_question | Makers' voices in exhibitions | Schema; two distinct direct questions; reasons for listening and effects on the exhibition experience covered; 1 opening sentence; 8 keywords; varied effects defensible. | Originality search pending. Listening motives and the resulting experience must both be addressed; effects may be positive, negative or mixed, without specialist art knowledge. |  |  |  |
| wt2-bus-seat-reservations | task2 | two_part_question | Advance booking for bus seats | Schema; two distinct direct questions; reasons for reserving and effects on passengers without bookings covered; 1 opening sentence; 8 keywords; varied effects defensible. | Originality search pending. The effects question concerns passengers without bookings; both benefits and drawbacks can be reasoned about without route knowledge or calculations. |  |  |  |

## Numerical audit details

These calculations are selected audit evidence; the code check covered every numerical statement in every key feature.

| Task 1 item | Independently rechecked comparisons |
|---|---|
| wt1-da-nang-study-spaces | Quiet reading: 780 − 420 = 360 visits/month; group study: 510 − 260 = 250; computer peak to endpoint: 210 − 140 = 70. |
| wt1-can-tho-clothing-repairs | Trousers: 150 − 80 = 70 garments/month; shirts: 120 − 100 = 20; trousers = shirts = 110 in 2024; jackets: 75 → 60 → 85. |
| wt1-hue-exercise-classes | Dance: 190 − 140 = 50 attendances/week; yoga: 170 − 110 = 60; dance–yoga gap: 30 → 20; gentle exercise: 100 − 80 = 20. |
| wt1-hanoi-device-helpdesk | Account access: 300 − 180 = 120 enquiries/year; device setup: 240 − 180 = 60; first account/device crossover in 2025: 250 > 200; backup: 150 − 80 = 70. |
| wt1-hoi-an-craft-materials | Wood: 35 − 20 = 15 percentage points; wood–clay in 2026: 35 − 30 = 5; clay + fabric: 40 + 30 = 70%, then 30 + 25 = 55%, down 15 points. |
| wt1-da-nang-family-activities | Cooking: 40 − 30 = 10 percentage points; screens: 25 − 10 = 15 points; cooking + games: 30 + 25 = 55%, then 40 + 30 = 70%; gardening: 20 → 15 → 20%. |
| wt1-ho-chi-minh-city-parcel-waits | Building D: 15 − 7 = 8 minutes; C: 9 − 6 = 3; C–B in 2026: 9 − 5 = 4; A: 12 → 6; B: 9 → 5. |
| wt1-alderwick-bicycle-hire | Standard: 52 − 45 = 7 minutes; electric: 41 − 32 = 9; family: 65 − 55 = 10; family–standard gap: 65 − 45 = 20, then 55 − 52 = 3. |
| wt1-nha-trang-small-lodgings | Flats: 28 − 12 = 16 thousand guest nights and 180 − 80 = 100 beds; guesthouses: 25 − 18 = 7 thousand; hostels: 15 − 13 = 2 thousand fewer with 100 beds unchanged; final flats–guesthouses gaps: 3 thousand nights and 20 beds. |
| wt1-brindleford-market-stalls | Vegetable sales: 820 − 650 = 170 pounds/stall/week; baked goods: 720 − 520 = 200 and 12 − 8 = 4 stalls; plant sales after peak: 450 − 410 = 40 pounds/stall/week, while plant stalls rise 7 → 9. |

| Pie item | 2022 total | 2024 total | 2026 total |
|---|---|---|---|
| wt1-hoi-an-craft-materials | 40 + 30 + 20 + 10 = 100% | 35 + 28 + 25 + 12 = 100% | 30 + 25 + 35 + 10 = 100% |
| wt1-da-nang-family-activities | 30 + 25 + 20 + 25 = 100% | 35 + 30 + 15 + 20 = 100% | 40 + 30 + 20 + 10 = 100% |

## Interpretation and integration notes

- For a pie-chart item, its single charts element contains a matrix: rows are slices and each year column defines one separate pie. Render three pies from that one specification. Do not combine all years into a single pie or sum across a category row to obtain a pie total.
- For other charts, the first column is the year and each later column is a series. A mixed item has exactly two different chart types on one theme. Keep the units and scales separate when they differ.
- Display data_note with every Task 1 visual. The shorter question stem does not repeat the invented-data disclaimer. Titles, labels, units and all data must be visible to the learner; do not imply that a real organisation supplied the figures.
- Render the task heading and suggested time from task_type and time_minutes. Preserve the paragraph breaks in prompt. Keep the original JSON schema; no new display fields are needed.
- Keep key_features available as tutor/reviewer guidance. Treat them as verified salient features rather than the only acceptable wording or selection of comparisons.
- Use topic_keywords as contextual hints for off-topic detection. Accept synonyms and paraphrases; do not require every keyword or penalise a response merely for omitting a Vietnamese place name.
- Target-band ranges are provisional editorial estimates of practice accessibility, not official task ratings or score predictions. Concrete counts and simple comparisons have lower ranges; synthesising two measures and evaluating reporting priorities have higher ranges. The revised reasons/effects tasks are less procedural and their ranges were adjusted. Pilot these ranges with students.

## Coverage of requested domains

| Domain | Distinct topics represented |
|---|---|
| Education | Evening study-space visits; peer feedback in university classes |
| Environment | Clothing repair demand; returnable plant pots |
| Technology | Digital helpdesk enquiries; delivery fees for grocery substitutions |
| Health | Community exercise-class attendance; workplace canteen meal choices |
| Work | Unused shared-office desk bookings |
| Urban life | Residential parcel-collection waits |
| Transport | Bicycle-hire journey duration; advance booking for bus seats |
| Culture | Craft-material spending shares; makers' voices in exhibitions |
| Tourism | Small-lodging use and capacity; photography stops on guided tours |
| Economy | Neighbourhood market trading |
| Family | Shared family activity time; shared household digital calendars |
| Media | Follow-up reporting on local projects |

## Human reviewer checklist

- [ ] **Originality:** Search distinctive scenario phrases and compare the substance, not only exact wording, with any located published prompts. Generic task instructions are not evidence of a copied scenario. Replace any item that closely resembles a known prompt; do not paraphrase the matched question. Record the check in the team's review log without importing third-party questions into this bank.
- [ ] **Data sanity:** Independently recalculate pie totals, cited values, combined shares and differences; check realistic magnitudes, units, denominators, dates and at least one clear overall pattern plus an exception/contrast in each Task 1. Keep the invented-data note visible.
- [ ] **Wording and display:** Check British English, one-sentence Task 1 descriptions, exact closing instructions, unambiguous labels, faithful chart rendering, legible scales and the intended three-pie matrix interpretation.
- [ ] **Task 2 coverage:** Match each instruction to question_type and required_parts; confirm both discussion views, every direct question, each requested stakeholder and any outweigh judgement are represented. Confirm opposing positions or alternative approaches remain defensible.
- [ ] **Sensitivity and accessibility:** Confirm the excluded topics remain absent, Vietnamese contexts need no local expertise, and no group, family arrangement or consumer choice is unfairly judged.
- [ ] **Teaching integration:** Pilot the target-band ranges and off-topic detector with varied valid responses; accept synonyms, conditional positions and alternative sound comparisons.
- [ ] **Sign-off:** Fill in reviewer, date and decision for every row. Keep unresolved items pending; enter an actual reviewer identity and actual review time only after a person has completed the review. Re-run the structural and data checks after any edits.
