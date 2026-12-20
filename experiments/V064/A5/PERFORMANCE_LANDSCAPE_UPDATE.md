# Performance landscape A5

Cận được đối chiếu trên model R0.7. BKS là witness đã kiểm trên cùng input và horizon đã ghi.

| Arm D3 | Certified gap median (bộ) | Prior BKS gap median (bộ) | Lượt chạm cận |
|---|---:|---:|---:|
| direct-reliable | 4,00 | 0,00 | 0 |
| hybrid-warm-angle | 4,00 | 0,00 | 0 |
| parent-hybrid-fit | 4,00 | 0,00 | 0 |
| portfolio-stagnation | 4,00 | 0,00 | 0 |
| team-improved | 4,00 | 1,00 | 0 |

| Tier BKS | Input có witness | Input có witness mới hoặc tăng quota |
|---|---:|---:|
| `fresh_120s` | 44 | 4 |
| `short_le_15s` | 41 | 0 |
| `terminal_gt_120s` | 15 | 0 |
| `terminal_le_120s` | 44 | 5 |

Per-input gap và trạng thái từng lượt có trong ledger. Overlay witness và byte ứng viên ở private.
[Ledger](EXPERIMENT_LEDGER/results.csv) · [Registry input](CASE_REGISTRY.json)
