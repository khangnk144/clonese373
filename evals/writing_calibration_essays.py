"""TEST ONLY synthetic essays for calibrating the relevance thresholds with the real embedder.

Written for this repository, no real learners. On-topic essays are deliberately PARAPHRASED
(they avoid repeating the bank's label words) and each item has a specific and a generic one.
Short on purpose (about 60-90 words): the shorter the essay, the harder the relevance call.
"""

ON_TOPIC = {
    # ---- Task 1 ----
    "wt1-da-nang-study-spaces": {
        "specific": (
            "The graph tracks how many evening visitors a learning centre in Da Nang received "
            "between 2022 and 2026, split into silent reading, teamwork and computer zones. The "
            "silent reading zone was always the busiest and almost doubled, from about 420 to 780 "
            "monthly visits. The teamwork zone grew steadily too, finishing at 510. Only the "
            "computer zone lost ground: after a small rise in 2023 its numbers dropped to 140."),
        "generic": (
            "The chart illustrates changes over five years in the number of people using "
            "different parts of a centre. Overall, two categories rose consistently while one "
            "fell after a short increase. The largest category started at over four hundred and "
            "ended close to eight hundred, and the smallest finished lower than it started. The "
            "differences between the categories became bigger over time."),
    },
    "wt1-hoi-an-craft-materials": {
        "specific": (
            "The three pie charts compare how a Hoi An workshop spent its money on supplies in "
            "2022, 2024 and 2026. Spending on clay shrank from 40% to 30%, and fabric also fell, "
            "from 30% to 25%. In contrast, the share for timber climbed from 20% to 35%, which "
            "made it the largest by 2026. Recycled paper stayed small at around 10%."),
        "generic": (
            "The pie charts show how a business divided its spending among four categories in "
            "three different years. Overall, the biggest category lost importance, while another "
            "category gained and became the leading one by the final year. The smallest category "
            "stayed almost the same throughout, at roughly one tenth of the total."),
    },
    "wt1-ho-chi-minh-city-parcel-waits": {
        "specific": (
            "The table gives the average number of minutes residents of four apartment blocks "
            "in Ho Chi Minh City waited to pick up parcels from 2023 to 2026. Blocks A, B and D "
            "saw waits fall, A from 12 to 6 minutes and D from 15 to 7, whereas block C went the "
            "other way, rising from 6 to 9. By 2026 block B had the shortest wait, at 5 minutes."),
        "generic": (
            "The table compares waiting times at four locations over four years. In general, "
            "most locations became quicker over time, with the longest wait at the start reduced "
            "by more than half. One location was an exception because its figure increased "
            "steadily, so that it ended with the longest wait of all."),
    },
    # ---- Task 2 ----
    "wt2-university-peer-feedback": {
        "specific": (
            "I partly agree. Letting undergraduates read and comment on one another's essays "
            "during lessons builds critical thinking, and fellow learners often explain problems "
            "in simpler terms than lecturers do. However, lecturers must still present fresh "
            "content, otherwise there would be little to write about. A sensible balance would "
            "be one feedback session per week."),
        "generic": (
            "Students who edit each other's drafts in lessons become better writers because "
            "they notice weaknesses in someone else's text and then see them in their own. "
            "Nevertheless, I do not think this should replace explanations from instructors, "
            "who know the subject best. Colleges should therefore give a limited part of each "
            "session to this activity."),
    },
    "wt2-returnable-plant-pots": {
        "specific": (
            "Charging customers a refundable fee for reusable containers encourages people to "
            "bring them back, which reduces waste and saves shops money on new packaging. On the "
            "downside, some buyers dislike paying extra at the till, and staff must store, "
            "clean and count the returned items. In my view the benefits outweigh the "
            "inconvenience if the process is simple."),
        "generic": (
            "Deposit schemes for plastic containers sold with garden plants have both benefits "
            "and drawbacks. Customers get their money back and help the environment, but they "
            "may forget to return the containers or find the extra charge annoying. Businesses "
            "gain loyal visitors, though handling returns takes space and time."),
    },
    "wt2-bus-seat-reservations": {
        "specific": (
            "Many commuters like booking a place beforehand because they are sure of a "
            "comfortable journey, especially on long routes or with luggage. Those without "
            "tickets may have fewer choices and might have to stand if the vehicle is crowded, "
            "but keeping some places for walk-up travellers is fair and flexible."),
        "generic": (
            "Securing a seat before departure removes anxiety about standing for hours, so "
            "families and elderly travellers often prefer it. Passengers who turn up without a "
            "reservation can be disadvantaged when few spaces are left; however, a mixed system "
            "helps people whose plans change suddenly."),
    },
}

# Unrelated to every bank item (checked against all six items of the matching task).
OFF_TOPIC = {
    "fancy": (
        "The ineffable splendour of alpine glaciers has captivated explorers for centuries, and "
        "their crystalline architecture remains one of the planet's most remarkable phenomena. "
        "Beneath the shimmering surface, meltwater carves labyrinthine channels, while "
        "tempestuous winds sculpt ephemeral ridges. Such majestic wilderness deserves reverent "
        "stewardship, lest future generations inherit only a barren and desolate landscape."),
    "mundane": (
        "Last weekend I cooked noodles with my cousins and we walked along the beach. The "
        "weather was warm, we bought ice cream and took many photos before going home by taxi. "
        "It was a relaxing day and I hope to repeat it next month with the whole family."),
    "policy": (
        "Governments should invest more in renewable energy because fossil fuels damage the "
        "atmosphere. Solar panels and wind farms create jobs and lower electricity bills in the "
        "long term. Although installation is expensive, the environmental benefits justify "
        "public spending, and citizens should also reduce their own consumption."),
}
