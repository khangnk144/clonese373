# Báo cáo kiểm tra ngân hàng đề (tự động)

Sinh bởi `python3 scripts/validate_bank.py --markdown`. Quy tắc đếm từ và các luật kiểm tra: xem docstring của script và `docs/data_sources.md`. Báo cáo chỉ kiểm tra quy tắc máy kiểm được; nội dung vẫn cần người duyệt.

Số mục: {'reading': 18, 'listening': 13, 'writing_task1': 14, 'writing_task2': 10, 'speaking': 10}

**Vi phạm: 0**

| skill | item_id | thống kê | kết quả |
|---|---|---|---|
| reading | `rd-global-warming-02` | words=711, questions=13, types=3 | OK |
| reading | `rd-gothic-evo-03` | words=769, questions=13, types=4 | OK |
| reading | `rd-chocolate-04` | words=799, questions=13, types=4 | OK |
| reading | `rd-ai-evo-05` | words=638, questions=13, types=3 | OK |
| reading | `rd-egypt-06` | words=706, questions=13, types=4 | OK |
| reading | `rd-sleep-07` | words=604, questions=13, types=3 | OK |
| reading | `rd-can-gio-mangrove-08` | words=718, questions=14, types=4 | OK |
| reading | `rd-pavement-economy-09` | words=732, questions=14, types=4 | OK |
| reading | `rd-mekong-subsidence-10` | words=729, questions=13, types=4 | OK |
| reading | `rd-green-roofs-11` | words=686, questions=14, types=5 | OK |
| reading | `rd-wayfinding-12` | words=642, questions=13, types=4 | OK |
| reading | `rd-silk-13` | words=624, questions=13, types=5 | OK |
| reading | `rd-oc-eo-trade-14` | words=786, questions=13, types=3 | OK |
| reading | `rd-seaweed-bioplastic-16` | words=716, questions=13, types=3 | OK |
| reading | `rd-bilingual-brain-15` | words=752, questions=14, types=3 | OK |
| reading | `rd-gig-economy-17` | words=698, questions=13, types=3 | OK |
| reading | `rd-honeybee-dance-18` | words=762, questions=13, types=3 | OK |
| reading | `rd-typhoon-forecasting-19` | words=688, questions=14, types=3 | OK |
| listening | `ls-teens-english` | words=677, questions=10, types=3 | OK |
| listening | `ls-cooking-class` | words=552, questions=10, types=1 | OK |
| listening | `ls-river-volunteers` | words=536, questions=10, types=1 | OK |
| listening | `ls-metro-project` | words=603, questions=10, types=2 | OK |
| listening | `ls-urban-heat` | words=606, questions=10, types=1 | OK |
| listening | `ls-campus-bikes` | words=454, questions=10, types=4 | OK |
| listening | `ls-language-course` | words=624, questions=10, types=2 | OK |
| listening | `ls-library-reopening` | words=658, questions=10, types=3 | OK |
| listening | `ls-lotus-biomimicry` | words=622, questions=10, types=1 | OK |
| listening | `ls-sports-centre` | words=548, questions=10, types=2 | OK |
| listening | `ls-farm-stay` | words=621, questions=10, types=3 | OK |
| listening | `ls-canteen-waste` | words=609, questions=10, types=3 | OK |
| listening | `ls-bamboo-building` | words=623, questions=10, types=1 | OK |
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
| writing | `wt1-mangrove-propagule-life-cycle` | task=task1, type=process_diagram | OK |
| writing | `wt1-cassava-starch-production` | task=task1, type=process_diagram | OK |
| writing | `wt1-marlow-bay-waterfront-change` | task=task1, type=map | OK |
| writing | `wt1-riverside-park-proposed-plan` | task=task1, type=map | OK |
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
- Paper 2 (ready): complete
- Paper 3 (ready): complete
