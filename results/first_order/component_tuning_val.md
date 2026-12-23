# Component tuning on validation users (first_order)

16,497 validation users, 60,389 queries. Each step keeps the highest Recall@10 on its own stages (ties keep the earlier row; the first row of each step is the 6 Oct setting).

## Step 1 basket

| setting                      | scope      |   n_queries |   Recall@10 |   NDCG@10 |   HR@10 |   Recall_rep@10 |   Recall_expl@10 |   Recall@20 |   Coverage@10 | chosen   |
|:-----------------------------|:-----------|------------:|------------:|----------:|--------:|----------------:|-----------------:|------------:|--------------:|:---------|
| ItemCooc[count]              | stages 1-3 |       43892 |      0.0785 |    0.0921 |  0.4288 |          0.1087 |           0.0353 |      0.1143 |        0.1142 |          |
| ItemCooc[cosine]             | stages 1-3 |       43892 |      0.0659 |    0.0731 |  0.3432 |          0.0851 |           0.0328 |      0.0981 |        0.5721 |          |
| ItemCooc[conditional]        | stages 1-3 |       43892 |      0.0815 |    0.0949 |  0.4375 |          0.1119 |           0.0368 |      0.1186 |        0.1318 | yes      |
| ItemCooc[conditional,b=0.25] | stages 1-3 |       43892 |      0.0802 |    0.0916 |  0.4215 |          0.1071 |           0.0377 |      0.1164 |        0.3918 |          |
| ItemCooc[conditional,b=0.5]  | stages 1-3 |       43892 |      0.0592 |    0.0646 |  0.3060 |          0.0755 |           0.0291 |      0.0884 |        0.6376 |          |

## Step 2 onboarding

| setting                    | scope   |   n_queries |   Recall@10 |   NDCG@10 |   HR@10 |   Recall_rep@10 |   Recall_expl@10 |   Recall@20 |   Coverage@10 | chosen   |
|:---------------------------|:--------|------------:|------------:|----------:|--------:|----------------:|-----------------:|------------:|--------------:|:---------|
| GlobalPop[all] (reference) | stage 0 |       16497 |      0.0685 |    0.0928 |  0.4435 |          0.0960 |           0.0307 |      0.0937 |        0.0002 |          |
| dept 1 / aisle 0.6         | stage 0 |       16497 |      0.0773 |    0.0916 |  0.4480 |          0.1115 |           0.0232 |      0.1153 |        0.0086 |          |
| dept 0.6 / aisle 0.6       | stage 0 |       16497 |      0.0791 |    0.0943 |  0.4537 |          0.1143 |           0.0226 |      0.1203 |        0.0106 |          |
| dept 0.3 / aisle 0.6       | stage 0 |       16497 |      0.0824 |    0.0947 |  0.4617 |          0.1192 |           0.0224 |      0.1240 |        0.0131 |          |
| dept 0.2 / aisle 0.6       | stage 0 |       16497 |      0.0838 |    0.0954 |  0.4671 |          0.1222 |           0.0221 |      0.1258 |        0.0150 | yes      |
| dept 0.1 / aisle 0.6       | stage 0 |       16497 |      0.0833 |    0.0945 |  0.4628 |          0.1217 |           0.0209 |      0.1268 |        0.0159 |          |
| dept 0.05 / aisle 0.6      | stage 0 |       16497 |      0.0816 |    0.0933 |  0.4581 |          0.1200 |           0.0200 |      0.1270 |        0.0167 |          |
| dept 0 / aisle 0.6         | stage 0 |       16497 |      0.0812 |    0.0927 |  0.4563 |          0.1193 |           0.0198 |      0.1269 |        0.0167 |          |

## Step 3 boost

| setting                         | scope      |   n_queries |   Recall@10 |   NDCG@10 |   HR@10 |   Recall_rep@10 |   Recall_expl@10 |   Recall@20 |   Coverage@10 | chosen   |
|:--------------------------------|:-----------|------------:|------------:|----------:|--------:|----------------:|-----------------:|------------:|--------------:|:---------|
| no boost                        | stages 1-3 |       43892 |      0.0815 |    0.0949 |  0.4375 |          0.1119 |           0.0368 |      0.1186 |        0.1318 |          |
| OnboardingBoost[g=0.5,dept=1]   | stages 1-3 |       43892 |      0.0852 |    0.0986 |  0.4490 |          0.1185 |           0.0371 |      0.1249 |        0.1279 |          |
| OnboardingBoost[g=0.5,dept=0.1] | stages 1-3 |       43892 |      0.0851 |    0.0983 |  0.4485 |          0.1183 |           0.0371 |      0.1251 |        0.1278 |          |
| OnboardingBoost[g=0.5,dept=0]   | stages 1-3 |       43892 |      0.0850 |    0.0983 |  0.4484 |          0.1182 |           0.0371 |      0.1250 |        0.1284 |          |
| OnboardingBoost[g=1,dept=1]     | stages 1-3 |       43892 |      0.0863 |    0.0996 |  0.4522 |          0.1208 |           0.0366 |      0.1263 |        0.1319 |          |
| OnboardingBoost[g=1,dept=0.1]   | stages 1-3 |       43892 |      0.0863 |    0.0996 |  0.4519 |          0.1208 |           0.0368 |      0.1274 |        0.1295 |          |
| OnboardingBoost[g=1,dept=0]     | stages 1-3 |       43892 |      0.0862 |    0.0995 |  0.4511 |          0.1207 |           0.0368 |      0.1274 |        0.1297 |          |
| OnboardingBoost[g=2,dept=1]     | stages 1-3 |       43892 |      0.0869 |    0.1004 |  0.4542 |          0.1224 |           0.0359 |      0.1272 |        0.1378 |          |
| OnboardingBoost[g=2,dept=0.1]   | stages 1-3 |       43892 |      0.0869 |    0.1002 |  0.4537 |          0.1231 |           0.0354 |      0.1288 |        0.1370 |          |
| OnboardingBoost[g=2,dept=0]     | stages 1-3 |       43892 |      0.0868 |    0.1001 |  0.4529 |          0.1229 |           0.0353 |      0.1286 |        0.1372 |          |
| OnboardingBoost[g=4,dept=1]     | stages 1-3 |       43892 |      0.0870 |    0.1005 |  0.4535 |          0.1229 |           0.0353 |      0.1275 |        0.1432 |          |
| OnboardingBoost[g=4,dept=0.1]   | stages 1-3 |       43892 |      0.0872 |    0.1005 |  0.4535 |          0.1246 |           0.0341 |      0.1283 |        0.1456 | yes      |
| OnboardingBoost[g=4,dept=0]     | stages 1-3 |       43892 |      0.0870 |    0.1002 |  0.4525 |          0.1244 |           0.0338 |      0.1278 |        0.1459 |          |

## Step 4 check

| setting                      | scope      |   n_queries |   Recall@10 |   NDCG@10 |   HR@10 |   Recall_rep@10 |   Recall_expl@10 |   Recall@20 |   Coverage@10 | chosen   |
|:-----------------------------|:-----------|------------:|------------:|----------:|--------:|----------------:|-----------------:|------------:|--------------:|:---------|
| 6 Oct hybrid (tuned_2way)    | all stages |       60389 |      0.0782 |    0.0920 |  0.4340 |          0.1095 |           0.0320 |      0.1146 |        0.1160 |          |
| tuned components, no boost   | all stages |       60389 |      0.0821 |    0.0950 |  0.4456 |          0.1148 |           0.0328 |      0.1206 |        0.1360 |          |
| tuned components + boost     | all stages |       60389 |      0.0863 |    0.0991 |  0.4572 |          0.1239 |           0.0308 |      0.1277 |        0.1499 |          |
| tuned co-occurrence baseline | all stages |       60389 |      0.0779 |    0.0943 |  0.4391 |          0.1074 |           0.0352 |      0.1118 |        0.1318 |          |

## Chosen settings

```
{'onboarding_kwargs': {'dept_weight': 0.2, 'aisle_weight': 0.6}, 'cooc_kwargs': {'weighting': 'conditional', 'pop_damping': 0.0}, 'boost_kwargs': {'gamma': 4.0, 'dept_share': 0.1}}
```
