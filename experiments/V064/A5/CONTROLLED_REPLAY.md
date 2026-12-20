# D4 · Replay một P-core

Một Job tại một thời điểm, cùng outer budget 120 giây. Ba nhóm replay giữ riêng vì cách chọn ca và seed khác nhau. Cả 28 lượt qua oracle, deadline và cleanup.

## Ca được chọn sau D3

| Arm | Hợp lệ / tổng | Số bộ | WA m² | Wall median / P95 (s) |
|---|---:|---:|---:|---:|
| direct-reliable | 4/4 | 97 | 7,648367 | 114,068 / 114,719 |
| hybrid-warm-angle | 4/4 | 97 | 7,648367 | 117,741 / 117,797 |
| parent-hybrid-fit | 4/4 | 97 | 7,648367 | 117,564 / 117,813 |
| portfolio-stagnation | 4/4 | 97 | 7,648367 | 114,015 / 114,733 |
| team-improved | 4/4 | 94 | 8,516745 | 114,773 / 115,352 |

| Arm | First / best gain median (s) | Stagnation median (s) | CPU median (s) | RSS cây Job P95 (MiB) |
|---|---:|---:|---:|---:|
| direct-reliable | 0,806 / 26,717 | 86,641 | 105,039 | 89,055 |
| hybrid-warm-angle | 0,767 / 40,661 | 77,069 | 109,094 | 91,887 |
| parent-hybrid-fit | 0,755 / 31,305 | 86,488 | 108,438 | 85,543 |
| portfolio-stagnation | 0,800 / 26,757 | 86,524 | 105,617 | 88,906 |
| team-improved | 5,192 / 114,746 | 0,027 | 107,445 | 85,516 |

## Hai ca deadline lịch sử · seed 306333

| Arm | Hợp lệ / tổng | Số bộ | WA m² | Wall median / P95 (s) |
|---|---:|---:|---:|---:|
| cardinal-direct | 2/2 | 40 | 3,794516 | 117,801 / 117,846 |
| direct-reliable | 2/2 | 40 | 3,794516 | 114,464 / 114,708 |
| parent-hybrid-fit | 2/2 | 40 | 3,794516 | 117,812 / 117,821 |

## Block Team thắng Parent trong D3 · seed 406433

| Arm | Hợp lệ / tổng | Số bộ | WA m² | Wall median / P95 (s) |
|---|---:|---:|---:|---:|
| parent-hybrid-fit | 1/1 | 20 | 2,026226 | 117,146 / 117,146 |
| team-improved | 1/1 | 20 | 2,026226 | 115,321 / 115,321 |

Ở D3, cùng input và seed, Team đạt 21 bộ còn Parent đạt 20. Replay one-core hòa 20 bộ. So sánh này chưa phân giải ảnh hưởng của timing và độ ổn định của gain một bộ.

| Pha | Input | Seed | Arm | Bộ | WA m² | Runtime (s) | Status | Deadline | Cleanup |
|---|---|---:|---|---:|---:|---:|---|---|---|
| d4-controlled | `set_000019.json` | 406431 | direct-reliable | 20 | 1,902627 | 114,719 | valid | True | True |
| d4-controlled | `set_000019.json` | 406431 | hybrid-warm-angle | 20 | 1,902627 | 117,797 | valid | True | True |
| d4-controlled | `set_000019.json` | 406431 | parent-hybrid-fit | 20 | 1,902627 | 117,216 | valid | True | True |
| d4-controlled | `set_000019.json` | 406431 | portfolio-stagnation | 20 | 1,902627 | 114,733 | valid | True | True |
| d4-controlled | `set_000019.json` | 406431 | team-improved | 20 | 1,902627 | 115,352 | valid | True | True |
| d4-controlled | `set_000036.json` | 406431 | direct-reliable | 22 | 2,147629 | 113,266 | valid | True | True |
| d4-controlled | `set_000036.json` | 406431 | hybrid-warm-angle | 22 | 2,147629 | 117,768 | valid | True | True |
| d4-controlled | `set_000036.json` | 406431 | parent-hybrid-fit | 22 | 2,147629 | 117,813 | valid | True | True |
| d4-controlled | `set_000036.json` | 406431 | portfolio-stagnation | 22 | 2,147629 | 113,194 | valid | True | True |
| d4-controlled | `set_000036.json` | 406431 | team-improved | 21 | 2,459100 | 113,924 | valid | True | True |
| d4-controlled | `set_000095.json` | 406431 | direct-reliable | 21 | 1,677537 | 114,685 | valid | True | True |
| d4-controlled | `set_000095.json` | 406431 | hybrid-warm-angle | 21 | 1,677537 | 117,692 | valid | True | True |
| d4-controlled | `set_000095.json` | 406431 | parent-hybrid-fit | 21 | 1,677537 | 117,774 | valid | True | True |
| d4-controlled | `set_000095.json` | 406431 | portfolio-stagnation | 21 | 1,677537 | 114,662 | valid | True | True |
| d4-controlled | `set_000095.json` | 406431 | team-improved | 20 | 2,026226 | 115,337 | valid | True | True |
| d4-controlled | `set_000326.json` | 406431 | direct-reliable | 34 | 1,920574 | 113,451 | valid | True | True |
| d4-controlled | `set_000326.json` | 406431 | hybrid-warm-angle | 34 | 1,920574 | 117,714 | valid | True | True |
| d4-controlled | `set_000326.json` | 406431 | parent-hybrid-fit | 34 | 1,920574 | 117,354 | valid | True | True |
| d4-controlled | `set_000326.json` | 406431 | portfolio-stagnation | 34 | 1,920574 | 113,367 | valid | True | True |
| d4-controlled | `set_000326.json` | 406431 | team-improved | 33 | 2,128793 | 114,209 | valid | True | True |
| d4-deadline | `set_000495.json` | 306333 | cardinal-direct | 12 | 1,999094 | 117,846 | valid | True | True |
| d4-deadline | `set_000495.json` | 306333 | direct-reliable | 12 | 1,999094 | 114,219 | valid | True | True |
| d4-deadline | `set_000495.json` | 306333 | parent-hybrid-fit | 12 | 1,999094 | 117,821 | valid | True | True |
| d4-deadline | `set_000700.json` | 306333 | cardinal-direct | 28 | 1,795421 | 117,757 | valid | True | True |
| d4-deadline | `set_000700.json` | 306333 | direct-reliable | 28 | 1,795421 | 114,708 | valid | True | True |
| d4-deadline | `set_000700.json` | 306333 | parent-hybrid-fit | 28 | 1,795421 | 117,803 | valid | True | True |
| d4-team-witness | `set_000095.json` | 406433 | parent-hybrid-fit | 20 | 2,026226 | 117,146 | valid | True | True |
| d4-team-witness | `set_000095.json` | 406433 | team-improved | 20 | 2,026226 | 115,321 | valid | True | True |

[Ledger](EXPERIMENT_LEDGER/results.csv) · [Sự cố C3](DEADLINE_CLEANUP_REGRESSION.md)
