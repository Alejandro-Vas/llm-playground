"""Модуль 12, этап 3: метрики + дашборд использования локальной LLM.

Что мерим:
- ответ: TTFT, ток/с, токены, latency, $ — тестовая генерация (POST /bench);
- модель: загружена?, сколько RAM, GPU/CPU, countdown keep_alive — Ollama /api/ps;
- железо: RAM (sysctl + vm_stat), CPU-нагрузка (top).

Запуск из корня репо:
    .venv/bin/python 12-observability/03_metrics_dashboard.py
Дашборд: http://localhost:8020
"""

import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx
import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from common.llm import get_client, get_model  # noqa: E402

PORT = 8020
OLLAMA = "http://localhost:11434"
PRICE_IN, PRICE_OUT = 0.15, 0.60  # $/1M — референс (gpt-4o-mini); локально = 0

app = FastAPI()
HISTORY: list[dict] = []  # последние 20 тестовых генераций


def run_shell(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return ""


def parse_int(s: str) -> int:
    # macOS в выводе vm_stat пишет числа с точкой: «Pages free: 3915.»
    try:
        return int(float(s.strip().rstrip(".")))
    except ValueError:
        return 0


def hardware() -> dict:
    """RAM: sysctl + vm_stat. «Занято» ≈ total − (free + inactive + speculative
    + purgeable): macOS прячет file-cache в reclaimable-страницах, иначе число
    будет завышено (в Activity Monitor «Memory Used» меньше)."""
    total = int(run_shell(["sysctl", "-n", "hw.memsize"]) or 0)
    page, free, inactive, speculative, purgeable = 16384, 0, 0, 0, 0
    for line in run_shell(["vm_stat"]).splitlines():
        if line.startswith("page size"):
            page = int(line.split("of")[1].split("bytes")[0].strip())
        elif line.startswith("Pages free:"):
            free = parse_int(line.split(":", 1)[1])
        elif line.startswith("Pages inactive:"):
            inactive = parse_int(line.split(":", 1)[1])
        elif line.startswith("Pages speculative:"):
            speculative = parse_int(line.split(":", 1)[1])
        elif line.startswith("Pages purgeable:"):
            purgeable = parse_int(line.split(":", 1)[1])
    used = max(0, total - (free + inactive + speculative + purgeable) * page)
    load = 100.0
    for line in run_shell(["top", "-l", "1", "-n", "0"]).splitlines():
        if line.startswith("CPU usage:"):
            for part in line.split(","):
                if "idle" in part:
                    load = 100.0 - float(part.replace("% idle", "").strip())
            break
    return {
        "ram_total_gb": round(total / 1e9, 1),
        "ram_used_gb": round(used / 1e9, 1),
        "cpu_load": round(load, 1),
    }


def ollama_state() -> dict:
    out = {"available": False, "version": None, "models_loaded": [], "library": []}
    try:
        r = httpx.get(f"{OLLAMA}/api/version", timeout=3)
        out["available"], out["version"] = True, r.json().get("version")
    except Exception:
        return out
    try:
        for m in httpx.get(f"{OLLAMA}/api/ps", timeout=3).json().get("models", []):
            out["models_loaded"].append(
                {
                    "name": m.get("name"),
                    "size_vram_gb": round(m.get("size_vram", 0) / 1e9, 2),
                    # processor (GPU/CPU) по API не отдаётся (только в CLI `ollama ps`):
                    # сигнал «какой ускоритель считает» — tok/s из /bench
                    "runner": m.get("runner", "?"),
                    "quantization": m.get("details", {}).get("quantization_level", "?"),
                    "context": m.get("context_length"),
                    "expires_at": m.get("expires_at"),
                }
            )
    except Exception:
        pass
    try:
        for m in httpx.get(f"{OLLAMA}/api/tags", timeout=3).json().get("models", []):
            out["library"].append({"name": m.get("name"), "size_gb": round(m.get("size", 0) / 1e9, 2)})
    except Exception:
        pass
    return out


@app.get("/metrics")
def metrics() -> dict:
    return {"hardware": hardware(), "ollama": ollama_state(), "history": HISTORY}


@app.post("/bench")
def bench() -> dict:
    """Тестовая генерация на 100 токенов: TTFT / ток-с / токены / latency / $.
    TTFT > 3с помечаем «холодный старт» (модель грузилась с диска)."""
    model, client = get_model(), get_client()
    t0, first, chunks = time.perf_counter(), None, 0
    usage = None
    stream = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "Перечисли 10 самых известных учёных XX века, по одному на строку."}],
        stream=True,
        max_tokens=100,
    )
    for chunk in stream:
        if chunk.usage:  # финальный чанк — бухгалтерия
            usage = chunk.usage
            continue
        if not chunk.choices:
            continue
        if chunk.choices[0].delta.content:
            chunks += 1
            if first is None:
                first = time.perf_counter() - t0
    total = time.perf_counter() - t0
    comp = usage.completion_tokens if usage else chunks
    entry = {
        "model": model,
        "ttft_s": round(first, 3) if first else None,
        "tps": round(comp / max(total - (first or 0), 0.01), 1) if first else 0,
        "tokens": comp,
        "latency_s": round(total, 2),
        "cost_usd": round((usage.prompt_tokens * PRICE_IN + comp * PRICE_OUT) / 1e6, 6) if usage else 0,
        "cold": bool(first and first > 3),
    }
    HISTORY.append(entry)
    del HISTORY[:-20]
    return entry


@app.get("/", response_class=HTMLResponse)
def dashboard() -> str:
    return PAGE


PAGE = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>LLM-дашборд: метрики + железо</title>
<style>
  :root { --bg:#0a0e14; --panel:#11161f; --border:#232c3b; --text:#e6ebf2;
          --muted:#8a97a8; --cyan:#38d4e8; --green:#3ddc97; --amber:#f5b84d; --red:#f4626e; }
  * { box-sizing:border-box; margin:0; padding:0; }
  body { background:var(--bg); color:var(--text); font-family:system-ui,sans-serif; padding:24px 16px; }
  .wrap { max-width:1000px; margin:0 auto; }
  h1 { font-size:1.35rem; } h1 span { color:var(--muted); font-size:.85rem; font-weight:400; }
  .grid { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-top:14px; }
  @media (max-width:760px){ .grid{grid-template-columns:1fr;} }
  .card { background:var(--panel); border:1px solid var(--border); border-radius:12px; padding:14px 16px; }
  .card h3 { font-size:.9rem; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; margin-bottom:10px; }
  .wide { grid-column:1/-1; }
  .bar { height:8px; background:#1a2333; border-radius:4px; overflow:hidden; margin:4px 0 8px; }
  .bar div { height:100%; background:var(--cyan); transition:width .5s; }
  .bar.cpu div { background:var(--amber); }
  .row { display:flex; justify-content:space-between; font-size:.82rem; color:var(--muted); }
  b { color:var(--text); }
  .bad { color:var(--red); font-weight:600; }
  .ok { color:var(--green); }
  .dim { color:var(--muted); font-size:.75rem; }
  button { background:var(--panel); border:1px solid var(--cyan); color:var(--cyan); border-radius:8px;
           padding:7px 14px; cursor:pointer; font-size:.85rem; }
  button:disabled { opacity:.4; cursor:wait; }
  table { width:100%; border-collapse:collapse; font-size:.82rem; }
  th,td { text-align:left; padding:6px 8px; border-bottom:1px solid var(--border); vertical-align:top; }
  th { color:var(--muted); font-weight:600; font-size:.75rem; text-transform:uppercase; }
</style>
</head>
<body>
<div class="wrap">
  <h1>LLM-дашборд <span id="upd">…</span></h1>
  <div class="grid">
    <div class="card"><h3>Модель (Ollama)</h3><div id="modelBody">…</div></div>
    <div class="card"><h3>Железо</h3>
      <div class="row"><span>RAM</span><span id="ramTxt">…</span></div>
      <div class="bar"><div id="ramBar" style="width:0%"></div></div>
      <div class="row"><span>CPU (система)</span><span id="cpuTxt">…</span></div>
      <div class="bar cpu"><div id="cpuBar" style="width:0%"></div></div>
      <div class="dim">GPU%: API не отдаёт — смотри tok/s из теста (сигнал ускорителя)</div>
    </div>
    <div class="card wide"><h3>Тестовая генерация (100 токенов)</h3>
      <button id="benchBtn">прогнать тест</button>
      <span id="benchOut" class="dim" style="margin-left:10px">ещё не мерили</span>
      <div id="spark" style="margin-top:8px"></div>
    </div>
    <div class="card wide"><h3>Зачем эти параметры</h3>
      <table>
        <tr><th>Параметр</th><th>Что отвечает</th></tr>
        <tr><td>TTFT</td><td>сколько пользователь ждёт первый символ; &gt;3с — холодный старт / модель грузилась</td></tr>
        <tr><td>ток/с</td><td>скорость <b>машины</b> (GPU/CPU, квантование), а не модели</td></tr>
        <tr><td>токены</td><td>деньги (cost $) и бюджет контекста: prompt + completion</td></tr>
        <tr><td>RAM модели</td><td>лезет ли модель в память (модуль 09: вес + KV-кэш)</td></tr>
        <tr><td>keep_alive (до выгрузки)</td><td>когда следующий запрос снова будет холодным (+5–15с)</td></tr>
        <tr><td>tok/s в /bench</td><td>сигнал «какой ускоритель считает»: ~30 = GPU (Metal), &lt;5 = CPU. API не отдаёт GPU% напрямую</td></tr>
        <tr><td>квантование (Q4_K_M)</td><td>почему RAM меньше «честных» размеров (модуль 09)</td></tr>
        <tr><td>RAM / CPU системы</td><td>что ещё ест память и нагрузку</td></tr>
      </table>
    </div>
  </div>
</div>
<script>
async function refresh() {
  try {
    const d = await (await fetch("/metrics")).json();
    document.getElementById("upd").textContent = "обновлено " + new Date().toLocaleTimeString();
    const o = d.ollama, h = d.hardware;
    let mb;
    if (!o.available) {
      mb = '<span class="bad">Ollama не запущена — ollama serve</span>';
    } else if (o.models_loaded.length) {
      const m = o.models_loaded[0];
      const left = Math.max(0, Math.floor((new Date(m.expires_at) - Date.now()) / 1000));
      const warn = left < 60 ? '<br><span class="bad">скоро выгрузится — следующий запрос будет холодным</span>' : '';
      mb = `<b>${m.name}</b> — загружена<br>RAM: <b>${m.size_vram_gb} GB</b> · <span class="ok">${m.runner}</span> · ${m.quantization} · контекст ${m.context}<br>` +
           `keep_alive: ${Math.floor(left / 60)}м ${left % 60}с до выгрузки${warn}<br>Ollama ${o.version}`;
    } else {
      mb = `Ollama ${o.version}: модель <b>НЕ загружена</b> — следующий запрос = холодный старт (+5–15с)<br>` +
           '<span class="dim">библиотека: ' + o.library.map(l => l.name + " (" + l.size_gb + " GB)").join(", ") + "</span>";
    }
    document.getElementById("modelBody").innerHTML = mb;
    const ramPct = Math.min(100, Math.round(100 * h.ram_used_gb / h.ram_total_gb));
    document.getElementById("ramTxt").textContent = h.ram_used_gb + " / " + h.ram_total_gb + " GB (" + ramPct + "%)";
    document.getElementById("ramBar").style.width = ramPct + "%";
    document.getElementById("cpuTxt").textContent = h.cpu_load + "%";
    document.getElementById("cpuBar").style.width = Math.min(100, h.cpu_load) + "%";
  } catch { document.getElementById("upd").textContent = "сервер недоступен"; }
}
setInterval(refresh, 3000); refresh();

async function drawSpark() {
  const d = await (await fetch("/metrics")).json();
  const pts = d.history, el = document.getElementById("spark");
  if (!pts.length) { el.innerHTML = ""; return; }
  const W = 300, H = 56, max = Math.max(...pts.map(p => p.tps));
  const step = W / Math.max(1, pts.length - 1);
  const line = pts.map((p, i) => (i * step).toFixed(1) + "," + (H - (p.tps / max) * (H - 8)).toFixed(1)).join(" ");
  el.innerHTML = '<svg width="' + W + '" height="' + H + '"><polyline points="' + line +
    '" fill="none" stroke="#38d4e8" stroke-width="2"/></svg> <span class="dim">ток/с по последним ' + pts.length + " тестам</span>";
}
document.getElementById("benchBtn").onclick = async () => {
  const b = document.getElementById("benchBtn");
  b.disabled = true; b.textContent = "генерация…";
  try {
    const r = await (await fetch("/bench", { method: "POST" })).json();
    document.getElementById("benchOut").innerHTML =
      "TTFT <b>" + r.ttft_s + "с</b> · ток/с <b>" + r.tps + "</b> · токенов <b>" + r.tokens +
      "</b> · latency <b>" + r.latency_s + "с</b> · ≈ <b>$" + r.cost_usd + "</b>" +
      (r.cold ? ' <span class="bad">холодный старт</span>' : "");
    drawSpark();
  } finally { b.disabled = false; b.textContent = "прогнать тест"; }
};
drawSpark();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    print(f"дашборд: http://localhost:{PORT}")
    uvicorn.run(app, port=PORT, log_level="warning")
