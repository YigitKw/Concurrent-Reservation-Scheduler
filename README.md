English | [Türkçe](README.tr.md)

# Registration Week Reservation Server

## 1. Overview

During university registration weeks, shared rooms, laboratories, and GPU clusters receive concurrent reservation, multi-slot package, and cancellation requests. When a bounded number of worker units handle those requests, the scheduling policy sets both waiting times and allocation outcomes. Multi-threaded execution also creates race conditions if resource and user quota locks are acquired without a fixed global order.

This repository implements a server and browser interface using Python 3.11+ standard library modules (`threading`, `queue`, `heapq`, `http.server`, `json`, `dataclasses`, `unittest`) and HTML, CSS, and Vanilla JavaScript without external dependencies (`pip` or `npm`). All scheduling and reservation rules run on the server in [rezervasyon/](rezervasyon/). The browser layer in [web/static/](web/static/) only sends requests to the JSON API and renders server responses.

The system operates in two modes:

1. **Deterministic Simulation Mode (`K1-K8`):** Advances simulated time in milliseconds across discrete event timestamps under four policies (`FCFS`, `SJF`, aging `ONCELIK`, and `RR`). On the 8-request specification fixture ([ornekler/ornek/](ornekler/ornek/)), output matches `beklenen_sonuclar.jsonl` at the byte level.
2. **Concurrent Live Mode (`K9`):** Executes workers as OS threads (`threading.Thread`) using per-user and per-slot locks ordered canonically, with post-run single-threaded log replay verification (`K9-5`). Across 50 consecutive stress runs in `test_canli.py`, all runs pass replay verification.

---

## 2. System Architecture

The codebase separates domain rules, HTTP delivery, and browser visualization across three layers (Figure 1).

```mermaid
flowchart TD
    subgraph UI["Presentation Layer (web/static/)"]
        SIM["Simulation & Timeline (cizelge.js, gezinme.js, tablo.js)"]
        CMP["Policy Comparison (karsilastir.js)"]
        LIV["Live Mode & Replay Log (canli.js)"]
        APP["State & Theme Store (durum.js, api.js)"]
    end

    subgraph API["HTTP & API Layer (web/sunucu.py)"]
        HTTP["ThreadingHTTPServer JSON REST Endpoints"]
    end

    subgraph CORE["Core Engine (rezervasyon/)"]
        MDL["Models & Validation (model.py)"]
        KRL["Reservation & Quota Rules (kurallar.py)"]
        POL["Scheduling Policies (politikalar.py)"]
        DES["Discrete-Event Simulator (simulasyon.py)"]
        CNL["Fine-Grained Live Workers (canli.py)"]
        RPL["Single-Thread Replay Verifier (replay.py)"]
        OUT["JSONL Writer & CLI (cikti.py, __main__.py)"]
    end

    UI -->|"JSON / HTTP"| API
    API --> DES
    API --> CNL
    API --> RPL
    API --> OUT
    DES --> POL
    DES --> KRL
    CNL --> KRL
    RPL --> KRL
    KRL --> MDL
```

*Figure 1. Three-layer separation keeping all business rules in the core Python package.*

### Module Responsibilities

- **`rezervasyon/model.py`:** Parses initial JSON settings and JSON Lines request streams into immutable `@dataclass` instances (`Rol`, `Ayarlar`, `Talep`). Enforces `K1` parameter bounds (`isci_sayisi` in `[1, 256]`, `kuantum_ms >= 1`, `baglam_ms >= 0`, `yaslanma_ms >= 1`) and validates request structures.
- **`rezervasyon/kurallar.py`:** Implements `RezervasyonDurumu` and `statik_denetim` for `K7` slot ownership, role quotas, atomic packages of 2 or 3 items, and `K8` error precedence (`GECERSIZ_PAKET`, `BULUNAMADI`, `SLOT_DOLU`, `KOTA_DOLU`, `SAHIP_DEGIL`).
- **`rezervasyon/politikalar.py`:** Implements ready-queue index selection for `FCFS`, `SJF`, aging `ONCELIK`, and `RR` (`K3`).
- **`rezervasyon/simulasyon.py`:** Runs the discrete-event loop (`K2`), context switching (`K4`), completion-time state commits (`K5`), and summary metrics (`K6`), and builds `t`-instant system snapshots for the timeline inspector.
- **`rezervasyon/canli.py`:** Runs worker threads over a shared `queue.Queue`, acquires user and slot locks in canonical tuple order (`K9`), and assigns an atomic log sequence number before releasing data locks.
- **`rezervasyon/replay.py`:** Re-executes `gunluk.jsonl` sequentially on a fresh `RezervasyonDurumu` in ascending `sira` order and verifies that every `durum` and `kod` field matches (`K9-5`).
- **`web/sunucu.py`:** Exposes `ThreadingHTTPServer` with a `10 MiB` body guard and static path confinement. Endpoints are `GET /api/ornekler`, `GET /api/ornek/<ad>`, `GET /api/canli/durum?id=...`, `POST /api/parametreler`, `POST /api/simule`, `POST /api/an`, `POST /api/karsilastir`, and `POST /api/canli/baslat`.

---

## 3. Core Scheduling, Concurrency, and Rules

### Deterministic Event Loop (`K2-K6`)

Simulation advances directly to `t = min(next_chunk_finish, next_arrival)` using a min-heap (`heapq`). At each event timestamp `t`, [rezervasyon/simulasyon.py](rezervasyon/simulasyon.py) executes four ordered phases:

```text
while (t := next_event_time()) is not None:
    finishing = sorted(chunks_ending_at(t), key=lambda p: p["no"])
    preempted = []
    for p in finishing:
        if remaining[p["no"]] == 0:
            state.apply(requests[p["no"]])         # K5: commit at bitis_ms
        else:
            preempted.append(requests[p["no"]])    # unfinished RR request
    ready_queue.extend(arrivals_at(t))             # sorted by ascending no
    ready_queue.extend(preempted)                  # RR tail requeue after new arrivals
    for worker in workers:                         # ascending worker number 1..W
        if worker.chunk is not None or not ready_queue:
            continue
        req = ready_queue.pop(policy.select(settings, ready_queue, t))
        ctx = settings.baglam_ms if worker.last_req not in (None, req.no) else 0
        run_ms = slice_duration(settings, remaining[req.no])
        worker.last_req = req.no
        schedule_finish(t + ctx + run_ms, worker.no)
```

Key scheduling rules verified by [testler/test_simulasyon.py](testler/test_simulasyon.py):

- **Context Switch (`K4`):** Applied only when a worker runs a request different from its previous request. Never charged on a worker's first request or consecutive slices of the same RR request. If the first slice includes a context switch, `baslama_ms` equals the end of that context switch (`t + baglam_ms`). `bekleme_ms` equals elapsed wall-clock time minus `islem_ms`, so it includes context-switch time.
- **Policy Tie-Breaking (`K3`):**
  - `FCFS`: Earliest arrival `(varis_ms, no)`.
  - `SJF`: Shortest service time `(islem_ms, varis_ms, no)`.
  - `RR`: Queue head index `0` for up to `min(kalan_ms, kuantum_ms)` ms.
  - `ONCELIK`: Effective priority formula below, selecting highest `(-P_effective(t), varis_ms, no)`. Undefined users receive `P_role = 0`:

$$P_{\text{etkin}}(t) = P_{\text{rol}} + \left\lfloor \frac{t - t_{\text{varış}}}{\Delta_{\text{yaş}}} \right\rfloor$$

- **Reservation and Error Order (`K7-K8`):** Package requests require 2 or 3 unique `{kaynak, slot}` dictionaries and follow atomic commit semantics. Validation runs strictly in completion order: `GECERSIZ_PAKET` before `BULUNAMADI`, then for `iptal` `SAHIP_DEGIL`, and for `rezervasyon`/`paket` `SLOT_DOLU` before `KOTA_DOLU`. Accepted (`TAMAM`) JSONL lines omit the `kod` field.

### Fine-Grained Locking and Deadlock Prevention (`K9`)

In live mode, worker threads sleep for `talep.islem_ms / 1000` seconds without holding any lock. After sleeping, `statik_denetim` filters undefined users and malformed packages without querying lock tables.

For valid requests, [rezervasyon/canli.py](rezervasyon/canli.py) replaces a coarse global lock with per-user locks (`user_locks[u]`) and per-slot locks (`slot_locks[(kaynak, slot)]`). Every request acquires all needed locks in strict canonical tuple order and releases them in reverse order:

$$\kappa(k) = \begin{cases} (0, \text{kullanici}) & \text{user quota lock} \\ (1, \text{kaynak}, \text{slot}) & \text{slot ownership lock} \end{cases}$$

Because the key ordering `(0, u) < (1, r, s)` forms a total order across all resources, Coffman's circular-wait condition cannot hold. Immediately after updating memory and before releasing the canonical locks, the worker acquires a short `log_lock`, assigns `sira += 1`, and appends the JSONL entry. Because state mutation order matches log order, sequential replay in [rezervasyon/replay.py](rezervasyon/replay.py) reproduces identical `durum` and `kod` outcomes.

---

## 4. Web Interface

The browser interface in [web/static/index.html](web/static/index.html) provides a collapsible left sidebar (`Ctrl+B`), compact control strip, and light/dark theme switch (`#btn-tema-degistir`) across three focused views:

1. **Simulation View:** Interactive HTML5 Canvas worker timeline (`zoom`/`pan`, 45-degree context-switch hatching, solid green borders for `TAMAM`, dashed red borders for `RED`), event-driven time navigator, right-hand inspector (`[Anlık Durum | K2 Adımları]`), and sortable request table linked bidirectionally with timeline blocks. Parameter inputs dynamically show `kuantum_ms` only for `RR` and `yaslanma_ms` only for `ONCELIK`.
2. **Policy Comparison View:** Four-column summary cards highlighting the lowest total waiting policy alongside a per-request `(bekleme/bitiş)` matrix with a filter for requests whose outcome changes across policies.
3. **Live Mode View:** Starts concurrent execution against `POST /api/canli/baslat`, includes a `5 Kez Art Arda Çalıştır` button to observe race-induced acceptance variations across runs, displays live `gunluk.jsonl` rows ordered by `sira`, and reports `K9-5` replay verification (`Geçti (X/Y)`).

A slide-over editor drawer (`Başlangıç / JSON Belgesini Gör`) inspects, edits, or uploads `baslangic.json` and `talepler.jsonl` fixtures directly in the browser.

---

## 5. Getting Started

### Prerequisites

- **Python:** Version 3.11 or newer.
- **Dependencies:** None (standard library only; no `pip install` or `npm install`).

### Step 1: Run CLI Modes (Simulation and Live)

Linux / macOS / Git Bash:
```bash
chmod +x calistir.sh arayuz.sh
./calistir.sh ornekler/ornek/baslangic.json ornekler/ornek/talepler.jsonl > sonuclar.jsonl
./calistir.sh ornekler/ornek/baslangic.json ornekler/ornek/talepler.jsonl --canli > gunluk.jsonl
```

Windows Command Prompt (`cmd.exe`):
```bat
calistir.bat ornekler\ornek\baslangic.json ornekler\ornek\talepler.jsonl > sonuclar.jsonl
calistir.bat ornekler\ornek\baslangic.json ornekler\ornek\talepler.jsonl --canli > gunluk.jsonl
```

Windows PowerShell (use `cmd /c` so output redirection writes UTF-8 rather than UTF-16LE):
```powershell
cmd /c "calistir.bat ornekler\ornek\baslangic.json ornekler\ornek\talepler.jsonl > sonuclar.jsonl"
cmd /c "calistir.bat ornekler\ornek\baslangic.json ornekler\ornek\talepler.jsonl --canli > gunluk.jsonl"
```

Direct Python module invocation:
```bash
python -m rezervasyon ornekler/ornek/baslangic.json ornekler/ornek/talepler.jsonl > sonuclar.jsonl
python -m rezervasyon ornekler/ornek/baslangic.json ornekler/ornek/talepler.jsonl --canli > gunluk.jsonl
```

Optional CLI flags allow parameter overrides without editing JSON files: `--politika RR --isci 4 --kuantum 20 --baglam 5 --yaslanma 50`.

### Step 2: Launch the Web Interface

```bash
# Linux / macOS
./arayuz.sh 8000

# Windows
arayuz.bat 8000

# Cross-platform direct module launch
python -m web.sunucu 8000
```

Open `http://127.0.0.1:8000` in a browser. Set `HOST` or `PORT` environment variables to change binding, or `REZ_HTTP_LOG=1` to enable per-request HTTP console logs.

---

## 6. Verification and Helper Commands

### Automated Test Suite and Output Checkers

Run all 72 unit, integration, HTTP API, CLI, live concurrency, and code-hygiene tests:
```bash
python -m unittest discover -s testler -v
```

Verify deterministic simulation output field-by-field and type-by-type (`int` vs `bool` vs `str`) using [dogrula.py](dogrula.py):
```bash
python dogrula.py ornekler/ornek/beklenen_sonuclar.jsonl sonuclar.jsonl
```

Verify live mode `gunluk.jsonl` consistency with single-threaded replay (`K9-5`):
```bash
python dogrula.py --canli ornekler/ornek/baslangic.json ornekler/ornek/talepler.jsonl gunluk.jsonl
```

Verify custom test scenarios individually:
```bash
python -m rezervasyon testler/senaryolar/yogun_yuk/baslangic.json testler/senaryolar/yogun_yuk/talepler.jsonl > sonuclar_yogun.jsonl
python dogrula.py testler/senaryolar/yogun_yuk/beklenen_sonuclar.jsonl sonuclar_yogun.jsonl
```

### Measured Benchmark Results

On the 8-request reference scenario (`isci_sayisi=2`, `kuantum_ms=20`, `baglam_ms=5`, `yaslanma_ms=50`), policy selection alters 4 out of 8 request outcomes (`#1`, `#3`, `#4`, `#5`) because state commits occur at `bitis_ms`:

| Policy | Total Time (ms) | Total Wait (ms) | Max Wait (ms) | Context Switches | Accepted (`TAMAM`) | Rejected (`RED`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `FCFS` | 105 | 195 | 40 | 6 | 5 | 3 |
| `SJF` | 100 | 140 | 60 | 6 | 4 | 4 |
| `ONCELIK` | 100 | 210 | 50 | 6 | 5 | 3 |
| `RR` | 105 | 225 | 55 | 9 | 5 | 3 |

Summary measurements across the four additional scenarios in [testler/senaryolar/](testler/senaryolar/):

| Scenario | Requests | `FCFS` Wait / `TAMAM` | `SJF` Wait / `TAMAM` | `ONCELIK` Wait / `TAMAM` | `RR` Wait / `TAMAM` | Outcome Diff | Replay Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `yaslanma_ve_oncelik` | 4 | 315 ms / 2 | 110 ms / 2 | 320 ms / 2 | 160 ms / 2 | 0 / 4 | Passed |
| `paket_ve_hatalar` | 8 | 115 ms / 3 | 88 ms / 3 | 115 ms / 3 | 133 ms / 3 | 0 / 8 | Passed |
| `canli_yaris` | 12 | 67 ms / 3 | 67 ms / 3 | 67 ms / 3 | 67 ms / 3 | 0 / 12 | Passed (3-9 `TAMAM` live) |
| `yogun_yuk` | 25 | 1108 ms / 13 | 919 ms / 11 | 1213 ms / 11 | 1395 ms / 15 | 13 / 25 | Passed |

---

## 7. Repository Structure

| Path | Description |
| :--- | :--- |
| [rezervasyon/](rezervasyon/) | Core simulation and live concurrency engine (`model.py`, `kurallar.py`, `politikalar.py`, `simulasyon.py`, `canli.py`, `replay.py`, `cikti.py`, `__main__.py`) |
| [web/](web/) | `ThreadingHTTPServer` REST API (`sunucu.py`) and browser static assets (`static/index.html`, `static/css/app.css`, `static/js/`) |
| [calistir.sh](calistir.sh) / [calistir.bat](calistir.bat) | Cross-platform CLI launcher scripts |
| [arayuz.sh](arayuz.sh) / [arayuz.bat](arayuz.bat) | Cross-platform web UI server launchers |
| [dogrula.py](dogrula.py) | Recursive JSONL comparator and `K9-5` replay checker |
| [ornekler/ornek/](ornekler/ornek/) | 8-request specification reference fixture (`baslangic.json`, `talepler.jsonl`, `beklenen_sonuclar.jsonl`) |
| [testler/](testler/) | 72 automated tests (`test_kurallar.py`, `test_simulasyon.py`, `test_ornek.py`, `test_canli.py`, `test_api.py`, `yardimci.py`) and 4 custom scenario fixtures in `senaryolar/` |
| [README.md](README.md) / [README.tr.md](README.tr.md) | English and Turkish documentation |
