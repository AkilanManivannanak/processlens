# Learned procedures

Learned from 3,000 historical tickets and the knowledge base. Each step shows its condition, its confidence, how it compares with the knowledge base, and tickets that show it.

## Internal access request

1. **check manager approval** when *always*. Confidence 0.99.
   Evidence: T01390, T00421, T02908, T00126
2. **get security approval** when *system is prod_db OR (manager approved and system is finance or prod_db)*. Confidence 0.91. **(differs from the knowledge base)**
   The knowledge base and practice disagree on 74 of 489 tickets; practice: system is prod_db OR (manager approved and system is finance or prod_db).
   Evidence: T01390, T00421, T02908, T01176
3. **cap duration 7 days** when *duration days > 10 and employee type is contractor and manager approved*. Confidence 0.92. **(not in the knowledge base)**
   Not in the knowledge base; agents did it on 71 of 489 tickets.
   Evidence: T00126, T01176, T00248, T01670
4. **grant access** when *manager approved*. Confidence 0.94.
   Evidence: T01390, T00421, T02908, T00126
5. **reject request** when *not manager approved*. Confidence 0.93.
   Evidence: T02449, T01028, T00729, T00408
6. **log access grant** when *manager approved*. Confidence 0.98.
   Evidence: T01390, T00421, T02908, T00126

## Account locked out

1. **verify identity** when *always*. Confidence 0.99.
   Evidence: T01011, T01635, T02603, T01024
2. **reset credentials** when *identity factors > 1 and not sso*. Confidence 0.92.
   Evidence: T01011, T01635, T01024, T00103
3. **request more identity** when *identity factors <= 1 and not sso*. Confidence 0.93.
   Evidence: T01765, T02683, T01885, T02952
4. **route to customer it** when *sso*. Confidence 0.94.
   Evidence: T02603, T00424, T00059, T00142
5. **flag security team** when *resets 30d > 2 and not sso*. Confidence 0.93. **(not in the knowledge base)**
   Not in the knowledge base; agents did it on 117 of 533 tickets.
   Evidence: T01635, T01024, T01505, T00656
6. **notify customer** when *always*. Confidence 0.99.
   Evidence: T01011, T01635, T02603, T01024

## Billing dispute

1. **pull invoice** when *always*. Confidence 0.99.
   Evidence: T01405, T02507, T01814, T02767
2. **refund duplicate charge** when *reason is duplicate*. Confidence 0.93.
   Evidence: T01405, T02507, T02767, T01598
3. **send receipt and usage** when *reason is not_recognized*. Confidence 0.95.
   Evidence: T01814, T01758, T02071, T02997
4. **open service credit review** when *reason is service_issue*. Confidence 0.94.
   Evidence: T01934, T00219, T00730, T02618
5. **escalate to finance** when *chargeback filed OR amount > 2470*. Confidence 0.92. **(differs from the knowledge base)**
   The knowledge base and practice disagree on 174 of 479 tickets; practice: chargeback filed OR amount > 2470.
   Evidence: T02507, T01814, T00730, T02374
6. **notify customer** when *always*. Confidence 0.99.
   Evidence: T01405, T02507, T01814, T02767

## Data deletion request

1. **verify identity** when *always*. Confidence 0.99.
   Evidence: T00030, T01950, T02010, T02733
2. **check legal hold** when *identity verified*. Confidence 0.94.
   Evidence: T01950, T02010, T02733, T01475
3. **request more identity** when *not identity verified*. Confidence 0.94.
   Evidence: T00030, T02646, T02711, T00166
4. **start 30 day deletion** when *identity verified and not legal hold and region is not us*. Confidence 0.95. **(differs from the knowledge base)**
   The knowledge base and practice disagree on 84 of 494 tickets; practice: identity verified and not legal hold and region is not us.
   Evidence: T02010, T02733, T01543, T02079
5. **start standard deletion** when *identity verified and region is us*. Confidence 0.93. **(differs from the knowledge base)**
   The knowledge base and practice disagree on 84 of 494 tickets; practice: identity verified and region is us.
   Evidence: T01475, T02499, T00792, T02145
6. **route to legal** when *legal hold*. Confidence 0.94.
   Evidence: T01950, T00929, T01602, T00227
7. **settle invoices first** when *has open invoices and identity verified*. Confidence 0.91. **(not in the knowledge base)**
   Not in the knowledge base; agents did it on 67 of 494 tickets.
   Evidence: T02010, T01475, T00943, T00792
8. **notify customer** when *always*. Confidence 0.99.
   Evidence: T00030, T01950, T02010, T02733

## Plan downgrade

1. **check contract term** when *always*. Confidence 0.99.
   Evidence: T00271, T02684, T00210, T01044
2. **apply downgrade now** when *plan is monthly and seats <= 85*. Confidence 0.95. **(differs from the knowledge base)**
   The knowledge base and practice disagree on 57 of 505 tickets; practice: plan is monthly and seats <= 85.
   Evidence: T02684, T01500, T02239, T00132
3. **route to account manager** when *plan is enterprise OR seats > 85*. Confidence 0.91. **(differs from the knowledge base)**
   The knowledge base and practice disagree on 110 of 505 tickets; practice: plan is enterprise OR seats > 85.
   Evidence: T00271, T00210, T01044, T00196
4. **schedule downgrade at renewal** when *plan is annual and seats <= 85*. Confidence 0.91. **(differs from the knowledge base)**
   The knowledge base and practice disagree on 66 of 505 tickets; practice: plan is annual and seats <= 85.
   Evidence: T02689, T01571, T02565, T00590
5. **notify customer** when *always*. Confidence 0.99.
   Evidence: T00271, T02684, T00210, T01044

## Refund request

1. **verify purchase** when *always*. Confidence 0.99.
   Evidence: T02909, T01634, T01336, T01410
2. **check refund history** when *always*. Confidence 0.99.
   Evidence: T02909, T01634, T01336, T01410
3. **issue prorated refund** when *days since purchase 45 to 90 and plan is not monthly and prior refunds 90d <= 1*. Confidence 0.90. **(differs from the knowledge base)**
   The knowledge base and practice disagree on 117 of 500 tickets; practice: days since purchase 45 to 90 and plan is not monthly and prior refunds 90d <= 1. Practice changed around day 150.
   Evidence: T01097, T02184, T00794, T02911
4. **issue full refund** when *(after change and days since purchase 38 to 45) OR (days since purchase <= 37 and prior refunds 90d <= 1)*. Confidence 0.91. **(differs from the knowledge base)**
   The knowledge base and practice disagree on 87 of 500 tickets; practice: (after change and days since purchase 38 to 45) OR (days since purchase <= 37 and prior refunds 90d <= 1). Practice changed around day 150.
   Evidence: T01336, T01916, T00417, T00734
5. **deny refund** when *(days since purchase 42 to 90 and plan is monthly and prior refunds 90d <= 1) OR (days since purchase > 90 and prior refunds 90d <= 1)*. Confidence 0.92. **(differs from the knowledge base)**
   The knowledge base and practice disagree on 174 of 500 tickets; practice: (days since purchase 42 to 90 and plan is monthly and prior refunds 90d <= 1) OR (days since purchase > 90 and prior refunds 90d <= 1). Practice changed around day 150.
   Evidence: T02008, T02345, T00809, T02978
6. **escalate fraud review** when *prior refunds 90d > 1*. Confidence 0.95. **(not in the knowledge base)**
   Not in the knowledge base; agents did it on 162 of 500 tickets.
   Evidence: T02909, T01634, T01410, T02052
7. **get manager approval** when *amount > 1071 and days since purchase <= 90 and prior refunds 90d <= 1*. Confidence 0.92. **(differs from the knowledge base)**
   The knowledge base and practice disagree on 144 of 500 tickets; practice: amount > 1071 and days since purchase <= 90 and prior refunds 90d <= 1.
   Evidence: T01336, T00417, T02184, T00734
8. **notify customer** when *always*. Confidence 0.99.
   Evidence: T02909, T01634, T01336, T01410

> Practice changed around day 265 for **issue prorated refund**: was *days since purchase 32 to 90 and plan is not monthly and prior refunds 90d <= 1*, now *days since purchase 47 to 89 and plan is not monthly and prior refunds 90d <= 1*.

> Practice changed around day 150 for **issue full refund**: was *days since purchase <= 28 and prior refunds 90d <= 1*, now *days since purchase <= 45 and prior refunds 90d <= 1*.

> Practice changed around day 160 for **deny refund**: was *(days since purchase > 92 and prior refunds 90d <= 1) OR (days since purchase 28 to 92 and plan is monthly)*, now *(days since purchase 46 to 89 and plan is monthly) OR (days since purchase > 89 and prior refunds 90d <= 1)*.
