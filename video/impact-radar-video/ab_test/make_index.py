"""把 20261221/*.wav 轉 mp3 並產生 index.html（可直接用瀏覽器開啟聽）與 README.md。"""
import os, json, glob, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); D = f'{HERE}/20261221'; FF = open('/tmp/claude-1007/ff.txt').read().strip()
lines = json.load(open('/tmp/claude-1007/ab_lines.json', encoding='utf-8'))
V = [('A', '現行產線設定（基準）：固定音色、語速 1.0、guidance 2.5'),
     ('B', '語速 0.95＋逗號停 0.2 秒、句末停 0.4 秒'),
     ('C', '音節時長變化 spread=1.45（還原真人語速起伏；產線預設 1.0 偏平）'),
     ('D', '加風格描述：台灣電視新聞主播、口語自然、親切、有抑揚頓挫與適度停頓'),
     ('E', '降低後段 guidance（cfg 2.5→1.3），減少過度平整／機械感'),
     ('F', '綜合：B＋C（spread 1.3）＋D')]
rows = []
for c, d in V:
    w = f'{D}/{c}.wav'
    if not os.path.exists(w): continue
    subprocess.run([FF, '-v', 'error', '-y', '-i', w, '-codec:a', 'libmp3lame', '-b:a', '160k', f'{D}/{c}.mp3'], check=True)
    rows.append((c, d))
h = ['<meta charset="utf-8"><title>BlueMagpie 自然度 A/B 試聽</title><body style="font:16px sans-serif;max-width:760px;margin:2em auto">',
     '<h2>BlueMagpie 自然度 A/B 試聽（2026-12-21）</h2><p>同一個音色（今日產線聲音）、同樣兩句、同 seed，每檔響度統一 -24 LUFS；只改下列參數。<b>產線聲音未更動。</b></p><ol>' + ''.join(f'<li>{l}</li>' for l in lines) + '</ol>']
for c, d in rows: h.append(f'<h3>{c}　{d}</h3><audio controls src="{c}.mp3"></audio>')
open(f'{D}/index.html', 'w', encoding='utf-8').write('\n'.join(h))
open(f'{D}/README.md', 'w', encoding='utf-8').write('# BlueMagpie 自然度 A/B 試聽檔（2026-12-21）\n\n用瀏覽器開 `index.html`，或直接播 `A~F.mp3`／`.wav`。同一音色、同兩句、同 seed、響度統一 -24 LUFS；**未更動產線聲音**。\n\n試聽句：\n' + ''.join(f'{i+1}. {l}\n' for i, l in enumerate(lines)) + '\n| 代號 | 設定 |\n|---|---|\n' + ''.join(f'| {c} | {d} |\n' for c, d in rows) + '\n產生器：`../run_ab.py`、`../make_index.py`。\n')
print('ok', [c for c, _ in rows])
