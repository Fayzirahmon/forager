| family         | config                                             |   n_queries |   Recall@10 |   NDCG@10 |   Recall_rep@10 |   Recall_expl@10 |   Recall@20 |
|:---------------|:---------------------------------------------------|------------:|------------:|----------:|----------------:|-----------------:|------------:|
| ref            | tuned_2way (no content)                            |       18342 |      0.0772 |    0.0912 |          0.1083 |           0.0303 |      0.1128 |
| A internal     | content alone: default (text 1, aisle .5, dept .2) |       18342 |      0.0238 |    0.0276 |          0.0339 |           0.0087 |      0.0365 |
| A internal     | content alone: text only                           |       18342 |      0.0235 |    0.0273 |          0.0339 |           0.0086 |      0.0358 |
| A internal     | content alone: text heavy (1, .1, 0)               |       18342 |      0.0235 |    0.0272 |          0.0337 |           0.0085 |      0.0357 |
| A internal     | content alone: category heavy (.3, 1, .5)          |       18342 |      0.0238 |    0.0276 |          0.0341 |           0.0083 |      0.0368 |
| A internal     | content alone: dept heavy (.3, .3, 1)              |       18342 |      0.0238 |    0.0276 |          0.0341 |           0.0083 |      0.0368 |
| A internal     | content alone: default, vocab 20k                  |       18342 |      0.0240 |    0.0278 |          0.0343 |           0.0089 |      0.0373 |
| C structural   | content alone: x popularity                        |       18342 |      0.0294 |    0.0328 |          0.0401 |           0.0128 |      0.0457 |
| C structural   | content alone: cross-aisle only                    |       18342 |      0.0247 |    0.0283 |          0.0362 |           0.0082 |      0.0389 |
| C structural   | content alone: cross-aisle x popularity            |       18342 |      0.0259 |    0.0300 |          0.0375 |           0.0091 |      0.0405 |
| B small weight | basket 1.0 + 0.02 x [default, vocab 20k]           |       18342 |      0.0773 |    0.0912 |          0.1083 |           0.0303 |      0.1128 |
| B small weight | basket 1.0 + 0.05 x [default, vocab 20k]           |       18342 |      0.0772 |    0.0912 |          0.1082 |           0.0303 |      0.1125 |
| B small weight | basket 1.0 + 0.1 x [default, vocab 20k]            |       18342 |      0.0770 |    0.0910 |          0.1080 |           0.0303 |      0.1108 |
| B small weight | basket 1.0 + 0.2 x [default, vocab 20k]            |       18342 |      0.0741 |    0.0886 |          0.1044 |           0.0288 |      0.1067 |
| B small weight | basket 1.0 + 0.02 x [x popularity]                 |       18342 |      0.0773 |    0.0913 |          0.1083 |           0.0304 |      0.1127 |
| B small weight | basket 1.0 + 0.05 x [x popularity]                 |       18342 |      0.0773 |    0.0913 |          0.1082 |           0.0305 |      0.1125 |
| B small weight | basket 1.0 + 0.1 x [x popularity]                  |       18342 |      0.0768 |    0.0909 |          0.1076 |           0.0304 |      0.1109 |
| B small weight | basket 1.0 + 0.2 x [x popularity]                  |       18342 |      0.0747 |    0.0889 |          0.1050 |           0.0293 |      0.1077 |