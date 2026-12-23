# Significance test: Stage-Aware Hybrid (tuned_2way) vs Item Co-occurrence
Protocol: `masked_last` | Split: `test` | Users: 15,000 | Queries: 54,903

Paired Wilcoxon signed-rank test on per-query metrics (paired by user_id + stage). Positive `mean_diff` favours the hybrid. `significant` uses alpha=0.05, uncorrected for the two metrics tested -- note that when reporting in the thesis.

## Recall@10

| stage   |   n_pairs |   n_nonzero |   mean_diff |   mean_hybrid |   mean_baseline |    statistic |   p_value | significant   | note                                       |
|:--------|----------:|------------:|------------:|--------------:|----------------:|-------------:|----------:|:--------------|:-------------------------------------------|
| 0       |     15000 |        4643 |      0.0075 |        0.0767 |          0.0692 | 5099419.5000 |    0.0014 | True          |                                            |
| 1       |     14192 |           0 |      0.0000 |        0.0870 |          0.0870 |     nan      |  nan      |               | fewer than 10 non-tied pairs; test skipped |
| 2       |     13333 |           0 |      0.0000 |        0.0819 |          0.0819 |     nan      |  nan      |               | fewer than 10 non-tied pairs; test skipped |
| 3       |     12378 |           0 |      0.0000 |        0.0748 |          0.0748 |     nan      |  nan      |               | fewer than 10 non-tied pairs; test skipped |
| all     |     54903 |        4643 |      0.0020 |        0.0802 |          0.0782 | 5099419.5000 |    0.0014 | True          |                                            |

## NDCG@10

| stage   |   n_pairs |   n_nonzero |   mean_diff |   mean_hybrid |   mean_baseline |     statistic |   p_value | significant   | note                                       |
|:--------|----------:|------------:|------------:|--------------:|----------------:|--------------:|----------:|:--------------|:-------------------------------------------|
| 0       |     15000 |        7106 |     -0.0023 |        0.0948 |          0.0970 | 10920067.5000 |    0.0000 | True          |                                            |
| 1       |     14192 |           0 |      0.0000 |        0.1082 |          0.1082 |      nan      |  nan      |               | fewer than 10 non-tied pairs; test skipped |
| 2       |     13333 |           0 |      0.0000 |        0.0996 |          0.0996 |      nan      |  nan      |               | fewer than 10 non-tied pairs; test skipped |
| 3       |     12378 |           0 |      0.0000 |        0.0898 |          0.0898 |      nan      |  nan      |               | fewer than 10 non-tied pairs; test skipped |
| all     |     54903 |        7106 |     -0.0006 |        0.0983 |          0.0989 | 10920067.5000 |    0.0000 | True          |                                            |
