#!/usr/bin/env python3
import os
import random
import sys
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


def _is_kernel_thread(p: psutil.Process) -> bool:
    try:
        if p.ppid() == 2:
            return True
        name = (p.name() or "").lower()
        for prefix in ("kworker", "ksoftirqd", "kcompactd", "kblockd", "migration", "watchdog",
                       "cpuhp", "rcu_", "scsi_eh", "irq/", "xfs-", "kthrea", "writeback", "bioset"):
            if name.startswith(prefix):
                return True
        return False
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return True

def _is_main_process(p: psutil.Process) -> bool:
    try:
        if p.ppid() == 1:
            return True
        try:
            if os.getsid(p.pid) == p.pid:
                return True
        except (OSError, ProcessLookupError):
            pass
        return False
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return False

def get_processes():
    out = []
    linux_only = sys.platform.startswith("linux")
    for pid in psutil.pids():
        try:
            p = psutil.Process(pid)
            if linux_only:
                if _is_kernel_thread(p) or not _is_main_process(p):
                    continue
            out.append((pid, p.name() or f"<{pid}>"))
        except psutil.NoSuchProcess:
            continue
        except psutil.AccessDenied:
            out.append((pid, f"<{pid}>"))
    return out


class ProcessList(Static):
    BORDER_TOP = "[#475569]─[/][#64748b]─[/][#475569]─[/][#64748b]─[/]" * 18
    BORDER_SIDE = "[#475569]│[/]"
    TITLE = "[bold #f1f5f9]PID[/] [bold #64748b]ROULETTE[/]"

    list_offset = reactive(0)
    spin_target = reactive(None)
    spin_velocity = reactive(14.0)
    landed_pid = reactive(None)
    landed_name = reactive("")
    blink_on = reactive(True)
    spin_count = reactive(0)
    state = reactive("idle")  # idle | spinning | landed | spin_again

    def __init__(self, processes=None, **kwargs):
        super().__init__(**kwargs)
        self._processes = processes or get_processes()
        if not self._processes:
            self._processes = [(os.getpid(), "pid_roulette")]
        random.shuffle(self._processes)
        self._n = len(self._processes)
        self._visible = 15
        self._center = self._visible // 2

    def on_mount(self) -> None:
        self.set_interval(0.04, self._tick_spin)
        self.set_interval(0.2, self._tick_blink)

    VEL_DECAY = 0.97
    VEL_MIN = 0.05
    LAND_VEL_MAX = 0.12

    def _tick_spin(self) -> None:
        if self.state != "spinning":
            return
        self.spin_velocity *= self.VEL_DECAY
        self.spin_velocity = max(self.VEL_MIN, self.spin_velocity)
        acc = getattr(self, "_step_accumulator", 0.0) + self.spin_velocity
        self._step_accumulator = acc
        while acc >= 1.0:
            acc -= 1.0
            self._step_accumulator = acc
            next_offset = (self.list_offset + 1) % self._n
            if self.spin_velocity <= self.LAND_VEL_MAX:
                self.list_offset = next_offset
                self.spin_target = (next_offset + self._center) % self._n
                self.landed_pid, self.landed_name = self._processes[self.spin_target]
                self.spin_target = None
                self.spin_velocity = 14.0
                self.state = "landed_pause"
                self.post_message(StateChanged("landed_pause"))
                self.set_timer(2.0, self._reveal_landed)
                return
            self.list_offset = next_offset

    def _reveal_landed(self) -> None:
        self.state = "landed"
        self.post_message(StateChanged("landed"))
        self.set_timer(1.0, lambda: self.post_message(LandedCountdown(2)))
        self.set_timer(2.0, lambda: self.post_message(LandedCountdown(1)))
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
                p = psutil.Process(self.landed_pid)
                p.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        self.landed_pid = None
        self.landed_name = ""
        self.state = "spin_again"
        self.spin_count += 1
        self._processes = get_processes()
        if not self._processes:
            self._processes = [(os.getpid(), "pid_roulette")]
        random.shuffle(self._processes)
        self._n = len(self._processes)
        self.post_message(StateChanged("spin_again"))
        self.refresh()

    def start_spin(self) -> None:
        if self.state not in ("idle", "spin_again"):
            return
        self.post_message(StateChanged("spinning"))
        self.state = "spinning"
        self.spin_target = None
        self.spin_velocity = 14.0
        self._step_accumulator = 0.0
        self.list_offset = random.randrange(0, self._n)
        self.refresh()

    def _get_visible(self):
        o = self.list_offset
        n = self._n
        vis = []
        for i in range(self._visible):
            idx = (o + i) % n
            vis.append(self._processes[idx])
        return vis

    def _center_line(self, content):
        return Align(content, align="center")

    def render(self):
        if self.state == "landed" and self.landed_pid is not None:
            style = "#f1f5f9" if self.blink_on else "bold #b91c1c"
            line = Text()
            line.append(f"{self.landed_pid}  {self.landed_name}", style=style)
            return Group(
                self._center_line(Text.from_markup(self.BORDER_TOP)),
                self._center_line(Text.from_markup(self.BORDER_SIDE)),
                self._center_line(Text.from_markup(self.TITLE)),
                self._center_line(Text.from_markup(self.BORDER_SIDE)),
                self._center_line(line),
                self._center_line(Text.from_markup(self.BORDER_SIDE)),
                self._center_line(Text.from_markup(self.BORDER_TOP)),
            )

        lines = []
        lines.append(self._center_line(Text.from_markup(self.BORDER_TOP)))
        lines.append(self._center_line(Text.from_markup(self.BORDER_SIDE)))
        lines.append(self._center_line(Text.from_markup(self.TITLE)))
        lines.append(self._center_line(Text.from_markup(self.BORDER_SIDE)))
        visible = self._get_visible()
        for i, (pid, name) in enumerate(visible):
            if i == self._center:
                line = Text()
                line.append("▸ ", style="#64748b")
                line.append(f"{pid}  {name}", style="bold #e2e8f0")
                line.append(" ◂", style="#64748b")
            else:
                dim = "#64748b" if abs(i - self._center) > 4 else "#94a3b8"
                line = Text(f"{pid}  {name}", style=dim)
            lines.append(self._center_line(line))
        lines.append(self._center_line(Text.from_markup(self.BORDER_SIDE)))
        lines.append(self._center_line(Text.from_markup(self.BORDER_TOP)))
        return Group(*lines)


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
