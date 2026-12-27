"""股號清除不得吃掉金額／年份（2026-12-27）：venv 不需要，python3 tests/test_strip_codes.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import strip_codes as s
keep = ['超過自中國的2895億美元，', '2025年11月至2026年10月的12個月，', '自台灣進口2933億美元。', '維持在2000點之上。', '約有1500家廠商，', '年增2500多件。', '規模達3000萬元。']
for codes in (None, set(), {'2330'}):
    for t in keep:
        assert s(t, codes) == t, (codes, t, s(t, codes))
assert s('台積電2330受惠，', {'2330'}) == '台積電受惠，'
assert s('台積電（2330）受惠，', set()) == '台積電受惠，'
assert s('台積電2330受惠，') == '台積電受惠，', '無名單時仍清緊鄰中文的代號'
assert s('目標價上看2895，', {'2330'}) == '目標價上看2895，', '名單外的數字保留'
print('OK')
