# 來源與授權

## 資料集

OpenABC-D — Chowdhury, Tan, Karri, Garg. “OpenABC-D: A Large-Scale Dataset For Machine Learning Guided Integrated Circuit Synthesis.” 2021.

- 論文：https://arxiv.org/abs/2110.11292
- 資料：[Zenodo DOI 10.5281/zenodo.6399454](https://zenodo.org/records/6399454)，[官方中繼資料](https://zenodo.org/api/records/6399454) 標示 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本次將課程子集轉換為圖特徵、電路內流程排名、推薦紀錄與視覺化，未使用額外電路。
- 官方程式碼：https://github.com/NYU-MLDA/OpenABC

本專題提供 27 個電路的初始 AIG、1500 組操作序列、標籤統計與切分資料。`openabc_data/root/OPENABC2_DATASET/` 保留官方檔案；`design_graphs.pt` 整理頂點屬性、連線與逐邊反相資訊。`splits/` 為課程固定切分的 CSV，驗證群組由課程定義。

圖邊保留官方的「接收端指向來源端」方向。每電路正規化使用該電路全部 1500 筆實際答案的平均值與母體標準差，延續資料集的目標換算。

## 資料工具與教材

`dataset_tools/` 由課程提供，包含資料讀取、固定切分、選擇性下載、圖資料整理、完整性檢查及 MSE 範例。模型與研究程式由學生自行設計；使用第三方程式、模型或資料時須標示來源與授權。

後續研究參考：ABC-RL，https://arxiv.org/abs/2401.12205 。

## 官方資料擴充

允許學生由 OpenABC 原始儲存庫及其官方發布連結選用其他電路、初始／中間／最終圖、統計或紀錄。擴充資料另存，須記錄來源、版本、授權、樣本範圍、前處理與切分。隨附子集保留；資料工具只檢查此子集。

## 本專題實作範圍

課程提供資料及讀取、驗證工具。本專題新增圖深度與結構特徵、相似度權重、互補選擇、隨機期望與配對診斷、測試、網頁及簡報。官方模型與 ABC 本體均未在本次實驗執行。展示頁使用原生 HTML、CSS、JavaScript 和 SVG，圖表以本機計算結果製作。AI 協作細節見 [使用紀錄](docs/ai.md)。

主要執行依賴為 [NumPy](https://numpy.org/doc/stable/license.html)、[pandas](https://pandas.pydata.org/docs/getting_started/overview.html#license) 和 [PyTorch](https://github.com/pytorch/pytorch/blob/main/LICENSE)，各依原專案授權使用，未將套件程式碼併入專題。
