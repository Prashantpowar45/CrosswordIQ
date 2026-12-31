from __future__ import annotations

import json
import os
import threading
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

JOB_LOCK = threading.Lock()
JOB = {"running": False, "kind": "", "message": "Ready", "error": False, "current": 0, "total": 0, "date": "", "scores": {}}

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
.notice{padding:12px 15px;border-radius:12px;background:#172b32;border:1px solid #28565b;margin:12px 0 20px}.notice.error{background:#321a27;border-color:#713046}.section{margin-top:25px}.section-head{display:flex;align-items:center;justify-content:space-between}.muted{color:var(--muted);font-size:13px}.items{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin-top:12px}#play-grid{display:block}.item{padding:14px 16px;background:#101827;border:1px solid var(--line);border-radius:12px}.item strong{display:block}.item small{color:var(--muted)}.empty{padding:22px;border:1px dashed #34445d;border-radius:12px;color:var(--muted);margin-top:12px}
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
<section class="section"><div id="job-status" class="notice">Ready to generate puzzles.</div></section>
<section class="section"><div class="section-head"><h2>Recent puzzle files</h2><span class="muted">Stored in data/puzzles</span></div>
{% if puzzles %}<div class="items">{% for p in puzzles %}<div class="item"><strong>{{p.name}}</strong><small>{{p.date}} · {{p.size}}</small></div>{% endfor %}</div>{% else %}<div class="empty">No puzzle files yet. Start with a training run above.</div>{% endif %}</section>
<section class="section card" id="play-area">
<div class="section-head"><h2>03 / Play a crossword</h2><span class="muted">Interactive practice</span></div>
<p class="desc">Select a generated puzzle and solve each clue. Answers are checked privately by the server.</p>
<div class="field"><label for="puzzle-select">Choose puzzle</label><select id="puzzle-select" style="width:100%;background:#080f1d;border:1px solid #2a3a53;color:var(--text);border-radius:10px;padding:11px"></select></div>
<div id="play-grid" class="items"></div><div id="play-feedback" class="muted" style="margin-top:12px">Select a puzzle to begin.</div>
</section>
<section class="section card" id="analytics">
<div class="section-head"><h2>04 / Learning analytics</h2><span class="muted">Training and final evaluation</span></div>
<div id="report-summary" class="muted">Loading learning report…</div>
<div id="report-grid" class="items"></div>
</section>
<footer>CrosswordIQ · Adaptive News-Based Crossword Generation · Built with Python</footer>
<script>
async function refreshJob(){
  try{
    const response=await fetch("/status",{cache:"no-store"});
    const job=await response.json();
    const box=document.getElementById("job-status");
    box.textContent=job.message;
    box.className="notice"+(job.error?" error":"");
    if(job.total>0){const pct=Math.min(100,Math.round((job.current/job.total)*100));box.textContent+=" · "+pct+"%";}
    if(previousJobRunning&&!job.running)loadReport();
    previousJobRunning=job.running;
    document.querySelectorAll('form button').forEach(button=>{button.disabled=job.running;button.style.opacity=job.running?".55":"1";});
  }catch(e){}
}
let previousJobRunning=false;
refreshJob(); setInterval(refreshJob,3000);
const puzzleSelect=document.getElementById("puzzle-select"), playGrid=document.getElementById("play-grid"), playFeedback=document.getElementById("play-feedback");
let currentPuzzle=null, cellInputs={}, activeWord=null;
function coordsFor(w){const out=[];for(let i=0;i<w.length;i++)out.push([w.row-1+(w.direction==="down"?i:0),w.col-1+(w.direction==="across"?i:0)]);return out;}
function paintGrid(){
 playGrid.innerHTML="";
 const board=document.createElement("div");board.style.cssText="display:grid;grid-template-columns:repeat(9,minmax(0,1fr));gap:3px;width:min(100%,420px);margin:8px auto 22px;aspect-ratio:1";
 cellInputs={};
 currentPuzzle.grid.forEach((line,r)=>{[...line].forEach((ch,c)=>{const box=document.createElement("div");box.style.cssText="aspect-ratio:1;min-width:0;border-radius:4px;background:"+(ch==="#"?"#050914":"#e7edf8")+";display:grid;place-items:center";
 if(ch!=="#"){const input=document.createElement("input");input.maxLength=1;input.autocomplete="off";input.setAttribute("aria-label","Row "+(r+1)+" column "+(c+1));input.style.cssText="width:100%;height:100%;border:0;outline:0;text-align:center;background:transparent;color:#101827;font-weight:800;font-size:clamp(12px,3vw,20px);text-transform:uppercase;padding:0";
 input.addEventListener("input",()=>{input.value=input.value.toUpperCase().replace(/[^A-Z]/g,"").slice(-1);if(input.value&&activeWord){const cs=coordsFor(activeWord);const pos=cs.findIndex(([y,x])=>y===r&&x===c);if(pos>=0&&pos<cs.length-1){const next=cellInputs[cs[pos+1].join("-")];if(next)next.focus();}}});
 input.addEventListener("keydown",e=>{if(e.key==="Backspace"&&!input.value&&activeWord){const cs=coordsFor(activeWord);const pos=cs.findIndex(([y,x])=>y===r&&x===c);if(pos>0){e.preventDefault();const prev=cellInputs[cs[pos-1].join("-")];if(prev){prev.focus();prev.value="";}}}});
 box.appendChild(input);cellInputs[r+"-"+c]=input;}
 board.appendChild(box);});});
 playGrid.appendChild(board);
 const clues=document.createElement("div");clues.style.cssText="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px";
 currentPuzzle.words.forEach(w=>{const card=document.createElement("div");card.className="item";
 const title=document.createElement("strong");title.textContent=w.id+" · "+w.direction.toUpperCase()+" · "+w.length+" letters";
 const clue=document.createElement("p");clue.textContent=w.clue;clue.style.color="#a9b7cc";
 const row=document.createElement("div");row.style.display="flex";row.style.gap="8px";
 const focus=document.createElement("button");focus.textContent="Select clue";focus.style.marginTop="0";
 const check=document.createElement("button");check.textContent="Check";check.style.marginTop="0";
 const result=document.createElement("small");result.style.display="block";result.style.marginTop="7px";
 focus.onclick=()=>{activeWord=w;const cs=coordsFor(w);cs.forEach(([y,x])=>{const input=cellInputs[y+"-"+x];if(input)input.style.background="#b8f7e8";});setTimeout(()=>{const first=cellInputs[cs[0].join("-")];if(first)first.focus();},0);};
 check.onclick=async()=>{const guess=coordsFor(w).map(([y,x])=>(cellInputs[y+"-"+x]?.value||"")).join("");if(guess.length!==w.length||!guess){result.textContent="Fill all "+w.length+" cells first.";return;}
 try{const response=await fetch("/api/check-answer",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({puzzle_id:currentPuzzle.puzzle_id,word_id:w.id,guess})});const answer=await response.json();result.textContent=answer.message;result.style.color=answer.correct?"#5eead4":"#fb7185";}
 catch(e){result.textContent="Could not check answer.";result.style.color="#fb7185";}};
 row.append(focus,check);card.append(title,clue,row,result);clues.appendChild(card);
 });
 playGrid.appendChild(clues);playFeedback.textContent="Select a clue, type one letter per cell, then press Check.";
}
async function loadPuzzleList(){try{const r=await fetch("/api/puzzles");const d=await r.json();puzzleSelect.innerHTML="";
 d.puzzles.forEach(p=>{const o=document.createElement("option");o.value=p.id;o.textContent=p.id+" · "+p.date;puzzleSelect.appendChild(o);});
 if(d.puzzles.length)loadPlayablePuzzle();else playFeedback.textContent="No generated puzzles yet.";
 }catch(e){playFeedback.textContent="Could not load puzzles.";}}
async function loadPlayablePuzzle(){if(!puzzleSelect.value)return;try{
 const r=await fetch("/api/puzzles/"+encodeURIComponent(puzzleSelect.value));if(!r.ok)throw Error();currentPuzzle=await r.json();paintGrid();
 }catch(e){playFeedback.textContent="Unable to open this puzzle.";}}
puzzleSelect.addEventListener("change",loadPlayablePuzzle);loadPuzzleList();loadReport();
async function loadReport(){const root=document.getElementById("report-grid"),summary=document.getElementById("report-summary");
try{const response=await fetch("/api/report");if(!response.ok)throw Error();const report=await response.json();root.innerHTML="";
summary.textContent=report.training_rounds.length+" training rounds · "+report.final_puzzles.length+" final puzzles";
if(!report.training_rounds.length){root.textContent="No training report yet. Complete a training run first.";return;}
report.training_rounds.forEach(round=>{const card=document.createElement("div");card.className="item";
const title=document.createElement("strong");title.textContent="Round "+round.round+" · "+round.news_date;
const scores=document.createElement("p");scores.textContent=Object.entries(round.scores).map(([name,value])=>name.replaceAll("_"," ")+": "+value+"/8").join(" · ");scores.style.color="#a9b7cc";
const mean=document.createElement("small");mean.textContent="Mean solved: "+Number(round.mean_solved||0).toFixed(1)+"/8 · Strategy revision: "+(round.strategy_after?.revision??"—");
card.append(title,scores,mean);root.appendChild(card);});
report.final_puzzles.forEach(p=>{const card=document.createElement("div");card.className="item";
const title=document.createElement("strong");title.textContent="Final · "+p.news_date;
const scores=document.createElement("p");scores.textContent=Object.entries(p.scores).map(([name,value])=>name.replaceAll("_"," ")+": "+value+"/8").join(" · ");scores.style.color="#a9b7cc";card.append(title,scores);root.appendChild(card);});
}catch(e){summary.textContent="Learning analytics are not available yet.";}}

</script>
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


@app.get("/api/puzzles")
def api_puzzles():
    items = []
    for path in sorted(PUZZLE_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            items.append({"id": path.stem, "date": data.get("news_date", "Date unavailable")})
        except (OSError, ValueError, TypeError):
            items.append({"id": path.stem, "date": "Metadata unavailable"})
    return {"puzzles": items}

@app.get("/api/puzzles/<puzzle_id>")
def api_puzzle_detail(puzzle_id):
    if not puzzle_id.replace("-", "").replace("_", "").isalnum():
        return {"error": "Invalid puzzle id"}, 400
    path = (PUZZLE_DIR / f"{puzzle_id}.json").resolve()
    if path.parent != PUZZLE_DIR.resolve() or not path.is_file():
        return {"error": "Puzzle not found"}, 404
    try:
        puzzle = json.loads(path.read_text(encoding="utf-8"))
        words = [{"id": w["id"], "direction": w["direction"], "row": w["row"], "col": w["col"], "length": len(w["answer"]), "clue": w["clue"]}
                 for w in puzzle["words"]]
        return {"puzzle_id": path.stem, "grid": ["".join("#" if c == "#" else "." for c in row) for row in puzzle["grid"]], "words": words}
    except (OSError, ValueError, KeyError, TypeError):
        return {"error": "Puzzle file is invalid"}, 422

@app.post("/api/check-answer")
def api_check_answer():
    payload = request.get_json(silent=True) or {}
    puzzle_id, word_id = str(payload.get("puzzle_id", "")), str(payload.get("word_id", ""))
    guess = str(payload.get("guess", "")).strip().upper()
    if not puzzle_id.replace("-", "").replace("_", "").isalnum() or not word_id:
        return {"correct": False, "message": "Invalid request."}, 400
    path = (PUZZLE_DIR / f"{puzzle_id}.json").resolve()
    if path.parent != PUZZLE_DIR.resolve() or not path.is_file():
        return {"correct": False, "message": "Puzzle not found."}, 404
    try:
        puzzle = json.loads(path.read_text(encoding="utf-8"))
        word = next((w for w in puzzle["words"] if w["id"] == word_id), None)
        if word is None:
            return {"correct": False, "message": "Clue not found."}, 404
        if not guess.isalpha() or len(guess) != len(word["answer"]):
            return {"correct": False, "message": f"Answer must be {len(word['answer'])} letters."}
        correct = guess == word["answer"].upper()
        return {"correct": correct, "message": "Correct! Nice work." if correct else "Not quite. Try again."}
    except (OSError, ValueError, KeyError, TypeError):
        return {"correct": False, "message": "Puzzle file is invalid."}, 422


@app.get("/api/report")
def api_report():
    training_path = LOG_DIR / "improvement_log.json"
    training_rounds = []
    if training_path.is_file():
        try:
            training_rounds = json.loads(training_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            training_rounds = []
    final_puzzles = []
    for path in sorted(PUZZLE_DIR.glob("final-*.json")):
        try:
            puzzle = json.loads(path.read_text(encoding="utf-8"))
            final_puzzles.append({
                "id": path.stem,
                "news_date": puzzle.get("news_date", "Date unavailable"),
                "scores": {play.get("persona", "unknown"): int(play.get("words_solved", 0))
                           for play in puzzle.get("plays", [])}
            })
        except (OSError, ValueError, TypeError):
            continue
    return {"training_rounds": training_rounds, "final_puzzles": final_puzzles}

@app.get("/healthz")
def health():
    return {"status": "ok", "service": "CrosswordIQ"}, 200

def _record_progress(kind, current, total, day, scores):
    score_text = " · ".join(f"{persona}: {score}/8" for persona, score in scores.items())
    with JOB_LOCK:
        JOB.update(
            running=True,
            kind=kind,
            current=current,
            total=total,
            date=day,
            scores=scores,
            message=f"{kind.title()} round {current}/{total} · {day}" + (f" · {score_text}" if score_text else ""),
            error=False
        )


def _run_job(kind, days):
    try:
        with JOB_LOCK:
            JOB.update(running=True, kind=kind, message=f"{kind.title()} started. Processing news and building puzzles…", error=False, current=0, total=(5 if kind == "training" else 3), date="", scores={})
        if kind == "training":
            run_training(days, input_dir=str(DATA_DIR / "news"), output_dir=str(DATA_DIR),
                         api_key=os.getenv("NEWSAPI_KEY", ""), progress_callback=_record_progress)
            message = "Training completed successfully. Five training puzzles and the learned strategy were saved."
        else:
            strategy_path = LOG_DIR / "final_strategy.json"
            if not strategy_path.exists():
                raise ValueError("Run training first; no trained strategy was found.")
            strategy = strategy_from_dict(json.loads(strategy_path.read_text(encoding="utf-8")))
            run_final(days, strategy, input_dir=str(DATA_DIR / "news"), output_dir=str(DATA_DIR),
                      api_key=os.getenv("NEWSAPI_KEY", ""), progress_callback=_record_progress)
            message = "Final evaluation completed successfully. Three final puzzles were saved."
        with JOB_LOCK:
            JOB.update(running=False, current=JOB.get("total", 0), message=message, error=False)
    except Exception as exc:
        with JOB_LOCK:
            JOB.update(running=False, message=f"{kind.title()} failed: {type(exc).__name__}: {exc}", error=True)

def _start_job(kind, days, expected_count):
    missing_news_files = [
        day for day in days
        if not (DATA_DIR / "news" / f"{day}.json").is_file()
    ]
    if missing_news_files and not os.getenv("NEWSAPI_KEY"):
        missing = ", ".join(missing_news_files)
        raise ValueError(
            "NEWSAPI_KEY is missing and local news files were not found for: "
            f"{missing}. Add the key in Render → Environment or provide "
            "data/news/YYYY-MM-DD.json files."
        )
    if len(set(days)) != expected_count:
        raise ValueError(f"Please select {expected_count} different dates.")
    today = date.today()
    for day in days:
        parsed = date.fromisoformat(day)
        if parsed > today:
            raise ValueError(f"{day} is in the future. Choose dates up to today.")
    with JOB_LOCK:
        if JOB["running"]:
            raise ValueError("A job is already running. Please wait until it finishes.")
        JOB.update(running=True, kind=kind, message=f"{kind.title()} queued…", error=False)
    thread = threading.Thread(target=_run_job, args=(kind, days), daemon=True)
    thread.start()

@app.get("/status")
def status():
    with JOB_LOCK:
        return dict(JOB), 200

@app.post("/train")
def train():
    days = [request.form.get(f"day{i}", "").strip() for i in range(1, 6)]
    try:
        if any(not d for d in days):
            raise ValueError("Please select all five training dates.")
        _start_job("training", days, 5)
        flash("Training started in the background. Progress will appear below the forms.")
    except Exception as exc:
        flash(f"Training could not start: {exc}", "error")
    return redirect(url_for("index"))

@app.post("/final")
def final_eval():
    days = [request.form.get(f"day{i}", "").strip() for i in range(1, 4)]
    try:
        if any(not d for d in days):
            raise ValueError("Please select all three evaluation dates.")
        _start_job("final evaluation", days, 3)
        flash("Final evaluation started in the background. Progress will appear below the forms.")
    except Exception as exc:
        flash(f"Final evaluation could not start: {exc}", "error")
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
