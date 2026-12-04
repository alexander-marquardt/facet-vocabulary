# An invented results page in the shape of elastic/prism-wands' docs/wands-benchmark-results.md

- Queries: 4 of 8, split in two halves with seed 7
- Run prism-out-of-the-box: sha256 `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
- Run prism-ri-policies: sha256 `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb`
- Run prism-llm-vocabulary: sha256 `cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc`
- Run elasticsearch-elser: sha256 `dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd`
- Run prism-other: sha256 `eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee`
- trec_eval output of prism-ri-policies: sha256 `ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff`

| Queries of | System                      | Scored | nDCG@10 | trec_eval nDCG@10 | Unjudged@10 | Recall@12 | nDCG change | p        |
| ---------- | --------------------------- | ------ | ------- | ----------------- | ----------- | --------- | ----------- | -------- |
| all groups | prism-out-of-the-box        | 4      | 0.5000  | 0.5000            | 0.1000      | 0.2000    | baseline    | baseline |
| all groups | elasticsearch-elser         | 4      | 0.7000  | 0.7000            | 0.1000      | 0.3000    | +0.2000     | 0.0100   |
| all groups | prism-llm-vocabulary        | 4      | 0.4900  | 0.4900            | 0.1000      | 0.2000    | -0.0100     | 0.8000   |
| all groups | prism-ri-policies           | 4      | 0.5200  | 0.5200            | 0.1000      | 0.2000    | +0.0200     | 0.4000   |
| all groups | prism-other                 | 4      | 0.1000  | 0.1000            | 0.1000      | 0.1000    | -0.4000     | 0.0100   |

| Queries of | System                      | Scored | nDCG@10 | trec_eval nDCG@10 | Unjudged@10 | Recall@12 | nDCG change | p        |
| ---------- | --------------------------- | ------ | ------- | ----------------- | ----------- | --------- | ----------- | -------- |
| attribute  | prism-ri-policies           | 3      | 0.9000  | 0.9000            | 0.1000      | 0.2000    | +0.1000     | 0.5000   |
| category   | prism-out-of-the-box        | 2      | 0.6000  | 0.6000            | 0.1000      | 0.2000    | baseline    | baseline |
| category   | elasticsearch-elser         | 2      | 0.8000  | 0.8000            | 0.1000      | 0.3000    | +0.2000     | 0.0200   |
| category   | prism-llm-vocabulary        | 2      | 0.5500  | 0.5500            | 0.1000      | 0.2000    | -0.0500     | 0.5000   |
| category   | prism-ri-policies           | 2      | 0.6500  | 0.6500            | 0.1000      | 0.2000    | +0.0500     | 0.3000   |
