# PID Roulette

TUI roulette: spin a list of running processes, land on one, it blinks 3s then gets killed. Restart fixes everything.

- **Space** – spin / spin again  
- **q** – quit  

**Linux / macOS**
```bash
python -m venv .venv && pip install -r requirements.txt

# then if you wanna run it:
source .venv/bin/activate

# run the python thing:
python pid_roulette.py
```

**Windows** (untested as of writing this, i dont use windows)
```powershell
python -m venv .venv; pip install -r requirements.txt

# then if you wanna run it:
.venv\Scripts\activate

# run the python thing:
python pid_roulette.py
```
