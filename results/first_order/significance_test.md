# Significance test: Stage-Aware Hybrid (tuned_2way) vs Item Co-occurrence
Protocol: `first_order` | Split: `test` | Users: 15,000 | Queries: 54,701

Paired Wilcoxon signed-rank test on per-query metrics (paired by user_id + stage). Positive `mean_diff` favours the hybrid. `significant` uses alpha=0.05, uncorrected for the two metrics tested -- note that when reporting in the thesis.

## Recall@10

| stage   |   n_pairs |   n_nonzero |   mean_diff |   mean_hybrid |   mean_baseline |    statistic |   p_value | significant   | note                                       |
|:--------|----------:|------------:|------------:|--------------:|----------------:|-------------:|----------:|:--------------|:-------------------------------------------|
| 0       |     15000 |        4525 |      0.0080 |        0.0781 |          0.0702 | 4817348.5000 |    0.0006 | True          |                                            |
| 1       |     14185 |           0 |      0.0000 |        0.0887 |          0.0887 |     nan      |  nan      |               | fewer than 10 non-tied pairs; test skipped |
| 2       |     13260 |           0 |      0.0000 |        0.0825 |          0.0825 |     nan      |  nan      |               | fewer than 10 non-tied pairs; test skipped |
| 3       |     12256 |           0 |      0.0000 |        0.0723 |          0.0723 |     nan      |  nan      |               | fewer than 10 non-tied pairs; test skipped |
| all     |     54701 |        4525 |      0.0022 |        0.0806 |          0.0784 | 4817348.5000 |    0.0006 | True          |                                            |

## NDCG@10

| stage   |   n_pairs |   n_nonzero |   mean_diff |   mean_hybrid |   mean_baseline |     statistic |   p_value | significant   | note                                       |
|:--------|----------:|------------:|------------:|--------------:|----------------:|--------------:|----------:|:--------------|:-------------------------------------------|
| 0       |     15000 |        6937 |     -0.0018 |        0.0920 |          0.0938 | 10582617.0000 |    0.0000 | True          |                                            |
| 1       |     14185 |           0 |      0.0000 |        0.1048 |          0.1048 |      nan      |  nan      |               | fewer than 10 non-tied pairs; test skipped |
| 2       |     13260 |           0 |      0.0000 |        0.0953 |          0.0953 |      nan      |  nan      |               | fewer than 10 non-tied pairs; test skipped |
| 3       |     12256 |           0 |      0.0000 |        0.0841 |          0.0841 |      nan      |  nan      |               | fewer than 10 non-tied pairs; test skipped |
| all     |     54701 |        6937 |     -0.0005 |        0.0943 |          0.0948 | 10582617.0000 |    0.0000 | True          |                                            |
