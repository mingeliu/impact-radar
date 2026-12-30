"""threads_pairs 單元測試（不連網）：python3 -I test_threads_pairs.py"""
import sys, os, tempfile, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import threads_pairs as P
m = lambda i, at: dict(id=i, at=at)
pairs = [('k1', m('q1', '2099-01-01 07:12:00'), m('v1', '2099-01-01 07:11:00')), ('k2', m('q2', '2099-01-02 07:12:00'), m('v2', '2099-01-02 07:11:00')),
         ('k0', m('q0', '2098-12-25 07:12:00'), m('v0', '2098-12-25 07:11:00'))]
vals = {'q1': (120, 1), 'v1': (50, 0), 'q0': (1, 0), 'v0': (9, 0)}
now = datetime.datetime(2099, 1, 2, 8, 0, tzinfo=P.TZ); path = tempfile.mktemp()
rows, pend = P.update(now, pairs, vals.__getitem__, path)
assert [(r['key'], r['result']) for r in rows] == [('k1', '提問勝'), ('k0', '逾時')] and pend == ['k2'], (rows, pend)
rows, _ = P.update(now + datetime.timedelta(hours=2), pairs[:1], lambda i: (_ for _ in ()).throw(AssertionError('已凍結不得重讀')), path)
assert rows[0]['question_views'] == '120'
assert P.judge(105, 100, 25, 25) == '平' and P.judge(89, 100, 25, 25) == '提問負'
assert '樣本不足（1／15 對）' in P.summary(rows, pend)
bad = [dict(result='提問負', question_replies='0', video_replies='0')] * 15
assert '建議停提問文' in P.summary(bad, []) and '續跑' in P.summary([dict(bad[0], result='提問勝')] * 15, [])
d = tempfile.mkdtemp()
def w(name, head, lines): open(f'{d}/{name}', 'w', encoding='utf-8').write('\n'.join([head] + lines) + '\n')
w('posts.csv', 'key,platform,type,permalink', ['2099-02-01,threads,video_post,u/v1', '2099-02-01,threads,question_post,u/q1',
  '2099-02-01-trend,threads,video_post,u/v2', '2099-02-02,threads,video_post,u/v3', '2099-02-01,youtube,video_post,u/x', '2026-12-01,threads,video_post,u/v0'])
w('threads_posts.csv', 'post_id,at,media_type,is_question,permalink', ['v1,2099-02-01T07:12:00+08:00,VIDEO,0,u/v1', 'q1,2099-02-01T07:12:15+08:00,TEXT_POST,1,u/q1',
  'v2,2099-02-01T06:09:41+00:00,VIDEO,0,u/v2', 'q2,2099-02-01T14:09:55+08:00,TEXT_POST,1,u/q2',
  'v3,2099-02-02T07:12:00+08:00,VIDEO,0,u/v3', 'q3,2099-02-02T09:00:00+08:00,TEXT_POST,1,u/q3',
  'v0,2026-12-01T07:12:00+08:00,VIDEO,0,u/v0', 'q0,2026-12-01T07:12:05+08:00,TEXT_POST,1,u/q0'])
got = P.csv_pairs(d)
assert got == [('2099-02-01', m('q1', '2099-02-01 07:12:15'), m('v1', '2099-02-01 07:12:00')),
               ('2099-02-01-trend', m('q2', '2099-02-01 14:09:55'), m('v2', '2099-02-01 14:09:41'))], got
assert P.csv_pairs(tempfile.mkdtemp()) == []
print('OK')
