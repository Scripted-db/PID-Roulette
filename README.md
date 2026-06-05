# PID Roulette

Terminal roulette, gamble with your running processes.  
Spin the wheel, land on a PID, it blinks for 3 seconds… and then its gone.

## Controls

- **Space** > spin / spin again  
- **q** > quit  
- **s** > toggle settings menu

---

## Spin tuning values

These live in `pid_roulette.py` on `ProcessList`:

- `TICK_SECONDS = 1 / 60` > updates the spin about 60 times per second.
- `SPIN_SECONDS = 5` > total time one spin takes, from start to landing.
- `MIN_TURNS = 4` > minimum full loops through the process list before landing.
- `MAX_TURNS = 8` > maximum full loops through the process list before landing.
- `VISIBLE = 15` > number of process rows shown in the roulette window.

---

## Setup

### Linux / macOS

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python pid_roulette.py
```

Windows (not tested)
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python pid_roulette.py
```

Honestly use at your own risk. It does exactly what it says.
allthough, all it takes is a restart to fix it, IF anything does go wrong. 