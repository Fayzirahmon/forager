# Component tuning on validation users (masked_last)

16,497 validation users, 60,728 queries. Each step keeps the highest Recall@10 on its own stages (ties keep the earlier row; the first row of each step is the 6 Oct setting).

## Step 1 basket

| setting                      | scope      |   n_queries |   Recall@10 |   NDCG@10 |   HR@10 |   Recall_rep@10 |   Recall_expl@10 |   Recall@20 |   Coverage@10 | chosen   |
|:-----------------------------|:-----------|------------:|------------:|----------:|--------:|----------------:|-----------------:|------------:|--------------:|:---------|
| ItemCooc[count]              | stages 1-3 |       44231 |      0.0807 |    0.0977 |  0.4446 |          0.1117 |           0.0409 |      0.1198 |        0.1197 |          |
| ItemCooc[cosine]             | stages 1-3 |       44231 |      0.0685 |    0.0778 |  0.3615 |          0.0892 |           0.0376 |      0.1026 |        0.5800 |          |
| ItemCooc[conditional]        | stages 1-3 |       44231 |      0.0836 |    0.1001 |  0.4544 |          0.1144 |           0.0430 |      0.1239 |        0.1369 | yes      |
| ItemCooc[conditional,b=0.25] | stages 1-3 |       44231 |      0.0833 |    0.0966 |  0.4365 |          0.1114 |           0.0438 |      0.1211 |        0.4044 |          |
| ItemCooc[conditional,b=0.5]  | stages 1-3 |       44231 |      0.0612 |    0.0681 |  0.3180 |          0.0783 |           0.0338 |      0.0918 |        0.6437 |          |

## Step 2 onboarding

| setting                    | scope   |   n_queries |   Recall@10 |   NDCG@10 |   HR@10 |   Recall_rep@10 |   Recall_expl@10 |   Recall@20 |   Coverage@10 | chosen   |
|:---------------------------|:--------|------------:|------------:|----------:|--------:|----------------:|-----------------:|------------:|--------------:|:---------|
| GlobalPop[all] (reference) | stage 0 |       16497 |      0.0694 |    0.0969 |  0.4594 |          0.0982 |           0.0313 |      0.0954 |        0.0002 |          |
| dept 1 / aisle 0.6         | stage 0 |       16497 |      0.0746 |    0.0924 |  0.4549 |          0.1074 |           0.0232 |      0.1140 |        0.0086 |          |
| dept 0.6 / aisle 0.6       | stage 0 |       16497 |      0.0761 |    0.0949 |  0.4609 |          0.1107 |           0.0225 |      0.1183 |        0.0106 |          |
| dept 0.3 / aisle 0.6       | stage 0 |       16497 |      0.0789 |    0.0952 |  0.4667 |          0.1152 |           0.0226 |      0.1213 |        0.0130 |          |
| dept 0.2 / aisle 0.6       | stage 0 |       16497 |      0.0808 |    0.0961 |  0.4724 |          0.1189 |           0.0225 |      0.1225 |        0.0150 | yes      |
| dept 0.1 / aisle 0.6       | stage 0 |       16497 |      0.0803 |    0.0952 |  0.4690 |          0.1185 |           0.0215 |      0.1234 |        0.0159 |          |
| dept 0.05 / aisle 0.6      | stage 0 |       16497 |      0.0789 |    0.0940 |  0.4623 |          0.1166 |           0.0207 |      0.1231 |        0.0167 |          |
| dept 0 / aisle 0.6         | stage 0 |       16497 |      0.0783 |    0.0932 |  0.4592 |          0.1159 |           0.0207 |      0.1230 |        0.0168 |          |

## Step 3 boost

| setting                         | scope      |   n_queries |   Recall@10 |   NDCG@10 |   HR@10 |   Recall_rep@10 |   Recall_expl@10 |   Recall@20 |   Coverage@10 | chosen   |
|:--------------------------------|:-----------|------------:|------------:|----------:|--------:|----------------:|-----------------:|------------:|--------------:|:---------|
| no boost                        | stages 1-3 |       44231 |      0.0836 |    0.1001 |  0.4544 |          0.1144 |           0.0430 |      0.1239 |        0.1369 |          |
| OnboardingBoost[g=0.5,dept=1]   | stages 1-3 |       44231 |      0.0877 |    0.1039 |  0.4666 |          0.1222 |           0.0428 |      0.1294 |        0.1331 |          |
| OnboardingBoost[g=0.5,dept=0.1] | stages 1-3 |       44231 |      0.0873 |    0.1036 |  0.4652 |          0.1219 |           0.0426 |      0.1290 |        0.1335 |          |
| OnboardingBoost[g=0.5,dept=0]   | stages 1-3 |       44231 |      0.0872 |    0.1035 |  0.4650 |          0.1217 |           0.0426 |      0.1289 |        0.1346 |          |
| OnboardingBoost[g=1,dept=1]     | stages 1-3 |       44231 |      0.0888 |    0.1048 |  0.4687 |          0.1246 |           0.0421 |      0.1303 |        0.1368 |          |
| OnboardingBoost[g=1,dept=0.1]   | stages 1-3 |       44231 |      0.0887 |    0.1048 |  0.4680 |          0.1250 |           0.0417 |      0.1309 |        0.1351 |          |
| OnboardingBoost[g=1,dept=0]     | stages 1-3 |       44231 |      0.0884 |    0.1047 |  0.4676 |          0.1248 |           0.0416 |      0.1307 |        0.1359 |          |
| OnboardingBoost[g=2,dept=1]     | stages 1-3 |       44231 |      0.0893 |    0.1053 |  0.4697 |          0.1264 |           0.0411 |      0.1309 |        0.1430 | yes      |
| OnboardingBoost[g=2,dept=0.1]   | stages 1-3 |       44231 |      0.0893 |    0.1054 |  0.4677 |          0.1271 |           0.0401 |      0.1314 |        0.1413 |          |
| OnboardingBoost[g=2,dept=0]     | stages 1-3 |       44231 |      0.0889 |    0.1052 |  0.4669 |          0.1268 |           0.0397 |      0.1310 |        0.1417 |          |
| OnboardingBoost[g=4,dept=1]     | stages 1-3 |       44231 |      0.0891 |    0.1051 |  0.4677 |          0.1272 |           0.0400 |      0.1309 |        0.1484 |          |
| OnboardingBoost[g=4,dept=0.1]   | stages 1-3 |       44231 |      0.0889 |    0.1053 |  0.4658 |          0.1280 |           0.0384 |      0.1309 |        0.1501 |          |
| OnboardingBoost[g=4,dept=0]     | stages 1-3 |       44231 |      0.0887 |    0.1050 |  0.4652 |          0.1280 |           0.0382 |      0.1303 |        0.1505 |          |

## Step 4 check

| setting                      | scope      |   n_queries |   Recall@10 |   NDCG@10 |   HR@10 |   Recall_rep@10 |   Recall_expl@10 |   Recall@20 |   Coverage@10 | chosen   |
|:-----------------------------|:-----------|------------:|------------:|----------:|--------:|----------------:|-----------------:|------------:|--------------:|:---------|
| 6 Oct hybrid (tuned_2way)    | all stages |       60728 |      0.0790 |    0.0963 |  0.4474 |          0.1105 |           0.0361 |      0.1182 |        0.1216 |          |
| tuned components, no boost   | all stages |       60728 |      0.0828 |    0.0990 |  0.4593 |          0.1157 |           0.0374 |      0.1235 |        0.1410 |          |
| tuned components + boost     | all stages |       60728 |      0.0870 |    0.1028 |  0.4704 |          0.1243 |           0.0361 |      0.1286 |        0.1472 |          |
| tuned co-occurrence baseline | all stages |       60728 |      0.0797 |    0.0993 |  0.4558 |          0.1099 |           0.0398 |      0.1162 |        0.1369 |          |

## Chosen settings

```
{'onboarding_kwargs': {'dept_weight': 0.2, 'aisle_weight': 0.6}, 'cooc_kwargs': {'weighting': 'conditional', 'pop_damping': 0.0}, 'boost_kwargs': {'gamma': 2.0, 'dept_share': 1.0}}
```
