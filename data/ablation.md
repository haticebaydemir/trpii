## dev_v3_clean.jsonl: 194 örnek

| ayar | micro F1 | karakter maskeleme recall | belge sızıntı oranı ↓ |
|---|---|---|---|
| yalnız kurallar | 0.542 | 0.361 | 0.932 |
| kurallar + sözlük | 0.546 | 0.370 | 0.925 |
| yalnız model | 0.968 ± 0.006 | 0.987 ± 0.003 | 0.068 ± 0.020 |
| kurallar + model | 0.972 ± 0.007 | 0.987 ± 0.003 | 0.068 ± 0.020 |
| kurallar + model + sözlük | 0.973 ± 0.007 | 0.988 ± 0.003 | 0.063 ± 0.022 |

| model (kurallar + model + sözlük) | micro F1 | karakter maskeleme recall | belge sızıntı oranı ↓ |
|---|---|---|---|
| models\berturk-v4 | 0.982 | 0.991 | 0.038 |
| models\berturk-s43 | 0.970 | 0.985 | 0.075 |
| models\berturk-s44 | 0.969 | 0.988 | 0.075 |

## test_all.jsonl: 250 örnek

| ayar | micro F1 | karakter maskeleme recall | belge sızıntı oranı ↓ |
|---|---|---|---|
| yalnız kurallar | 0.510 | 0.336 | 0.926 |
| kurallar + sözlük | 0.530 | 0.353 | 0.898 |
| yalnız model | 0.956 ± 0.008 | 0.982 ± 0.003 | 0.074 ± 0.015 |
| kurallar + model | 0.972 ± 0.002 | 0.983 ± 0.002 | 0.076 ± 0.009 |
| kurallar + model + sözlük | 0.971 ± 0.002 | 0.983 ± 0.002 | 0.072 ± 0.009 |

| model (kurallar + model + sözlük) | micro F1 | karakter maskeleme recall | belge sızıntı oranı ↓ |
|---|---|---|---|
| models\berturk-v4 | 0.973 | 0.985 | 0.062 |
| models\berturk-s43 | 0.969 | 0.982 | 0.080 |
| models\berturk-s44 | 0.970 | 0.982 | 0.074 |
