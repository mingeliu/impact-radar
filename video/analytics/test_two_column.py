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
eq(T.post_id('yt', 'short', 'x', yt_id='abc'), 'abc', 'yt'); eq(T.post_id('fb', 'feed_link_post', 'https://www.facebook.com/1/posts/456'), '456', 'fb 動態貼文 permalink'); eq(T.post_id('threads', 'video_post', 'https://www.threads.com/@a/post/DhXG'), 'DhXG', 'threads')
# build_B：未量測不得填 0
r = T.build_B('2099-01-01', {}, {'fb': False, 'ig': False}, {}, None, None)
eq(r['comments_substantive'], T.UNM, '全未量測'); eq((r['dms_substantive'], r['email_confirmed'], r['purchases']), (T.UNM,) * 3, '固定未量測欄')
r = T.build_B('2099-01-01', {}, {'fb': True, 'ig': False}, {'k': {'fb_comments': 2}}, 1, None)
eq(r['comments_substantive'], 3, '部分量測只加有量測'); assert 'ig' in r['comments_scope'].split('未量測:')[1] and 'threads' in r['comments_scope'].split('未量測:')[1]; ok += 1
# write_B 同日覆寫
T.A = tempfile.mkdtemp(); T.write_B(dict(r, date='2099-01-01')); T.write_B(dict(r, date='2099-01-01', comments_substantive=9)); T.write_B(dict(r, date='2099-01-02'))
rows = list(csv.DictReader(open(T.A + '/outcomes_daily.csv', encoding='utf-8'))); eq([x['date'] for x in rows], ['2099-01-01', '2099-01-02'], '同日覆寫不重複'); eq(rows[0]['comments_substantive'], '9', '覆寫為最新')
# 診斷欄（2026-12-27）
import datetime as dt
eq(T.layout_of({'renderer': 'redesign', 'style': 'RA'}), 'redesign:RA', '版式'); eq(T.layout_of({'renderer': 'static', 'style': None}), 'static', '退路無 style'); eq(T.layout_of({}), '', '無 marker')
arm = lambda r, st, sel: T.layout_arm(dict(renderer=r, style=st, style_selected=sel))
eq((arm('redesign', 'RA', 'RA'), arm('redesign', 'RG', 'RG'), arm('redesign', 'RA', 'RG'), arm('opuscar', None, 'RG'), arm('theme', '21', '21')), ('A', 'B', '退回A', '退回A', ''), '版式分組')
T.A = tempfile.mkdtemp(); open(T.A + '/clicks_long.csv', 'w').write('date,event,channel,bot,n\n2099-01-01,xlsx,test,0,5\n2099-01-01,xlsx,site,0,2\n2099-01-01,xlsx,site,1,9\n2099-01-01,landing,yt,0,4\n')
eq(T.etf_real_downloads('2099-01-01'), 2, '下載不計 test 通道與 bot')
vd = tempfile.mkdtemp(); eq(T.voice_of(vd), None, '無 voice_used 不得推測'); open(vd + '/voice_used.json', 'w').write('{"engine": "bv2"}'); eq(T.voice_of(vd), 'bv2', '引擎')
det = lambda t: 'A:6' if 'A:6' in t else ''
eq(T.noise_status('標題', ['乾淨'], det), ('clean', ''), '乾淨'); eq(T.noise_status('', ['評等 A:6'], det), ('narration', 'A:6'), '旁白命中')
eq(T.noise_status('A:6', ['A:6'], det), ('title+narration', 'A:6'), '兩處'); eq(T.noise_status('', [], det), ('未檢查', ''), '無文字不得當 clean')
at = dt.datetime(2026, 12, 27, 8, 31, tzinfo=T.TZ)
eq(T.schedule('2026-12-27', at), ('07:10', '2026-12-27T07:10:00+08:00', 81.0, 'publish'), '晨報延遲'); eq(T.schedule('2026-12-27-e2', None)[2], '', '缺實際時間不算')
eq(T.schedule('2026-12-20', at)[1:3], ('', ''), '12-26 前不推算'); eq(T.schedule('2026-12-27-trend', dt.datetime(2026, 12, 27, 14, 21, tzinfo=T.TZ))[2:], (21.0, 'job_start'), '新趨勢')
eq(T.late({'delay_min': '81.0', 'sched_basis': 'publish'}), True, '晨報遲'); eq(T.late({'delay_min': '21', 'sched_basis': 'job_start'}), False, '新趨勢產製時間不算遲'); eq(T.late({'delay_min': ''}), False, '空值')
print(f'OK {ok} 項')
