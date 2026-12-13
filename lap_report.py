"""lap_report.py - Saves the lap analysis as a web page and opens it in your browser.

    python lap_report.py
    python lap_report.py --data-dir sample_data
"""
import argparse
import html
import webbrowser
from pathlib import Path

import matplotlib

from lap_improver import DATA_DIR, MISTAKE_TEXT, analyze, coaching_tips, plot_delta

matplotlib.use("Agg")   # draw the plot to a file instead of a window

PAGE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Lap Coach - {track}</title>
<style>
  body {{ font-family: Segoe UI, Arial, sans-serif; background: #14161b; color: #e8eaed;
         max-width: 1000px; margin: 30px auto; padding: 0 20px; }}
  h1 {{ margin-bottom: 4px; }}  .sub {{ color: #8a919c; margin-top: 0; }}
  h2 {{ color: #ffb000; margin-top: 32px; }}
  .tip {{ background: #1e222a; border-radius: 8px; padding: 12px 16px; margin: 8px 0; }}
  .tip b {{ color: #ffb000; }}
  table {{ border-collapse: collapse; width: 100%; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid #2a2f38; }}
  th {{ color: #8a919c; font-weight: normal; }}
  .bad {{ color: #ff4d4d; }}  .good {{ color: #3ddc97; }}
  img {{ width: 100%; border-radius: 8px; background: white; }}
</style></head><body>
<h1>{track} &middot; {car}</h1>
<p class="sub">Best lap {best} (lap {best_lap}) &middot; compared against {n} laps
 &middot; {corners} corners found</p>
<h2>Coaching tips</h2>
{tips}
<h2>Time lost per corner</h2>
<table><tr><th>Corner</th><th>Apex</th><th>Avg lost</th><th>Laps losing</th><th>Main issue</th></tr>
{rows}
</table>
<h2>Time delta vs best lap</h2>
<img src="delta.png" alt="Time delta plot">
</body></html>
"""


def build_report(res, out_dir):
    """Write report.html and delta.png into out_dir; return the page's path."""
    out_dir = Path(out_dir)
    plot_delta(res, save_to=out_dir / "delta.png")
    n = len(res["laps"])

    tips = "".join(f'<div class="tip"><b>{i}.</b> {html.escape(t["text"])} '
                   f'(worth ~{t["lost_s"]:.2f} s per lap)</div>'
                   for i, t in enumerate(coaching_tips(res), start=1))
    tips = tips or "<p>No consistent time loss found. Nice driving!</p>"

    rows = []
    for s in res["summary"]:
        issue = "-"
        if s["mistakes"]:
            code, count, size = s["mistakes"][0]
            issue = f"{MISTAKE_TEXT[code].format(size)} ({count}/{n} laps)"
        cls = "bad" if s["consistent"] else ("good" if s["avg_lost_s"] < 0 else "")
        rows.append(f'<tr><td>{s["corner"]}</td><td>{s["at_m"]:.0f} m</td>'
                    f'<td class="{cls}">{s["avg_lost_s"]:+.3f} s</td>'
                    f'<td>{s["laps_losing"]}/{n}</td><td>{html.escape(issue)}</td></tr>')

    page = PAGE.format(track=html.escape(res["track"]), car=html.escape(res["car"]),
                       best=res["best"]["lap_time"], best_lap=res["best"]["lap_number"],
                       n=n, corners=len(res["corners"]), tips=tips, rows="\n".join(rows))
    path = out_dir / "report.html"
    path.write_text(page, encoding="utf-8")
    return path


def main():
    parser = argparse.ArgumentParser(description="Build a web page report of your laps.")
    parser.add_argument("--data-dir", default=DATA_DIR, help="folder containing laps.csv")
    args = parser.parse_args()

    path = build_report(analyze(args.data_dir), args.data_dir)
    print(f"Report saved to {path}")
    webbrowser.open(path.resolve().as_uri())


if __name__ == "__main__":
    main()