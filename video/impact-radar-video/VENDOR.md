# vendor/ 重建（不入 git）
`opusvideo.py` 的詞邊界換行用 jieba（fail-open：缺少時退回逐字斷行，品質下降）。重建：
`pip install --target video/impact-radar-video/vendor jieba`（實測版本 0.42.1）

斷詞前的繁轉簡對照表（`vendor/opencc/dictionary/TSCharacters.txt`，只用這一個資料檔；缺檔時斷行品質下降、不擋產線）：
`pip install --no-deps --target video/impact-radar-video/vendor opencc-python-reimplemented==0.1.7`
