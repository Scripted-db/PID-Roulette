# PID Roulette

Terminal roulette, gamble with your running processes.  
Spin the wheel, land on a PID, it blinks for 3 seconds… and then its gone.

## Controls

- **Space** > spin / spin again  
- **q** > quit  
- **s** > toggle settings menu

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