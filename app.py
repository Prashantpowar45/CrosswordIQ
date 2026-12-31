from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

from flask import Flask, flash, redirect, render_template_string, request, url_for

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from engine.pipeline import run_training, run_final
from learning.adaptive_optimizer import strategy_from_dict

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "crosswordiq-change-this-in-production")
DATA_DIR = Path(os.getenv("CROSSWORDIQ_DATA_DIR", "data"))
PUZZLE_DIR = DATA_DIR / "puzzles"
LOG_DIR = DATA_DIR / "logs"

PAGE = r"""
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CrosswordIQ — AI Puzzle Studio</title>
<style>
:root{color-scheme:dark;--bg:#080b14;--panel:#111827;--panel2:#151f32;--line:#25334a;--muted:#91a0b8;--text:#eef3ff;--cyan:#5eead4;--blue:#7c9cff;--danger:#fb7185}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 80% -10%,#1b3156 0,transparent 42%),var(--bg);color:var(--text);font:15px/1.55 Inter,ui-sans-serif,system-ui,Segoe UI,sans-serif}
.wrap{max-width:1120px;margin:auto;padding:34px 22px 60px}.top{display:flex;justify-content:space-between;align-items:center;gap:16px;margin-bottom:38px}.brand{display:flex;gap:12px;align-items:center;font-weight:800;font-size:19px;letter-spacing:-.4px}.logo{width:42px;height:42px;border-radius:13px;background:linear-gradient(135deg,#5eead4,#647cff);display:grid;place-items:center;color:#08111c;font-weight:900;font-size:21px}.pill{border:1px solid #24564f;color:var(--cyan);background:#0d2929;padding:6px 11px;border-radius:99px;font-size:12px}
h1{font-size:clamp(30px,5vw,48px);letter-spacing:-1.8px;line-height:1.1;margin:0 0 12px}.sub{color:var(--muted);max-width:650px;margin:0 0 28px}.accent{color:var(--cyan)}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:25px 0}.stat,.card{background:linear-gradient(145deg,#141e30,#0f1726);border:1px solid var(--line);border-radius:18px}.stat{padding:18px}.stat b{font-size:25px;display:block}.stat span{color:var(--muted);font-size:12px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.card{padding:22px}.card h2{font-size:18px;margin:0 0 5px}.desc{color:var(--muted);font-size:13px;margin:0 0 18px}.fields{display:grid;grid-template-columns:1fr 1fr;gap:10px}.field label{display:block;color:#a9b7cc;font-size:12px;margin:0 0 5px}.field input{width:100%;background:#080f1d;border:1px solid #2a3a53;color:var(--text);border-radius:10px;padding:11px;font:inherit}.field input:focus{outline:2px solid #3b8e91;border-color:transparent}
button{border:0;border-radius:11px;background:linear-gradient(100deg,#5eead4,#8ba5ff);color:#07121c;font-weight:800;padding:12px 17px;font:inherit;cursor:pointer;margin-top:16px}button:hover{filter:brightness(1.08)}.wide{width:100%}
.notice{padding:12px 15px;border-radius:12px;background:#172b32;border:1px solid #28565b;margin:12px 0 20px}.notice.error{background:#321a27;border-color:#713046}.section{margin-top:25px}.section-head{display:flex;align-items:center;justify-content:space-between}.muted{color:var(--muted);font-size:13px}.items{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin-top:12px}.item{padding:14px 16px;background:#101827;border:1px solid var(--line);border-radius:12px}.item strong{display:block}.item small{color:var(--muted)}.empty{padding:22px;border:1px dashed #34445d;border-radius:12px;color:var(--muted);margin-top:12px}
footer{margin-top:38px;color:#718099;font-size:12px;text-align:center}
@media(max-width:760px){.grid{grid-template-columns:1fr}.stats{grid-template-columns:1fr 1fr}.top{align-items:flex-start}.fields{grid-template-columns:1fr 1fr}}@media(max-width:420px){.stats{grid-template-columns:1fr}.wrap{padding:24px 15px}}
</style></head>
<body><main class="wrap">
<header class="top"><div class="brand"><div class="logo">C</div>CrosswordIQ <span class="muted">/ AI Puzzle Studio</span></div><span class="pill">● SYSTEM ONLINE</span></header>
<h1>Build smarter puzzles.<br><span class="accent">Powered by the news.</span></h1>
<p class="sub">An adaptive crossword engine that turns current affairs, sports and entertainment stories into connected puzzles — then evaluates how different player personas solve them.</p>
{% with messages=get_flashed_messages(with_categories=true) %}{% for category,message in messages %}<div class="notice {{'error' if category=='error' else ''}}">{{message}}</div>{% endfor %}{% endwith %}
<div class="stats"><div class="stat"><b>{{puzzle_count}}</b><span>Generated puzzles</span></div><div class="stat"><b>9 × 9</b><span>Grid dimensions</span></div><div class="stat"><b>3</b><span>Player personas evaluated</span></div></div>
<div class="grid">
<section class="card"><h2>01 / Training run</h2><p class="desc">Choose five unique news dates. The engine learns from simulated player feedback and saves an improved strategy.</p>
<form method="post" action="{{url_for('train')}}"><div class="fields">{% for i in range(1,6) %}<div class="field"><label>Training date {{i}}</label><input type="date" name="day{{i}}" required></div>{% endfor %}</div><button class="wide" type="submit">Run adaptive training ↗</button></form></section>
<section class="card"><h2>02 / Final evaluation</h2><p class="desc">Evaluate the trained strategy on three unseen news dates. Training must be completed first.</p>
<form method="post" action="{{url_for('final_eval')}}"><div class="fields">{% for i in range(1,4) %}<div class="field"><label>Evaluation date {{i}}</label><input type="date" name="day{{i}}" required></div>{% endfor %}</div><button class="wide" type="submit">Generate final puzzles ↗</button></form></section>
</div>
<section class="section"><div class="section-head"><h2>Recent puzzle files</h2><span class="muted">Stored in data/puzzles</span></div>
{% if puzzles %}<div class="items">{% for p in puzzles %}<div class="item"><strong>{{p.name}}</strong><small>{{p.date}} · {{p.size}}</small></div>{% endfor %}</div>{% else %}<div class="empty">No puzzle files yet. Start with a training run above.</div>{% endif %}</section>
<footer>CrosswordIQ · Adaptive News-Based Crossword Generation · Built with Python</footer>
</main></body></html>
"""

def _puzzles():
    PUZZLE_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for path in sorted(PUZZLE_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            items.append({"name": path.stem, "date": data.get("news_date", "Date unavailable"),
                          "size": f'{len(data.get("words", []))} words'})
        except (OSError, ValueError, TypeError):
            items.append({"name": path.stem, "date": "Unreadable metadata", "size": "—"})
    return items[:12]

@app.get("/")
def index():
    puzzles = _puzzles()
    return render_template_string(PAGE, puzzles=puzzles, puzzle_count=len(list(PUZZLE_DIR.glob("*.json"))))

@app.get("/healthz")
def health():
    return {"status": "ok", "service": "CrosswordIQ"}, 200

@app.post("/train")
def train():
    days = [request.form.get(f"day{i}", "").strip() for i in range(1, 6)]
    try:
        for d in days:
            date.fromisoformat(d)
        if len(set(days)) != 5:
            raise ValueError("Please select five different dates.")
        if not os.getenv("NEWSAPI_KEY"):
            raise ValueError("NEWSAPI_KEY is not configured on the hosting service.")
        run_training(days, input_dir=str(DATA_DIR / "news"), output_dir=str(DATA_DIR),
                     api_key=os.getenv("NEWSAPI_KEY", ""))
        flash("Training completed. The adaptive strategy and five training puzzles were saved.")
    except Exception as exc:
        flash(f"Training could not complete: {exc}", "error")
    return redirect(url_for("index"))

@app.post("/final")
def final_eval():
    days = [request.form.get(f"day{i}", "").strip() for i in range(1, 4)]
    try:
        for d in days:
            date.fromisoformat(d)
        if len(set(days)) != 3:
            raise ValueError("Please select three different dates.")
        strategy_path = LOG_DIR / "final_strategy.json"
        if not strategy_path.exists():
            raise ValueError("Run training first; no trained strategy was found.")
        strategy = strategy_from_dict(json.loads(strategy_path.read_text(encoding="utf-8")))
        run_final(days, strategy, input_dir=str(DATA_DIR / "news"), output_dir=str(DATA_DIR),
                  api_key=os.getenv("NEWSAPI_KEY", ""))
        flash("Final evaluation completed. Three final puzzles were saved.")
    except Exception as exc:
        flash(f"Final evaluation could not complete: {exc}", "error")
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
