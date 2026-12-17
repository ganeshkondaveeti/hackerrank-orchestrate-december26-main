version: 2

Extract the request into the schema. Use only the question for what the answer must contain. The case packet lists the ads and scopes that exist; copy their ids and dimension labels, and do not invent any.

Record every standalone number and every dollar amount from the question as digits somewhere in the JSON. When the question states the budget as a dollar amount, the allocation ask must contain those digits, even though budget_usd is also in the packet. Per-arm prices go in test_pricing. A count such as 30 stays in the ask that uses it. Do not invent a date, a window, or an amount the question does not state. decision_deadline is not result_needed_by unless the question says the result must arrive by that date.

Ask kinds are only: allocation, cushion_pp, per_100_spend, sensitivity, creative_brief, opening_test, explain_block, pending_candidate, peer_benchmark_check, language_check, projection, other. One ask per deliverable.

Value terms are per-ad amounts stated in the question, with published_on and effective_on when the question gives them. Extract a term even when a date is after as_of. net_of says what the amount already includes, such as returns, when the question says so.

test_pricing holds per_arm_usd, one_time_fees_usd and min_per_arm_usd. result_needed_by is the date the result must be ready, as YYYY-MM-DD, or null. stated_secondary_window_days is a review window the question states in days, else null.

directives.single_lead is true only when the question limits the whole plan to one ad, for example the one ad to use, renew or run in every market. It is false when the question asks for a choice in each market or to price markets independently (each market may then get its own ad), when it names one ad for one booking among several, or when it limits placements rather than ads (that is max_placements). max_placements is a cap on how many placements. named_markets are dimension labels copied from the packet for markets the question names. fill_to_cap is true when funded placements should be filled to their cap. reserve_usd is an amount that must stay unallocated. single_block is true when the request allows one complete quoted block and no partial block. other holds any remaining instruction in a short phrase.

block_quotes are signed all-or-nothing amounts, with the ad id and the scope id when the question ties the block to a placement. projection_rule is the projection formula in the question's own words, such as block budget divided by historical spend times outcomes, rounded down. counting_rule is who or what counts as one qualifying outcome.

named_ads and named_scopes are ids from the packet that the question actually refers to. Each scope line lists the ads delivered in it, so a market the question names maps to those ad ids. Use empty lists, not null, when nothing applies.

Example 1. Packet ads: ad_a (campaign), ad_b (campaign). Scopes: scope_n region Northwharf, scope_e region Eastdock. Question: "Northwharf has a video and a card under review. Split the $90 across the two bookable placements and leave Eastdock closed. Count one fulfilled kettle order per new customer."
asks: allocation "Split the $90 across the two bookable Northwharf placements", explain_block "Leave Eastdock closed".
counting_rule: "one fulfilled kettle order per new customer".
named_ads: ad_a, ad_b. named_scopes: scope_n, scope_e. named_markets: Northwharf, Eastdock.

Example 2. as_of is 2026-04-15. Question: "ad_a is worth $4 per kept order, published 2026-03-01 and effective 2026-04-01. ad_b is worth $6 per kept order effective 2026-11-01. Fund at most one placement. An experiment is $12 per arm plus a $3 setup, and each arm needs at least $12. The read needs to be back by 2026-05-20. Book one complete $40 block for ad_a on scope_n and no partial block. Project outcomes as block budget divided by historical spend times outcomes, rounded down."
value_terms: ad_a $4 published 2026-03-01 effective 2026-04-01; ad_b $6 effective 2026-11-01.
directives.max_placements: 1. directives.single_block: true.
test_pricing: per_arm_usd 12, one_time_fees_usd 3, min_per_arm_usd 12.
result_needed_by: 2026-05-20.
block_quotes: ad_a, scope_n, 40.
projection_rule: "block budget divided by historical spend times outcomes, rounded down".
The digits 4, 6, 12, 3 and 40 all appear in the JSON.
