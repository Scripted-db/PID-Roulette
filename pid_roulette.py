#!/usr/bin/env python3
import os
import random
import sys
import time
import psutil
from rich.text import Text
from rich.console import Group
from rich.align import Align
from textual.app import App, ComposeResult
from textual.widgets import Static, Checkbox
from textual.containers import Container, Vertical
from textual.screen import Screen
from textual.reactive import reactive
from textual.message import Message
from textual.binding import Binding


class StateChanged(Message):
    def __init__(self, state: str):
        self.state = state
        super().__init__()


class LandedCountdown(Message):
    def __init__(self, remaining: int):
        self.remaining = remaining
        super().__init__()


def get_processes():
    out = []
    for pid in psutil.pids():
        try:
            p = psutil.Process(pid)
            out.append((pid, p.name() or f"<{pid}>"))
        except psutil.NoSuchProcess:
            continue
        except psutil.AccessDenied:
            out.append((pid, f"<{pid}>"))
    return out


class ProcessList(Static):
    BORDER_TOP = "[#475569]─[/][#64748b]─[/][#475569]─[/][#64748b]─[/]" * 18
    BORDER_SIDE = "[#475569]│[/]"
    TITLE      = "[bold #f1f5f9]PID[/] [bold #64748b]ROULETTE[/]"

    list_offset   = reactive(0)
    landed_pid    = reactive(None)
    landed_name   = reactive("")
    blink_on      = reactive(True)
    spin_count    = reactive(0)
    state         = reactive("idle")

    TICK_SECONDS = 1 / 60
    SPIN_SECONDS = 5
    MIN_TURNS    = 4
    MAX_TURNS    = 8
    VISIBLE      = 15

    def __init__(self, processes=None, **kwargs):
        super().__init__(**kwargs)
        self._spin_started_at = time.monotonic()
        self._spin_start_offset = 0
        self._spin_steps = 0
        self._last_step_count = 0
        self._center_index = self.VISIBLE // 2
        self._refill(processes)

    def on_mount(self) -> None:
        self.set_interval(self.TICK_SECONDS, self._tick_spin)
        self.set_interval(0.2, self._tick_blink)

    def start_spin(self) -> None:
        if self.state not in ("idle", "spin_again"):
            return
        self.post_message(StateChanged("spinning"))
        self.state = "spinning"
        self._spin_started_at = time.monotonic()
        target_index = random.randrange(0, self._n)
        final_offset = (target_index - self._center_index) % self._n
        self._spin_start_offset = self.list_offset
        turns = random.randint(self.MIN_TURNS, self.MAX_TURNS)
        offset_delta = (final_offset - self.list_offset) % self._n
        self._spin_steps = turns * self._n + offset_delta
        self._last_step_count = 0
        self.refresh()

    def _tick_spin(self) -> None:
        if self.state != "spinning":
            return
        progress = min((time.monotonic() - self._spin_started_at) / self.SPIN_SECONDS, 1.0)
        step_count = int(self._ease_spin(progress) * self._spin_steps)
        if step_count != self._last_step_count:
            self.list_offset = (self._spin_start_offset + step_count) % self._n
            self._last_step_count = step_count
            self.refresh()
        if progress >= 1.0:
            self.list_offset = (self._spin_start_offset + self._spin_steps) % self._n
            landed_index = (self.list_offset + self._center_index) % self._n
            self.landed_pid, self.landed_name = self._processes[landed_index]
            self.state = "landed_pause"
            self.post_message(StateChanged("landed_pause"))
            self.set_timer(2.0, self._reveal_landed)

    @staticmethod
    def _ease_spin(progress: float) -> float:
        if progress < 0.5:
            return 16 * progress ** 5
        return 1 - (-2 * progress + 2) ** 5 / 2

    def _reveal_landed(self) -> None:
        self.state = "landed"
        self.post_message(StateChanged("landed"))
        for delay, remaining in ((1.0, 2), (2.0, 1)):
            self.set_timer(delay, lambda remaining=remaining: self.post_message(LandedCountdown(remaining)))
        self.set_timer(3.0, self._do_kill)

    def _tick_blink(self) -> None:
        if self.state != "landed":
            return
        self.blink_on = not self.blink_on
        self.refresh()

    def _do_kill(self) -> None:
        if self.landed_pid is None:
            return
        if getattr(self.app, "kill_enabled", True):
            try:
                psutil.Process(self.landed_pid).kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        self.landed_pid, self.landed_name, self.state = None, "", "spin_again"
        self.spin_count += 1
        self._refill()
        self.post_message(StateChanged("spin_again"))
        self.refresh()

    def _refill(self, processes=None):
        procs = processes or get_processes()
        if not procs:
            procs = [(os.getpid(), "pid_roulette")]
        random.shuffle(procs)
        self._processes = procs
        self._n = len(procs)

    def _visible_slice(self):
        o, n = self.list_offset, self._n
        return [self._processes[(o + i) % n] for i in range(self.VISIBLE)]

    @staticmethod
    def _center(content):
        return Align(content, align="center")

    def _frame(self, *body):
        t = Text.from_markup
        return Group(
            self._center(t(self.BORDER_TOP)),
            self._center(t(self.BORDER_SIDE)),
            self._center(t(self.TITLE)),
            self._center(t(self.BORDER_SIDE)),
            *body,
            self._center(t(self.BORDER_SIDE)),
            self._center(t(self.BORDER_TOP)),
        )

    def render(self):
        if self.state == "landed" and self.landed_pid is not None:
            style = "#f1f5f9" if self.blink_on else "bold #b91c1c"
            landed_text = Text(f"{self.landed_pid}  {self.landed_name}", style=style)
            return self._frame(self._center(landed_text))

        lines = []
        for i, (pid, name) in enumerate(self._visible_slice()):
            if i == self._center_index:
                text = Text.assemble(
                    ("▸ ", "#64748b"),
                    (f"{pid}  {name}", "bold #e2e8f0"),
                    (" ◂", "#64748b"),
                )
            else:
                dim = "#64748b" if abs(i - self._center_index) > 4 else "#94a3b8"
                text = Text(f"{pid}  {name}", style=dim)
            lines.append(self._center(text))
        return self._frame(*lines)


class SettingsScreen(Screen):
    BINDINGS = [Binding("s", "close", "Close"), Binding("escape", "close", "Close")]

    def compose(self) -> ComposeResult:
        yield Container(
            Vertical(
                Static("[bold #f1f5f9]Settings[/]", id="settings_title"),
                Static(""),
                Checkbox("Kill mode", id="kill_mode", value=True),
                Static(""),
                Static("[#64748b]s or escape - close[/]", id="settings_footer"),
                id="settings_vertical",
            ),
            id="settings_container",
        )

    def on_mount(self) -> None:
        self.query_one("#kill_mode", Checkbox).value = self.app.kill_enabled

    def on_checkbox_changed(self, e: Checkbox.Changed) -> None:
        if e.control.id == "kill_mode":
            self.app.kill_enabled = e.control.value

    def action_close(self) -> None:
        self.app.pop_screen()


class PIDRouletteApp(App):
    CSS = """
    Screen {
        align: center middle;
    }
    #main {
        width: 100%;
        min-height: 28;
        margin: 1 2;
        padding: 1 2;
        border: round #475569;
        border-title-align: center;
    }
    ProcessList {
        width: 100%;
        height: auto;
        padding: 0 1;
        content-align: center middle;
    }
    #settings_hint {
        width: 100%;
        height: 1;
        content-align: left middle;
        color: #94a3b8;
    }
    #prompt {
        width: 100%;
        height: 3;
        content-align: center middle;
        color: #94a3b8;
        padding-top: 1;
    }
    #counter {
        width: 100%;
        height: 1;
        content-align: center middle;
        color: #64748b;
    }
    #footer {
        width: 100%;
        height: 1;
        content-align: center middle;
        color: #334155;
        text-style: italic;
    }
    SettingsScreen {
        align: center middle;
    }
    #settings_container {
        width: 40;
        padding: 2;
        border: round #475569;
        border-title-align: center;
    }
    #settings_title {
        text-align: center;
        padding-bottom: 1;
    }
    #settings_footer {
        text-align: center;
        padding-top: 1;
    }
    """

    BINDINGS = [
        Binding("space", "spin", "Spin"),
        Binding("s", "settings", "Settings"),
        Binding("q", "quit", "Quit"),
    ]

    kill_enabled = True

    def compose(self) -> ComposeResult:
        self.proc_list = ProcessList()
        yield Container(
            Vertical(
                Static('[#94a3b8] [#b54747]"s"[/#b54747]ettings[/]', id="settings_hint"),
                self.proc_list,
                Static("[#94a3b8]hit space to spin the wheel~[/]", id="prompt"),
                Static("you've spun 0 times!", id="counter"),
                Static("99% of Gamblers quit before they hit big, :P", id="footer"),
                id="main_vertical",
            ),
            id="main",
        )

    def on_mount(self) -> None:
        self._update_ui_state("idle")
        footer = self.query_one("#footer", Static)
        if sys.platform.startswith("linux"):
            footer.update("run with [bold]sudo[/] to kill root processes too · 99% of Gamblers quit before they hit big, :P" if os.geteuid() != 0 else "99% of Gamblers quit before they hit big, :P")

    def action_spin(self) -> None:
        pl = self.proc_list
        if pl.state not in ("idle", "spin_again"):
            return
        pl.start_spin()

    def action_settings(self) -> None:
        self.push_screen(SettingsScreen())

    def _update_ui_state(self, state: str, countdown: int | None = None) -> None:
        pl = self.proc_list
        prompt = self.query_one("#prompt", Static)
        counter = self.query_one("#counter", Static)
        counter.update(f"you've spun {pl.spin_count} times!")
        if state == "idle":
            prompt.update("[#94a3b8]hit space to spin the wheel[/]")
        elif state == "spinning":
            prompt.update("[#64748b]spinning...[/]")
        elif state == "landed_pause":
            prompt.update("")
        elif state == "landed":
            n = countdown if countdown is not None else 3
            prompt.update(f"[#b91c1c]oops. we gotta kill that one in {n}s[/]")
        elif state == "spin_again":
            prompt.update("[#94a3b8]another round? (space)[/]")

    def on_state_changed(self, m: StateChanged) -> None:
        self._update_ui_state(m.state)

    def on_landed_countdown(self, m: LandedCountdown) -> None:
        self._update_ui_state("landed", countdown=m.remaining)


def main():
    if sys.platform.startswith("linux") and os.geteuid() != 0:
        os.execvp("sudo", ["sudo", sys.executable] + sys.argv)
    app = PIDRouletteApp()
    app.run()


if __name__ == "__main__":
    main()
