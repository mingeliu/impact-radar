"""30 種視覺風格註冊表＋日期輪替（只用標準庫）。
config.json（晨報與新趨勢共用本目錄這一份）：
  style_rotation: true  → 依日期序號在「可輪替」風格中輪替；預設 false（一律 01）
  style_fixed: "05"     → 指定單一風格（優先於輪替）；未啟用的 id 視同 01
同一天（晨報三則＋新趨勢）用同一種。"""
from datetime import date as _date

DEFAULT = '01'
# id: (名稱, 批次)
NAMES = {
    '01': ('Broadcast News', 6), '02': ('財經終端機', 1), '03': ('報紙頭版', 2), '04': ('極簡白', 2), '05': ('雷達掃描', 1),
    '06': ('霓虹夜', 3), '07': ('雜誌封面', 1), '08': ('筆記本', 4), '09': ('紅黑警報', 1), '10': ('粉彩卡片', 4),
    '11': ('工程藍圖', 2), '12': ('黑金', 2), '13': ('夜市招牌', 3), '14': ('漫畫分鏡', 3), '15': ('等高線地圖', 4),
    '16': ('像素電玩', 3), '17': ('水墨', 4), '18': ('機場看板', 2), '19': ('K線盤面', 1), '20': ('衛星雲圖', 5),
    '21': ('復古電視', 5), '22': ('便利貼牆', 5), '23': ('工業銘牌', 5), '24': ('櫻花粉', 6), '25': ('深海聲納', 6),
    '26': ('交通號誌', 5), '27': ('郵票明信片', 4), '28': ('包浩斯', 3), '29': ('森林', 6), '30': ('星圖', 6),
}
ENABLED = ('01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '11', '12', '13', '14', '15', '16', '17', '18', '19', '20', '21', '22', '23', '26', '27', '28')   # 模板完成者才可列入；其餘不得被選中
STYLES = {k: dict(id=k, name=n, batch=b, enabled=k in ENABLED) for k, (n, b) in NAMES.items()}

def rotation_pool():
    """可輪替清單。01 是退路／關閉輪替時的預設，第 6 批正式納入前不佔輪替日。"""
    return [k for k in sorted(STYLES) if STYLES[k]['enabled'] and k != DEFAULT]

# 輪替錨點：ANCHOR_DAY 輪到 ANCHOR_ID，之後逐日往下。清單變長時把錨點設在已公告的日期，當天風格不跳掉。
ANCHOR_DAY, ANCHOR_ID = _date(2026, 12, 24), '19'

def pick(day, cfg):
    """day='YYYY-MM-DD'（可帶 -e2／-trend 尾碼）→ 風格 id。"""
    fixed = cfg.get('style_fixed')
    if fixed:
        fixed = str(fixed).zfill(2)
        return fixed if STYLES.get(fixed, {}).get('enabled') else DEFAULT
    pool = rotation_pool()
    if cfg.get('style_rotation') is not True or not pool: return DEFAULT
    return pool[(pool.index(ANCHOR_ID) + (_date.fromisoformat(day[:10]) - ANCHOR_DAY).days) % len(pool)]
