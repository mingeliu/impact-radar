"""two_column 的單元測試（純函式，零副作用）：python3 -I test_two_column.py"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__)
import sys, os, csv, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import two_column as T
ok = 0
def eq(a, b, m):
    global ok
    assert a == b, f'{m}: {a!r} != {b!r}'; ok += 1
eq(T.sub_ok('好'), False, '太短'); eq(T.sub_ok('   🙂🙂   '), False, '空白後太短'); eq(T.sub_ok('https://a.b/c https://d.e'), False, '純連結')
eq(T.sub_ok('請問這檔受益股的進場時機怎麼看？'), True, '實質')
eq(T.post_id('fb', 'reel', 'https://www.facebook.com/reel/1167572852323850/'), '1167572852323850', 'fb permalink')
eq(T.post_id('fb', 'reel', 'x', marker='3825319427616581'), '3825319427616581', 'marker 優先')
eq(T.post_id('fb', 'reel', 'https://www.facebook.com/reel/123/', marker='SKIPPED-by-user-decision'), '123', '非數字 marker 不採用')
eq(T.post_id('yt', 'short', 'x', yt_id='abc'), 'abc', 'yt'); eq(T.post_id('threads', 'video_post', 'https://www.threads.com/@a/post/DhXG'), 'DhXG', 'threads')
# build_B：未量測不得填 0
r = T.build_B('2099-01-01', {}, {'fb': False, 'ig': False}, {}, None, None)
eq(r['comments_substantive'], T.UNM, '全未量測'); eq((r['dms_substantive'], r['email_confirmed'], r['purchases']), (T.UNM,) * 3, '固定未量測欄')
r = T.build_B('2099-01-01', {}, {'fb': True, 'ig': False}, {'k': {'fb_comments': 2}}, 1, None)
eq(r['comments_substantive'], 3, '部分量測只加有量測'); assert 'ig' in r['comments_scope'].split('未量測:')[1] and 'threads' in r['comments_scope'].split('未量測:')[1]; ok += 1
# write_B 同日覆寫
T.A = tempfile.mkdtemp(); T.write_B(dict(r, date='2099-01-01')); T.write_B(dict(r, date='2099-01-01', comments_substantive=9)); T.write_B(dict(r, date='2099-01-02'))
rows = list(csv.DictReader(open(T.A + '/outcomes_daily.csv', encoding='utf-8'))); eq([x['date'] for x in rows], ['2099-01-01', '2099-01-02'], '同日覆寫不重複'); eq(rows[0]['comments_substantive'], '9', '覆寫為最新')
print(f'OK {ok} 項')
