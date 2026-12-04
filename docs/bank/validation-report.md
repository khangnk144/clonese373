# Báo cáo kiểm tra ngân hàng đề (tự động)

Sinh bởi `python3 scripts/validate_bank.py --markdown`. Quy tắc đếm từ và các luật kiểm tra: xem docstring của script và `docs/data_sources.md`. Báo cáo chỉ kiểm tra quy tắc máy kiểm được; nội dung vẫn cần người duyệt.

Số mục: {'reading': 12, 'listening': 6, 'writing_task1': 14, 'writing_task2': 10, 'speaking': 10}

**Vi phạm: 0**

| skill | item_id | thống kê | kết quả |
|---|---|---|---|
| reading | `rd-global-warming-02` | words=711, questions=13, types=3 | OK |
| reading | `rd-gothic-evo-03` | words=618, questions=13, types=3 | OK |
| reading | `rd-chocolate-04` | words=688, questions=13, types=3 | OK |
| reading | `rd-ai-evo-05` | words=638, questions=13, types=3 | OK |
| reading | `rd-egypt-06` | words=663, questions=13, types=3 | OK |
| reading | `rd-sleep-07` | words=604, questions=13, types=3 | OK |
| reading | `rd-can-gio-mangrove-08` | words=651, questions=13, types=3 | OK (cảnh báo: draft: llm_generated, pending human review) |
| reading | `rd-pavement-economy-09` | words=732, questions=13, types=3 | OK (cảnh báo: draft: llm_generated, pending human review) |
| reading | `rd-mekong-subsidence-10` | words=729, questions=13, types=4 | OK (cảnh báo: draft: llm_generated, pending human review) |
| reading | `rd-green-roofs-11` | words=686, questions=14, types=5 | OK (cảnh báo: draft: llm_generated, pending human review) |
| reading | `rd-wayfinding-12` | words=642, questions=13, types=4 | OK (cảnh báo: draft: llm_generated, pending human review) |
| reading | `rd-silk-13` | words=624, questions=13, types=5 | OK (cảnh báo: draft: llm_generated, pending human review) |
| listening | `ls-teens-english` | words=677, questions=10, types=3 | OK |
| listening | `ls-cooking-class` | words=552, questions=10, types=1 | OK (cảnh báo: draft: llm_generated, pending human review) |
| listening | `ls-river-volunteers` | words=536, questions=10, types=1 | OK (cảnh báo: draft: llm_generated, pending human review) |
| listening | `ls-metro-project` | words=603, questions=10, types=2 | OK (cảnh báo: draft: llm_generated, pending human review) |
| listening | `ls-urban-heat` | words=606, questions=10, types=1 | OK (cảnh báo: draft: llm_generated, pending human review) |
| listening | `ls-campus-bikes` | words=454, questions=10, types=4 | OK (cảnh báo: draft: llm_generated, pending human review) |
| writing | `wt1-da-nang-study-spaces` | task=task1, type=line_graph | OK |
| writing | `wt1-can-tho-clothing-repairs` | task=task1, type=line_graph | OK |
| writing | `wt1-hue-exercise-classes` | task=task1, type=bar_chart | OK |
| writing | `wt1-hanoi-device-helpdesk` | task=task1, type=bar_chart | OK |
| writing | `wt1-hoi-an-craft-materials` | task=task1, type=pie_chart | OK |
| writing | `wt1-da-nang-family-activities` | task=task1, type=pie_chart | OK |
| writing | `wt1-ho-chi-minh-city-parcel-waits` | task=task1, type=table | OK |
| writing | `wt1-alderwick-bicycle-hire` | task=task1, type=table | OK |
| writing | `wt1-nha-trang-small-lodgings` | task=task1, type=mixed_charts | OK |
| writing | `wt1-brindleford-market-stalls` | task=task1, type=mixed_charts | OK |
| writing | `wt2-university-peer-feedback` | task=task2, type=opinion | OK |
| writing | `wt2-grocery-substitution-delivery-fees` | task=task2, type=opinion | OK |
| writing | `wt2-walking-tour-photo-stops` | task=task2, type=discussion | OK |
| writing | `wt2-neighbourhood-news-follow-ups` | task=task2, type=discussion | OK |
| writing | `wt2-unused-shared-desk-bookings` | task=task2, type=problem_solution | OK |
| writing | `wt2-canteen-meal-take-up` | task=task2, type=problem_solution | OK |
| writing | `wt2-returnable-plant-pots` | task=task2, type=advantages_disadvantages | OK |
| writing | `wt2-family-shared-digital-calendar` | task=task2, type=advantages_disadvantages | OK |
| writing | `wt2-makers-audio-exhibitions` | task=task2, type=two_part_question | OK |
| writing | `wt2-bus-seat-reservations` | task=task2, type=two_part_question | OK |
| writing | `wt1-mangrove-propagule-life-cycle` | task=task1, type=process_diagram | OK (cảnh báo: draft: llm_generated, pending human review) |
| writing | `wt1-cassava-starch-production` | task=task1, type=process_diagram | OK (cảnh báo: draft: llm_generated, pending human review) |
| writing | `wt1-marlow-bay-waterfront-change` | task=task1, type=map | OK (cảnh báo: draft: llm_generated, pending human review) |
| writing | `wt1-riverside-park-proposed-plan` | task=task1, type=map | OK (cảnh báo: draft: llm_generated, pending human review) |
| speaking | `sp-riverside` | part1=4, bullets=4, part3=4 | OK |
| speaking | `sp-transport` | part1=4, bullets=4, part3=4 | OK |
| speaking | `sp-learning` | part1=4, bullets=4, part3=4 | OK |
| speaking | `sp-food` | part1=4, bullets=4, part3=4 | OK |
| speaking | `sp-technology` | part1=4, bullets=4, part3=4 | OK |
| speaking | `sp-community` | part1=4, bullets=4, part3=4 | OK |
| speaking | `sp-books` | part1=4, bullets=4, part3=4 | OK |
| speaking | `sp-exercise` | part1=4, bullets=4, part3=4 | OK |
| speaking | `sp-environment` | part1=4, bullets=4, part3=4 | OK |
| speaking | `sp-travel` | part1=4, bullets=4, part3=4 | OK |

- Paper 1 (ready): complete
- Paper 2 (draft): reading: 39 questions, needs 40; listening part 1: script to author; listening part 2: script to author; listening part 4: script to author
- Paper 3 (draft): reading: 39 questions, needs 40; listening part 1: script to author; listening part 2: script to author; listening part 3: script to author; listening part 4: script to author
