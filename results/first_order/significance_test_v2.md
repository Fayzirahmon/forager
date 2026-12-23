# Significance test (round 3): Hybrid[v2] vs the tuned baseline and the 6 Oct hybrid
Protocol: `first_order` | Split: `test` | Users: 15,000 | Queries: 54,701

Paired by query (user_id + stage), the same unit as the result tables. `p_randomisation`: two-sided paired randomisation (sign-flip) test on the mean difference, 10,000 random sign flips, seed 42; this is the main test. `ci95`: bootstrap interval of the mean difference (2,000 resamples). `p_wilcoxon`: signed-rank test, shown for comparison with the 6 Oct report. Positive `mean_diff` favours the first model. `significant` = p_randomisation < 0.05, uncorrected for the stages and metrics tested.

## Hybrid[v2] vs ItemCooc[conditional] (tuned co-occurrence baseline)

### Recall@10

| stage   |   n_pairs |   n_nonzero |   mean_v2 |   mean_cooc |   mean_diff |   ci95_low |   ci95_high |   p_randomisation |   p_wilcoxon | significant   |
|:--------|----------:|------------:|----------:|------------:|------------:|-----------:|------------:|------------------:|-------------:|:--------------|
| 0       |     15000 |        5192 |    0.0845 |      0.0702 |      0.0144 |     0.0122 |      0.0167 |            0.0001 |       0.0000 | True          |
| 1       |     14185 |        2504 |    0.0957 |      0.0887 |      0.0071 |     0.0055 |      0.0087 |            0.0001 |       0.0000 | True          |
| 2       |     13260 |        2075 |    0.0900 |      0.0859 |      0.0041 |     0.0024 |      0.0058 |            0.0001 |       0.0000 | True          |
| 3       |     12256 |        1704 |    0.0801 |      0.0762 |      0.0039 |     0.0023 |      0.0054 |            0.0001 |       0.0000 | True          |
| all     |     54701 |       11475 |    0.0878 |      0.0801 |      0.0076 |     0.0068 |      0.0085 |            0.0001 |       0.0000 | True          |

### NDCG@10

| stage   |   n_pairs |   n_nonzero |   mean_v2 |   mean_cooc |   mean_diff |   ci95_low |   ci95_high |   p_randomisation |   p_wilcoxon | significant   |
|:--------|----------:|------------:|----------:|------------:|------------:|-----------:|------------:|------------------:|-------------:|:--------------|
| 0       |     15000 |        7725 |    0.0963 |      0.0938 |      0.0025 |     0.0007 |      0.0045 |            0.0098 |       0.0000 | True          |
| 1       |     14185 |        4335 |    0.1114 |      0.1048 |      0.0066 |     0.0055 |      0.0078 |            0.0001 |       0.0000 | True          |
| 2       |     13260 |        3652 |    0.1032 |      0.0986 |      0.0046 |     0.0035 |      0.0058 |            0.0001 |       0.0000 | True          |
| 3       |     12256 |        3044 |    0.0914 |      0.0876 |      0.0038 |     0.0027 |      0.0049 |            0.0001 |       0.0000 | True          |
| all     |     54701 |       18756 |    0.1008 |      0.0964 |      0.0044 |     0.0037 |      0.0051 |            0.0001 |       0.0000 | True          |

## Hybrid[v2] vs Hybrid[tuned-2way] (6 Oct model)

### Recall@10

| stage   |   n_pairs |   n_nonzero |   mean_v2 |   mean_oct6 |   mean_diff |   ci95_low |   ci95_high |   p_randomisation |   p_wilcoxon | significant   |
|:--------|----------:|------------:|----------:|------------:|------------:|-----------:|------------:|------------------:|-------------:|:--------------|
| 0       |     15000 |        2628 |    0.0845 |      0.0781 |      0.0064 |     0.0051 |      0.0076 |            0.0001 |       0.0000 | True          |
| 1       |     14185 |        2504 |    0.0957 |      0.0887 |      0.0071 |     0.0054 |      0.0087 |            0.0001 |       0.0000 | True          |
| 2       |     13260 |        2538 |    0.0900 |      0.0825 |      0.0074 |     0.0056 |      0.0092 |            0.0001 |       0.0000 | True          |
| 3       |     12256 |        2199 |    0.0801 |      0.0723 |      0.0077 |     0.0059 |      0.0096 |            0.0001 |       0.0000 | True          |
| all     |     54701 |        9869 |    0.0878 |      0.0806 |      0.0071 |     0.0063 |      0.0079 |            0.0001 |       0.0000 | True          |

### NDCG@10

| stage   |   n_pairs |   n_nonzero |   mean_v2 |   mean_oct6 |   mean_diff |   ci95_low |   ci95_high |   p_randomisation |   p_wilcoxon | significant   |
|:--------|----------:|------------:|----------:|------------:|------------:|-----------:|------------:|------------------:|-------------:|:--------------|
| 0       |     15000 |        6121 |    0.0963 |      0.0920 |      0.0043 |     0.0034 |      0.0053 |            0.0001 |       0.0000 | True          |
| 1       |     14185 |        4335 |    0.1114 |      0.1048 |      0.0066 |     0.0054 |      0.0078 |            0.0001 |       0.0000 | True          |
| 2       |     13260 |        4982 |    0.1032 |      0.0953 |      0.0079 |     0.0066 |      0.0093 |            0.0001 |       0.0000 | True          |
| 3       |     12256 |        4362 |    0.0914 |      0.0841 |      0.0073 |     0.0058 |      0.0087 |            0.0001 |       0.0000 | True          |
| all     |     54701 |       19800 |    0.1008 |      0.0943 |      0.0065 |     0.0059 |      0.0071 |            0.0001 |       0.0000 | True          |

## Pooled over all stages, with the user as the unit

Each user's differences are averaged over their stages before testing, so every user is one pair. Same randomisation test (10,000 sign flips) and bootstrap (2,000 resamples of users).

| comparison                                                         | metric    |   n_users |   n_nonzero |   mean_diff |   ci95_low |   ci95_high |   p_randomisation |
|:-------------------------------------------------------------------|:----------|----------:|------------:|------------:|-----------:|------------:|------------------:|
| Hybrid[v2] vs ItemCooc[conditional] (tuned co-occurrence baseline) | Recall@10 |     15000 |        7059 |      0.0124 |     0.0107 |      0.0144 |            0.0001 |
| Hybrid[v2] vs ItemCooc[conditional] (tuned co-occurrence baseline) | NDCG@10   |     15000 |        9283 |      0.0075 |     0.0062 |      0.0089 |            0.0001 |
| Hybrid[v2] vs Hybrid[tuned-2way] (6 Oct model)                     | Recall@10 |     15000 |        5845 |      0.0083 |     0.0071 |      0.0097 |            0.0001 |
| Hybrid[v2] vs Hybrid[tuned-2way] (6 Oct model)                     | NDCG@10   |     15000 |        8952 |      0.0074 |     0.0065 |      0.0083 |            0.0001 |

## Recall@10 difference (v2 minus tuned co-occurrence) by size of the target basket

Rows: users grouped by how many stages their target basket allows (a basket of n items gives stages 0 to n-1, at most 3). Cells: mean per-query difference.

| first basket    |   users |      0 |        1 |        2 |        3 |
|:----------------|--------:|-------:|---------:|---------:|---------:|
| 1 item          |     815 | 0.0908 | nan      | nan      | nan      |
| 2 items         |     925 | 0.0632 |   0.0270 | nan      | nan      |
| 3 items         |    1004 | 0.0448 |   0.0189 |   0.0000 | nan      |
| 4 or more items |   12256 | 0.0031 |   0.0046 |   0.0044 |   0.0039 |
