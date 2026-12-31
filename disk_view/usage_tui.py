"""Baobab-inspired, keyboard-first filesystem usage explorer."""
import threading
import zlib

from rich.style import Style
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.screen import Screen
from textual.widgets import Footer, Header, Static, Tree

from .usage import scan_directory


_PALETTE = (
    "#173b55", "#245044", "#4b3d67", "#66502e",
    "#28536a", "#4c3d48", "#3c5b38", "#5b4935",
)
_FOREGROUND = "#e8f1f8"
_MUTED = "#b7c9d8"


def _fmt(value):
    amount = float(value)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if amount < 1024 or unit == "PiB":
            return f"{int(amount):,} B" if unit == "B" else f"{amount:,.1f} {unit}"
        amount /= 1024
    return f"{amount:,.1f} PiB"


def _split_rect(entries, x, y, width, height):
    """Partition a rectangle recursively, preserving each entry's size share."""
    if not entries or width <= 0 or height <= 0:
        return []
    if len(entries) == 1:
        return [(entries[0], x, y, width, height)]

    weights = [max(1, int(item.allocated_bytes or item.apparent_bytes or 0)) for item in entries]
    total = sum(weights)
    target = total / 2
    running = 0
    split_at = 1
    best_delta = float("inf")
    for index, weight in enumerate(weights[:-1], start=1):
        running += weight
        delta = abs(target - running)
        if delta < best_delta:
            best_delta = delta
            split_at = index

    first_weight = sum(weights[:split_at])
    if width >= height:
        first_width = max(1, min(width - 1, round(width * first_weight / total)))
        return (
            _split_rect(entries[:split_at], x, y, first_width, height)
            + _split_rect(entries[split_at:], x + first_width, y,
                          width - first_width, height)
        )
    first_height = max(1, min(height - 1, round(height * first_weight / total)))
    return (
        _split_rect(entries[:split_at], x, y, width, first_height)
        + _split_rect(entries[split_at:], x, y + first_height,
                      width, height - first_height)
    )


def render_treemap(entries, width, height, selected_path=None):
    """Render a nested proportional treemap into terminal character cells."""
    width = max(1, int(width))
    height = max(1, int(height))
    cells = [[" " for _ in range(width)] for _ in range(height)]
    styles = [[None for _ in range(width)] for _ in range(height)]

    def paint(x, y, w, h, style):
        for row in range(max(0, y), min(height, y + h)):
            for column in range(max(0, x), min(width, x + w)):
                cells[row][column] = " "
                styles[row][column] = style

    def write_label(label, x, y, w, h, style):
        if w < 4 or h < 1 or not (0 <= y < height):
            return
        value = str(label).replace(chr(10), " ")
        if len(value) > w - 2:
            value = value[:max(1, w - 3)] + "…"
        for offset, character in enumerate(" " + value):
            if x + offset < width:
                cells[y][x + offset] = character
                styles[y][x + offset] = style

    def draw(items, x, y, w, h, depth=0):
        if not items or w <= 0 or h <= 0:
            return
        for item, tx, ty, tw, th in _split_rect(items, x, y, w, h):
            if tw <= 0 or th <= 0:
                continue
            palette_index = zlib.crc32(item.path.encode("utf-8")) % len(_PALETTE)
            background = _PALETTE[(palette_index + depth) % len(_PALETTE)]
            chosen = item.path == selected_path
            style = Style(
                color="#ffffff" if chosen else _FOREGROUND,
                bgcolor=background,
                bold=chosen,
            )
            paint(tx, ty, tw, th, style)
            write_label(item.name, tx, ty, tw, th, style)
            if th >= 2 and tw >= 12:
                size_style = Style(color=_MUTED, bgcolor=background, bold=chosen)
                write_label(_fmt(item.allocated_bytes), tx, ty + 1, tw, th, size_style)
            if item.is_directory and item.children and tw >= 5 and th >= 3:
                inset_y = ty + (2 if tw >= 12 and th >= 4 else 1)
                draw(item.children, tx + 1, inset_y, tw - 2, ty + th - inset_y - 1, depth + 1)

    draw(entries, 0, 0, width, height)
    rendered = Text()
    for row_index, row in enumerate(cells):
        if row_index:
            rendered.append("\n")
        start = 0
        while start < width:
            style = styles[row_index][start]
            end = start + 1
            while end < width and styles[row_index][end] == style:
                end += 1
            rendered.append("".join(row[start:end]), style=style)
            start = end
    return rendered


class UsageScreen(Screen):
    """Read-only, cancellable directory usage explorer with a nested treemap."""

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.pop_screen", "Back"),
        Binding("r", "rescan", "Rescan"),
        Binding("c", "cancel_scan", "Cancel scan"),
        Binding("j", "down", "Next"),
        Binding("k", "up", "Previous"),
        Binding("enter", "toggle_node", "Open/close"),
        Binding("home", "select_root", "Root"),
    ]

    def __init__(self, mount_path, mount_metadata=None, mount_id=None):
        super().__init__()
        self.mount_path = mount_path
        self.mount_metadata = mount_metadata or {}
        self.mount_id = mount_id
        self._cancel_event = threading.Event()
        self._scan_worker = None
        self._root_entry = None

    def compose(self) -> ComposeResult:
        yield Header()
        metadata = (
            self.mount_metadata.get(f"mount_id:{self.mount_id}")
            or self.mount_metadata.get(self.mount_path, {})
        )
        identity = metadata.get("uuid") or "filesystem UUID unavailable"
        subvolume = metadata.get("subvolume_id")
        subvolume_label = f"  ·  subvolume {subvolume}" if subvolume is not None else ""
        yield Static(
            f"FILESYSTEM MAP  ·  {self.mount_path}  ·  {identity}{subvolume_label}",
            id="usage-heading",
        )
        yield Static("Scanning directory hierarchy…", id="usage-summary")
        yield Static("Rectangle area uses reported allocated blocks, not unique physical extents; Btrfs snapshots/reflinks may share storage.",
                     id="usage-breadcrumb")
        with Horizontal(id="usage-workspace"):
            yield Static("Waiting for scan…", id="usage-map", markup=False)
            yield Tree("Directory contents", id="usage-tree")
        yield Static("j/k select  ·  Enter expand/collapse  ·  Home root  ·  r rescan  ·  c cancel",
                     id="usage-status")
        yield Footer()

    def on_mount(self):
        self._configure_layout(self.size.width)
        self._start_scan()

    def on_resize(self, event):
        self._configure_layout(event.size.width)

    def _configure_layout(self, width):
        try:
            workspace = self.query_one("#usage-workspace", Horizontal)
            canvas = self.query_one("#usage-map", Static)
            tree = self.query_one("#usage-tree", Tree)
        except Exception:
            return
        if width < 80:
            workspace.styles.layout = "vertical"
            canvas.styles.width = "100%"
            canvas.styles.height = 5
            canvas.styles.margin = 0
            tree.styles.width = "100%"
            tree.styles.height = "1fr"
        else:
            workspace.styles.layout = "horizontal"
            canvas.styles.width = "1fr"
            canvas.styles.height = "1fr"
            canvas.styles.margin = 1
            tree.styles.width = 36
            tree.styles.height = "1fr"
        self.call_after_refresh(self.refresh_treemap)

    def _start_scan(self):
        self._cancel_event.set()
        if self._scan_worker is not None and not self._scan_worker.is_finished:
            self._scan_worker.cancel()
        scan_event = threading.Event()
        self._cancel_event = scan_event
        self.query_one("#usage-status", Static).update("Scanning…  Press C to cancel.")
        self._scan_worker = self.run_worker(
            lambda: self._scan(self.mount_path, scan_event, self.mount_metadata),
            thread=True, exclusive=True,
        )

    def _scan(self, mount_path, scan_event, mount_metadata=None):
        return scan_directory(
            mount_path, cancel_event=scan_event, max_entries=50000,
            mount_metadata=mount_metadata,
            progress_callback=lambda files, directories: self._report_progress(
                scan_event, files, directories
            ),
        )

    def on_unmount(self):
        self._cancel_event.set()
        if self._scan_worker is not None and not self._scan_worker.is_finished:
            self._scan_worker.cancel()

    def _report_progress(self, scan_event, files, directories):
        try:
            self.app.call_from_thread(self._set_progress, scan_event, files, directories)
        except RuntimeError:
            pass

    def _set_progress(self, scan_event, files, directories):
        if scan_event is not self._cancel_event:
            return
        self.query_one("#usage-status", Static).update(
            f"Scanning… {files:,} files · {directories:,} directories · press C to cancel"
        )

    def on_worker_state_changed(self, event):
        if event.worker is not self._scan_worker or not event.worker.is_finished:
            return
        if event.worker.error:
            self.query_one("#usage-status", Static).update(f"Scan failed: {event.worker.error}")
            return
        result = event.worker.result
        self._root_entry = result.root
        tree = self.query_one("#usage-tree", Tree)
        tree.clear()
        root = result.root
        tree.root.label = Text(f"{root.name}  ·  {_fmt(root.allocated_bytes)}")
        tree.root.data = root.path
        tree.root.expand()
        self._add_entries(tree.root, root.children)
        summary = (
            f"USED IN THIS VIEW  {_fmt(root.allocated_bytes)} allocated  ·  "
            f"{_fmt(root.apparent_bytes)} apparent  ·  "
            f"{root.file_count:,} files  ·  {root.directory_count:,} directories"
        )
        self.query_one("#usage-summary", Static).update(summary)
        status = (
            f"{result.scanned_files:,} files scanned · {result.scanned_directories:,} directories"
            f" · {len(result.issues)} unreadable paths · {len(result.skipped_mounts)} nested mounts skipped"
        )
        if result.cancelled:
            status += " · CANCELLED — partial results"
        if result.truncated:
            status += " · ENTRY LIMIT REACHED — partial results"
        self.query_one("#usage-status", Static).update(status)
        tree.focus()
        self.refresh_treemap()

    def _add_entries(self, parent, entries):
        for entry in entries:
            label = f"{entry.name}  ·  {_fmt(entry.allocated_bytes)}"
            if entry.is_directory:
                node = parent.add(label, data=entry.path, expand=False)
                self._add_entries(node, entry.children)
            else:
                parent.add_leaf(label, data=entry.path)

    def on_tree_node_highlighted(self, event):
        self.refresh_treemap()

    def refresh_treemap(self):
        try:
            tree = self.query_one("#usage-tree", Tree)
            canvas = self.query_one("#usage-map", Static)
        except Exception:
            return
        if self._root_entry is None:
            return
        node = tree.cursor_node
        selected_path = getattr(node, "data", None) if node else None
        selected_entry = self._root_entry
        view_entry = self._root_entry

        if node is not None and node is not tree.root:
            selected_entry = next(
                (entry for entry in self._walk_entries(self._root_entry)
                 if entry.path == selected_path),
                self._root_entry,
            )
            if selected_entry.is_directory:
                view_entry = selected_entry
            else:
                parent_path = getattr(node.parent, "data", None) if node.parent else None
                view_entry = next(
                    (entry for entry in self._walk_entries(self._root_entry)
                     if entry.path == parent_path and entry.is_directory),
                    self._root_entry,
                )

        entries = view_entry.children
        width = max(1, canvas.size.width - 2)
        height = max(1, canvas.size.height - 2)
        if not entries:
            canvas.update(Text(f"{view_entry.path}\n\nThis directory is empty.", style="dim"))
        else:
            canvas.update(render_treemap(entries, width, height, selected_path))

        root_allocated = self._root_entry.allocated_bytes
        share = (
            selected_entry.allocated_bytes / root_allocated * 100
            if root_allocated > 0 else 0.0
        )
        selection_label = (
            f"SELECTED  {selected_entry.name}  ·  "
            f"{_fmt(selected_entry.allocated_bytes)} allocated  ·  "
            f"{_fmt(selected_entry.apparent_bytes)} apparent  ·  "
            f"{share:.1f}% of scanned root"
        )
        self.query_one("#usage-breadcrumb", Static).update(
            f"{view_entry.name}  ·  {len(entries):,} entries  ·  {selection_label}"
        )

    def _walk_entries(self, root):
        stack = list(root.children)
        while stack:
            entry = stack.pop()
            yield entry
            stack.extend(entry.children)

    def action_cancel_scan(self):
        self._cancel_event.set()
        self.query_one("#usage-status", Static).update("Cancellation requested…")

    def action_rescan(self):
        self._start_scan()

    def action_down(self):
        self.query_one("#usage-tree", Tree).action_cursor_down()

    def action_up(self):
        self.query_one("#usage-tree", Tree).action_cursor_up()

    def action_toggle_node(self):
        tree = self.query_one("#usage-tree", Tree)
        node = tree.cursor_node
        if node and node.children:
            node.toggle()

    def action_select_root(self):
        tree = self.query_one("#usage-tree", Tree)
        tree.select_node(tree.root)
        tree.root.expand()
        self.refresh_treemap()
