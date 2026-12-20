"""Run all non-regression test levels and publish a linked execution overview."""
from datetime import datetime
from html import escape
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / 'tests' / 'test_report'
LEVELS = [('UT','unit','unit'), ('CT','component','component'),
          ('CIT','cit','component_integration'), ('UI','ui','ui'),
          ('ST','system','system')]
LABELS = ('Selected tests','Passed','Failed','Skipped','Errors','Not run')


def main():
    REPORT.mkdir(parents=True, exist_ok=True)
    output = REPORT / 'All_Test_Summary_report.html'
    output.unlink(missing_ok=True)
    rows = []
    totals = [0]*6
    success = True
    for prefix, runner, folder in LEVELS:
        summary = REPORT / folder / f'{prefix}_Summary_report.html'
        xml = REPORT / folder / f'{prefix}_results.xml'
        values = None
        try:
            summary.unlink(missing_ok=True)
            xml.unlink(missing_ok=True)
            print(f'\n=== {prefix} ===', flush=True)
            code = subprocess.run([sys.executable, '-m', f'tests.runners.run_{runner}'], cwd=ROOT).returncode
            if summary.is_file():
                source = summary.read_text(encoding='utf-8')
                metrics = dict(re.findall(r'<div class="metric"><span>([^<]+)</span><strong>(\d+)</strong></div>', source))
                values = [int(metrics[label]) for label in LABELS]
                if values[0] != sum(values[1:]):
                    raise ValueError('Inconsistent summary counts')
            ok = code == 0 and values is not None and values[0] > 0 and values[0] == values[1]
        except (OSError, ValueError, KeyError) as exc:
            print(f'{prefix}: {exc}', file=sys.stderr)
            values = None
            ok = False
        success &= ok
        if values is not None:
            totals = [a+b for a,b in zip(totals, values)]
        counts = [values[0]-values[3]-values[5], values[1], values[2]+values[4]] if values is not None else ['—']*3
        link = f'<a href="{folder}/{prefix}_Summary_report.html">Summary report</a>' if summary.is_file() else 'Unavailable'
        rows.append(f'<tr><td>{prefix}</td>'+''.join(f'<td>{v}</td>' for v in counts)+f'<td>{"PASS" if ok else "INCOMPLETE / FAIL"}</td><td>{link}</td></tr>')
    executed = totals[0]-totals[3]-totals[5]
    failed = totals[2]+totals[4]
    status = 'PASS' if success else 'FAIL / INCOMPLETE'
    output.write_text(f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>All Test Summary Report</title><style>
body{{font:15px Arial,sans-serif;background:#f3f6fa;color:#183454;margin:40px}}main{{max-width:960px;margin:auto;background:white;padding:30px;border-radius:8px}}table{{border-collapse:collapse;width:100%}}th,td{{padding:12px;border-bottom:1px solid #dce3eb;text-align:left}}th{{background:#183454;color:white}}tfoot{{font-weight:bold;background:#eef2f7}}a{{color:#155b91}}.metrics{{display:flex;gap:24px;flex-wrap:wrap}}.metrics p{{background:#eef2f7;padding:18px;flex:1}}strong{{font-size:24px}}</style></head><body><main><h1>All Test Summary Report</h1><p>{escape(datetime.now().astimezone().isoformat(timespec='seconds'))} | Overall: {status}</p><div class="metrics"><p>Executed<br><strong>{executed}</strong></p><p>Passed<br><strong>{totals[1]}</strong></p><p>Failed<br><strong>{failed}</strong></p></div><table><thead><tr><th>Test level</th><th>Executed</th><th>Passed</th><th>Failed</th><th>Status</th><th>Details</th></tr></thead><tbody>{''.join(rows)}</tbody><tfoot><tr><td>Total (available results)</td><td>{executed}</td><td>{totals[1]}</td><td>{failed}</td><td colspan="2">{status}</td></tr></tfoot></table><p>Core Regression excluded. Counts use selected test cases, not additional subtests. Failed includes errors. Skipped: {totals[3]}; not run: {totals[5]}. Unavailable results are excluded from totals and prevent overall PASS.</p></main></body></html>''', encoding='utf-8')
    print(f'\n{status}: {output}')
    return 0 if success else 1


if __name__ == '__main__':
    raise SystemExit(main())
