| family         | config                                             |   n_queries |   Recall@10 |   NDCG@10 |   Recall_rep@10 |   Recall_expl@10 |   Recall@20 |
|:---------------|:---------------------------------------------------|------------:|------------:|----------:|----------------:|-----------------:|------------:|
| ref            | tuned_2way (no content)                            |       18483 |      0.0802 |    0.0972 |          0.1116 |           0.0365 |      0.1199 |
| A internal     | content alone: default (text 1, aisle .5, dept .2) |       18483 |      0.0240 |    0.0282 |          0.0329 |           0.0091 |      0.0370 |
| A internal     | content alone: text only                           |       18483 |      0.0237 |    0.0278 |          0.0328 |           0.0087 |      0.0363 |
| A internal     | content alone: text heavy (1, .1, 0)               |       18483 |      0.0236 |    0.0278 |          0.0326 |           0.0087 |      0.0360 |
| A internal     | content alone: category heavy (.3, 1, .5)          |       18483 |      0.0243 |    0.0282 |          0.0333 |           0.0092 |      0.0374 |
| A internal     | content alone: dept heavy (.3, .3, 1)              |       18483 |      0.0243 |    0.0282 |          0.0332 |           0.0092 |      0.0373 |
| A internal     | content alone: default, vocab 20k                  |       18483 |      0.0241 |    0.0282 |          0.0333 |           0.0090 |      0.0373 |
| C structural   | content alone: x popularity                        |       18483 |      0.0388 |    0.0465 |          0.0505 |           0.0177 |      0.0574 |
| C structural   | content alone: cross-aisle only                    |       18483 |      0.0574 |    0.0718 |          0.0831 |           0.0249 |      0.0848 |
| C structural   | content alone: cross-aisle x popularity            |       18483 |      0.0585 |    0.0730 |          0.0841 |           0.0258 |      0.0860 |
| B small weight | basket 1.0 + 0.02 x [category heavy (.3, 1, .5)]   |       18483 |      0.0802 |    0.0972 |          0.1116 |           0.0364 |      0.1199 |
| B small weight | basket 1.0 + 0.05 x [category heavy (.3, 1, .5)]   |       18483 |      0.0803 |    0.0972 |          0.1117 |           0.0365 |      0.1198 |
| B small weight | basket 1.0 + 0.1 x [category heavy (.3, 1, .5)]    |       18483 |      0.0803 |    0.0971 |          0.1114 |           0.0365 |      0.1175 |
| B small weight | basket 1.0 + 0.2 x [category heavy (.3, 1, .5)]    |       18483 |      0.0771 |    0.0943 |          0.1073 |           0.0342 |      0.1125 |
| B small weight | basket 1.0 + 0.02 x [cross-aisle x popularity]     |       18483 |      0.0802 |    0.0972 |          0.1116 |           0.0365 |      0.1199 |
| B small weight | basket 1.0 + 0.05 x [cross-aisle x popularity]     |       18483 |      0.0802 |    0.0972 |          0.1115 |           0.0365 |      0.1198 |
| B small weight | basket 1.0 + 0.1 x [cross-aisle x popularity]      |       18483 |      0.0800 |    0.0971 |          0.1112 |           0.0365 |      0.1193 |
| B small weight | basket 1.0 + 0.2 x [cross-aisle x popularity]      |       18483 |      0.0797 |    0.0967 |          0.1108 |           0.0363 |      0.1184 |