"""以 formulas 庫實算 xlsx 公式（本機無 LibreOffice），對照獨立手算。用法: verify_xlsx.py xlsx路徑"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(1, 1))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, formulas, openpyxl
f = sys.argv[1]; wb = openpyxl.load_workbook(f)
for ws in wb:
    n = sum(1 for r in ws.iter_rows() for c in r if isinstance(c.value, str) and c.value.startswith('='))
    print(ws.title, '公式數', n)
ws = wb['試算']
for r in ws.iter_rows(min_row=1, max_row=14):
    print([ (c.value if not (isinstance(c.value,str) and len(c.value)>40) else c.value[:40]) for c in r][:7])
xl = formulas.ExcelModel().loads(f).finish(); sol = xl.calculate(); xl.write(dirpath='/tmp/claude-1007/xlsx_calc')
