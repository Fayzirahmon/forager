# Significance test (round 3): Hybrid[v2] vs the tuned baseline and the 6 Oct hybrid
Protocol: `masked_last` | Split: `test` | Users: 15,000 | Queries: 54,903

Paired by query (user_id + stage), the same unit as the result tables. `p_randomisation`: two-sided paired randomisation (sign-flip) test on the mean difference, 10,000 random sign flips, seed 42; this is the main test. `ci95`: bootstrap interval of the mean difference (2,000 resamples). `p_wilcoxon`: signed-rank test, shown for comparison with the 6 Oct report. Positive `mean_diff` favours the first model. `significant` = p_randomisation < 0.05, uncorrected for the stages and metrics tested.

## Hybrid[v2] vs ItemCooc[conditional] (tuned co-occurrence baseline)

### Recall@10

| stage   |   n_pairs |   n_nonzero |   mean_v2 |   mean_cooc |   mean_diff |   ci95_low |   ci95_high |   p_randomisation |   p_wilcoxon | significant   |
|:--------|----------:|------------:|----------:|------------:|------------:|-----------:|------------:|------------------:|-------------:|:--------------|
| 0       |     15000 |        5315 |    0.0834 |      0.0692 |      0.0142 |     0.0120 |      0.0164 |            0.0001 |       0.0000 | True          |
| 1       |     14192 |        2611 |    0.0950 |      0.0870 |      0.0080 |     0.0063 |      0.0098 |            0.0001 |       0.0000 | True          |
| 2       |     13333 |        2191 |    0.0900 |      0.0864 |      0.0036 |     0.0020 |      0.0052 |            0.0002 |       0.0000 | True          |
| 3       |     12378 |        1910 |    0.0820 |      0.0791 |      0.0029 |     0.0012 |      0.0046 |            0.0012 |       0.0009 | True          |
| all     |     54903 |       12027 |    0.0877 |      0.0802 |      0.0075 |     0.0066 |      0.0084 |            0.0001 |       0.0000 | True          |

### NDCG@10

| stage   |   n_pairs |   n_nonzero |   mean_v2 |   mean_cooc |   mean_diff |   ci95_low |   ci95_high |   p_randomisation |   p_wilcoxon | significant   |
|:--------|----------:|------------:|----------:|------------:|------------:|-----------:|------------:|------------------:|-------------:|:--------------|
| 0       |     15000 |        7858 |    0.0987 |      0.0970 |      0.0017 |    -0.0004 |      0.0036 |            0.1049 |       0.0000 | False         |
| 1       |     14192 |        4545 |    0.1147 |      0.1082 |      0.0066 |     0.0054 |      0.0077 |            0.0001 |       0.0000 | True          |
| 2       |     13333 |        3849 |    0.1066 |      0.1026 |      0.0040 |     0.0028 |      0.0052 |            0.0001 |       0.0000 | True          |
| 3       |     12378 |        3271 |    0.0955 |      0.0930 |      0.0025 |     0.0014 |      0.0037 |            0.0001 |       0.0000 | True          |
| all     |     54903 |       19523 |    0.1040 |      0.1004 |      0.0037 |     0.0030 |      0.0044 |            0.0001 |       0.0000 | True          |

## Hybrid[v2] vs Hybrid[tuned-2way] (6 Oct model)

### Recall@10

| stage   |   n_pairs |   n_nonzero |   mean_v2 |   mean_oct6 |   mean_diff |   ci95_low |   ci95_high |   p_randomisation |   p_wilcoxon | significant   |
|:--------|----------:|------------:|----------:|------------:|------------:|-----------:|------------:|------------------:|-------------:|:--------------|
| 0       |     15000 |        2638 |    0.0834 |      0.0767 |      0.0067 |     0.0055 |      0.0079 |            0.0001 |       0.0000 | True          |
| 1       |     14192 |        2611 |    0.0950 |      0.0870 |      0.0080 |     0.0065 |      0.0097 |            0.0001 |       0.0000 | True          |
| 2       |     13333 |        2729 |    0.0900 |      0.0819 |      0.0080 |     0.0063 |      0.0098 |            0.0001 |       0.0000 | True          |
| 3       |     12378 |        2426 |    0.0820 |      0.0748 |      0.0071 |     0.0052 |      0.0090 |            0.0001 |       0.0000 | True          |
| all     |     54903 |       10404 |    0.0877 |      0.0802 |      0.0075 |     0.0067 |      0.0082 |            0.0001 |       0.0000 | True          |

### NDCG@10

| stage   |   n_pairs |   n_nonzero |   mean_v2 |   mean_oct6 |   mean_diff |   ci95_low |   ci95_high |   p_randomisation |   p_wilcoxon | significant   |
|:--------|----------:|------------:|----------:|------------:|------------:|-----------:|------------:|------------------:|-------------:|:--------------|
| 0       |     15000 |        6361 |    0.0987 |      0.0948 |      0.0039 |     0.0029 |      0.0049 |            0.0001 |       0.0000 | True          |
| 1       |     14192 |        4545 |    0.1147 |      0.1082 |      0.0066 |     0.0054 |      0.0078 |            0.0001 |       0.0000 | True          |
| 2       |     13333 |        5170 |    0.1066 |      0.0996 |      0.0070 |     0.0056 |      0.0085 |            0.0001 |       0.0000 | True          |
| 3       |     12378 |        4644 |    0.0955 |      0.0898 |      0.0058 |     0.0044 |      0.0071 |            0.0001 |       0.0000 | True          |
| all     |     54903 |       20720 |    0.1040 |      0.0983 |      0.0058 |     0.0051 |      0.0064 |            0.0001 |       0.0000 | True          |

## Pooled over all stages, with the user as the unit

Each user's differences are averaged over their stages before testing, so every user is one pair. Same randomisation test (10,000 sign flips) and bootstrap (2,000 resamples of users).

| comparison                                                         | metric    |   n_users |   n_nonzero |   mean_diff |   ci95_low |   ci95_high |   p_randomisation |
|:-------------------------------------------------------------------|:----------|----------:|------------:|------------:|-----------:|------------:|------------------:|
| Hybrid[v2] vs ItemCooc[conditional] (tuned co-occurrence baseline) | Recall@10 |     15000 |        7300 |      0.0123 |     0.0105 |      0.0141 |            0.0001 |
| Hybrid[v2] vs ItemCooc[conditional] (tuned co-occurrence baseline) | NDCG@10   |     15000 |        9437 |      0.0070 |     0.0057 |      0.0084 |            0.0001 |
| Hybrid[v2] vs Hybrid[tuned-2way] (6 Oct model)                     | Recall@10 |     15000 |        6090 |      0.0092 |     0.0079 |      0.0105 |            0.0001 |
| Hybrid[v2] vs Hybrid[tuned-2way] (6 Oct model)                     | NDCG@10   |     15000 |        9177 |      0.0070 |     0.0062 |      0.0080 |            0.0001 |

## Recall@10 difference (v2 minus tuned co-occurrence) by size of the target basket

Rows: users grouped by how many stages their target basket allows (a basket of n items gives stages 0 to n-1, at most 3). Cells: mean per-query difference.

| first basket    |   users |      0 |        1 |        2 |        3 |
|:----------------|--------:|-------:|---------:|---------:|---------:|
| 1 item          |     808 | 0.0842 | nan      | nan      | nan      |
| 2 items         |     859 | 0.0751 |   0.0361 | nan      | nan      |
| 3 items         |     955 | 0.0443 |   0.0257 |   0.0157 | nan      |
| 4 or more items |   12378 | 0.0030 |   0.0047 |   0.0027 |   0.0029 |
