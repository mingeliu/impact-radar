# vendor/ 重建（不入 git）
`opusvideo.py` 的詞邊界換行用 jieba（fail-open：缺少時退回逐字斷行，品質下降）。重建：
`pip install --target video/impact-radar-video/vendor jieba`（實測版本 0.42.1）
