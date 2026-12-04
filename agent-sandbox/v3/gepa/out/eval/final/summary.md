| model | prompt | split | art. score | soft P | soft R | soft F1 | pred | gold | verbatim fail | span ∉ quote | empty on claim art. | parse fail | s/article |
| :-- | :-- | :-- | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| qwen | seed | test | 0.33 | 0.25 | 0.19 | 0.21 | 17 | 23 | 0.41 | 0.29 | 4 | 0 | — |
| qwen | qwen | test | 0.36 | 0.29 | 0.17 | 0.22 | 14 | 23 | 0.14 | 0.00 | 4 | 0 | 5.87 |
| qwen | gemma | test | 0.28 | 0.20 | 0.19 | 0.20 | 22 | 23 | 0.14 | 0.14 | 5 | 0 | 6.15 |
| qwen | ministral | test | 0.26 | 0.30 | 0.14 | 0.19 | 11 | 23 | 0.45 | 0.18 | 3 | 0 | 4.49 |
| gemma | seed | test | 0.45 | 0.39 | 0.50 | 0.44 | 29 | 23 | 0.03 | 0.03 | 0 | 0 | — |
| gemma | qwen | test | 0.45 | 0.39 | 0.34 | 0.36 | 20 | 23 | 0.05 | 0.05 | 0 | 0 | 5.53 |
| gemma | gemma | test | 0.43 | 0.37 | 0.46 | 0.41 | 28 | 23 | 0.07 | 0.04 | 0 | 0 | 5.54 |
| gemma | ministral | test | 0.48 | 0.71 | 0.37 | 0.49 | 12 | 23 | 0.00 | 0.00 | 2 | 0 | 4.13 |
| ministral | seed | test | 0.37 | 0.23 | 0.40 | 0.29 | 39 | 23 | 0.15 | 0.18 | 0 | 0 | — |
| ministral | qwen | test | 0.39 | 0.28 | 0.42 | 0.34 | 34 | 23 | 0.21 | 0.15 | 0 | 0 | 9.78 |
| ministral | gemma | test | 0.34 | 0.23 | 0.46 | 0.30 | 47 | 23 | 0.28 | 0.17 | 0 | 0 | 10.21 |
| ministral | ministral | test | 0.32 | 0.31 | 0.33 | 0.32 | 24 | 23 | 0.08 | 0.17 | 3 | 0 | 6.78 |
