"""Small confirmation and diagnostic screens for consequential operations."""
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical, Horizontal, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Footer, Header, Input, Static


class ConfirmOperationScreen(ModalScreen[bool]):
    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, title: str, details: str, confirm_label: str = "Confirm"):
        super().__init__()
        self.dialog_title = title
        self.details = details
        self.confirm_label = confirm_label

    def compose(self) -> ComposeResult:
        with Vertical(id="operation-dialog"):
            yield Static(self.dialog_title, id="operation-title")
            yield Static(self.details, id="operation-details")
            with Horizontal(id="operation-buttons"):
                yield Button(self.confirm_label, id="confirm", variant="warning")
                yield Button("Cancel", id="cancel")
        yield Footer()

    def on_mount(self):
        # A destructive confirmation must never default to the affirmative action.
        self.query_one("#cancel", Button).focus()

    def on_button_pressed(self, event: Button.Pressed):
        self.dismiss(event.button.id == "confirm")

    def action_cancel(self):
        self.dismiss(False)


class DiagnosticsScreen(Screen):
    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.pop_screen", "Back"),
    ]

    def __init__(self, title: str, content: str):
        super().__init__()
        self.dialog_title = title
        self.content = content

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(self.dialog_title, id="diagnostics-title")
        with VerticalScroll(id="diagnostics-scroll"):
            yield Static(self.content, id="diagnostics-content", markup=False)
        yield Footer()



class CommandPaletteScreen(ModalScreen[str | None]):
    """Searchable keyboard command launcher; returns an existing app action."""

    BINDINGS = [
        Binding("escape", "cancel", "Close"),
        Binding("enter", "execute", "Run command"),
    ]

    def __init__(self, commands):
        super().__init__()
        self.commands = list(commands)
        self.filtered = list(self.commands)

    def compose(self) -> ComposeResult:
        with Vertical(id="command-palette"):
            yield Static("COMMAND PALETTE  ·  type to filter, Enter to run", id="palette-title")
            yield Input(placeholder="Search available commands…", id="palette-search")
            yield Static("", id="palette-results")
            yield Static("Esc closes · commands reuse the application's existing handlers", id="palette-hint")

    def on_mount(self):
        self._render_results()
        self.query_one("#palette-search", Input).focus()

    def on_input_changed(self, event: Input.Changed):
        if event.input.id != "palette-search":
            return
        query = event.value.casefold().strip()
        self.filtered = [
            item for item in self.commands
            if query in item[0].casefold() or query in item[1].casefold()
        ]
        self._render_results()

    def _render_results(self):
        lines = [
            f"{index + 1:>2}. {label:<24} {shortcut}"
            for index, (label, action, shortcut) in enumerate(self.filtered)
        ]
        if not lines:
            lines = ["No matching commands."]
        self.query_one("#palette-results", Static).update("\n".join(lines))

    def on_input_submitted(self, event: Input.Submitted):
        if event.input.id == "palette-search":
            self.action_execute()

    def action_execute(self):
        if self.filtered:
            self.dismiss(self.filtered[0][1])
        else:
            self.query_one("#palette-search", Input).focus()

    def action_cancel(self):
        self.dismiss(None)


class HelpScreen(Screen):
    """Contextual keyboard and safety reference."""

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.pop_screen", "Back"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("DISK VIEW  ·  KEYBOARD HELP", id="help-heading")
        with VerticalScroll(id="help-scroll"):
            yield Static(
                "NAVIGATION\n"
                "  j / k          Move through storage topology\n"
                "  h / Left       Collapse or move to parent\n"
                "  l / Right      Expand or move to child\n"
                "  p              Expand / collapse all\n"
                "  Enter          Select the highlighted node\n"
                "  Space          Expand / collapse the highlighted node\n"
                "  i              Focus selected-object details\n"
                "  b              Return to the previous visible selection\n"
                "\nINSPECTION\n"
                "  /              Search inventory\n"
                "  s              Change sort order\n"
                "  H              Query physical-disk health\n"
                "  u              Analyse selected mounted filesystem\n"
                "  f              Open filesystem/subvolume navigator\n"
                "  v              Open disk capacity visualisation\n"
                "  A              Open system-wide aggregate storage analytics\n"
                "  a              Open selected-node analytics\n"
                "  c              Copy selected device identifiers\n"
                "  o              Open selected mount point\n"
                "  d              Kernel diagnostics\n"
                "\nREFRESH\n"
                "  r              Refresh storage inventory\n"
                "  Background inventory, filesystem, I/O and health polling continue independently.\n"
                "\nGUARDED OPERATIONS\n"
                "  m              Mount selected filesystem (confirmation required)\n"
                "  M              Unmount selected filesystem (confirmation required)\n"
                "  e              Safely power off eligible removable disk (confirmation required)\n"
                "  Confirmation dialogs focus Cancel by default; Tab to reach Confirm.\n"
                "\nDISCOVERY\n"
                "  Ctrl+P         Search the command palette\n"
                "  ?              Open this help\n"
                "  q              Quit from the topology screen; return from secondary screens\n"
                "  Esc            Return from secondary screens or cancel a confirmation\n"
                "SYSTEM ANALYTICS\n"
                "  A              Aggregate disk-class I/O and unique mounted filesystem capacity\n"
                "  Enter / a      Open detailed analytics for the selected disk\n"
                "  Throughput totals sum disk-class nodes; partitions and mapper layers are excluded.\n"
                "  No universal drive score is calculated; performance interpretation stays per device.\n"
                "ANALYTICS SCREEN\n"
                "  a              Open from topology; Esc returns to topology\n"
                "  Rates and ratios use kernel counters; capacity uses statvfs metadata.\n"
                "  Acceleration and forecasts require sufficient continuous history.\n"
                "  Select 5m, 15m or 1h; capacity and read/write throughput traces follow that window.\n"
                "  Queue depth and average latency are derived from cumulative kernel counters.\n"
                "  Sustained write changes are descriptive only and never trigger more polling or actions.\n"
                "  History is bounded, volatile and resets when Disk View exits.\n"
                "  Analytics does not write telemetry, benchmark, crawl directories or query SMART/NVMe.\n"
                "\nVISUALISATION SCREEN\n"
                "  j / k          Scroll the visualisation\n"
                "  PageUp/Down    Scroll by a page\n"
                "  Home / End     First / last visualisation row\n"
                "  / and s        Focus visualisation filter / sort selector\n"
                "FILESYSTEM NAVIGATOR\n"
                "  j / k / arrows  Select filesystem, subvolume and mount instances\n"
                "  u              Scan selected mounted root; choose a mount when ambiguous\n"
                "  b              Return to selected backing node (choose member if multi-device)\n"
                "  r              Return to topology and refresh inventory\n"
                "USAGE SCREEN\n"
                "  Treemap        Nested rectangles sized by allocated bytes\n"
                "  j / k          Select directories and files in the hierarchy\n"
                "  Enter          Expand / collapse a directory\n"
                "  Home           Return the treemap to the filesystem root\n"
                "  r              Rescan; c cancels the active scan\n"
                "\nUnknown or unavailable telemetry remains unknown. Mount, unmount and power-off "
                "commands retain their existing confirmation, permission and verification paths.",
                id="help-content", markup=False,
            )
        yield Footer()
