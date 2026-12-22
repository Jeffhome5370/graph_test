# 額外檢查的原始輸出

`python ablation.py --jobs 4` 產生的紀錄。說明與解讀統一放在[方法與完整實驗](../../EXPERIMENT.md#額外檢查)。`--jobs` 只影響速度，不影響結果。

| 檔案 | 內容 |
|---|---|
| [neighbor_control.csv](neighbor_control.csv)、[neighbor_draws.csv](neighbor_draws.csv) | 流程近鄰換成隨機鄰居，1,000 次的彙總與每次結果。random 為隨機抽取，relabeled 為打亂編號 |
| [pairing.json](pairing.json) | 九份清單互換的完整配對矩陣 |
| [trials.csv](trials.csv)、[summary.csv](summary.csv) | 補齊的模組組合與逐一留出基準 |

| 代號 | 名稱 |
|---|---|
| sequence | 本研究方法 |
| uniform_sequence | 移除電路加權 |
| elite | 移除流程近鄰 |
| sharp | 電路加權＋互補 |
| cover | 電路加權（不平方）＋互補 |
| uniform_elite | 前段強調＋互補 |
| plain_cover | 只用互補選擇 |
| random | 隨機抽樣 |
