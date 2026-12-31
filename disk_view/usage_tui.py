"""Baobab-inspired, keyboard-first filesystem usage explorer."""
import threading
import zlib

from rich.style import Style
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Header, Static, Tree

from .usage import scan_directory
from .monitoring_tui import FileMonitorScreen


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
            write_label(f"{item.name} ↗" if item.is_symlink else item.name, tx, ty, tw, th, style)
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
        Binding("g", "monitor_selected", "Growth / activity"),
    ]

    def __init__(self, mount_path, mount_metadata=None, mount_id=None):
        super().__init__()
        self.mount_path = mount_path
        self.mount_metadata = mount_metadata or {}
        self.mount_id = mount_id
        self._cancel_event = threading.Event()
        self._scan_worker = None
        self._root_entry = None
        self._loaded_paths = set()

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
            f"FILESYSTEM USAGE  ·  {self.mount_path}  ·  {identity}{subvolume_label}",
            id="usage-heading",
        )
        yield Static("Preparing a complete directory inventory…", id="usage-summary")
        yield Static("ALLOCATED SPACE  ·  Treemap area represents allocated blocks. Btrfs snapshots and reflinks can share physical extents; this is not unique physical consumption.", id="usage-breadcrumb")
        with Horizontal(id="usage-workspace"):
            with Vertical(id="usage-map-panel"):
                yield Static("[bold #64a6f7]SPACE MAP[/]  [dim]· Largest items first[/]", classes="usage-panel-heading")
                yield Static("Waiting for scan…", id="usage-map", markup=False)
            with Vertical(id="usage-tree-panel"):
                yield Static("[bold #64a6f7]DIRECTORY BREAKDOWN[/]", classes="usage-panel-heading")
                yield Tree("Selected mount root", id="usage-tree")
        yield Static("No scan results yet.", id="usage-details")
        yield Static("No scan issues reported.", id="usage-issues")
        yield Static("j/k navigate  ·  Enter expand/collapse  ·  g growth/activity  ·  Home root  ·  r rescan  ·  c cancel", id="usage-status")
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
            map_panel = self.query_one("#usage-map-panel", Vertical)
            tree_panel = self.query_one("#usage-tree-panel", Vertical)
            heading = self.query_one("#usage-heading", Static)
            summary = self.query_one("#usage-summary", Static)
            breadcrumb = self.query_one("#usage-breadcrumb", Static)
            details = self.query_one("#usage-details", Static)
            issues = self.query_one("#usage-issues", Static)
            status = self.query_one("#usage-status", Static)
        except Exception:
            return
        workspace.styles.height = "1fr"
        map_panel.styles.border = ("round", "blue")
        tree_panel.styles.border = ("round", "blue")
        map_panel.styles.padding = (0, 1)
        tree_panel.styles.padding = (0, 1)
        if width < 80:
            workspace.styles.layout = "vertical"
            map_panel.styles.display = "none"
            tree_panel.styles.display = "block"
            heading.styles.height = 1
            summary.styles.height = 1
            breadcrumb.styles.display = "none"
            details.styles.display = "none"
            issues.styles.display = "none"
            status.styles.height = 1
            map_panel.styles.width = "100%"
            map_panel.styles.height = 5
            tree_panel.styles.width = "100%"
            tree_panel.styles.height = "1fr"
            canvas.styles.width = "100%"
            canvas.styles.height = 3
            canvas.styles.margin = 0
            tree.styles.width = "100%"
            tree.styles.height = "1fr"
        else:
            workspace.styles.layout = "horizontal"
            map_panel.styles.display = "block"
            tree_panel.styles.display = "block"
            heading.styles.height = "auto"
            summary.styles.height = "auto"
            breadcrumb.styles.display = "block"
            details.styles.display = "block"
            issues.styles.display = "block"
            status.styles.height = "auto"
            map_panel.styles.width = "1fr"
            map_panel.styles.height = "1fr"
            tree_panel.styles.width = 42
            tree_panel.styles.height = "1fr"
            canvas.styles.width = "1fr"
            canvas.styles.height = "1fr"
            canvas.styles.margin = 0
            tree.styles.width = 42
            tree.styles.height = "1fr"
        self.call_after_refresh(self.refresh_treemap)

    def _start_scan(self):
        self._cancel_event.set()
        if self._scan_worker is not None and not self._scan_worker.is_finished:
            self._scan_worker.cancel()
        scan_event = threading.Event()
        self._cancel_event = scan_event
        self.query_one("#usage-status", Static).update("Scanning…  Press C to cancel.")
        self.query_one("#usage-summary", Static).update("Scanning the selected mount root…")
        self.query_one("#usage-map", Static).update("Enumerating directories and files…")
        self.query_one("#usage-details", Static).update("Live scan metrics will appear here.")
        self.query_one("#usage-issues", Static).update("Checking for unreadable paths and excluded mountpoints…")
        self._scan_worker = self.run_worker(
            lambda: self._scan(self.mount_path, scan_event, self.mount_metadata),
            thread=True, exclusive=True,
        )

    def _scan(self, mount_path, scan_event, mount_metadata=None):
        return scan_directory(
            mount_path, cancel_event=scan_event,
            mount_metadata=mount_metadata,
            progress_detail_callback=lambda files, directories, entries, path, apparent, allocated: self._report_progress_detail(
                scan_event, files, directories, entries, path, apparent, allocated
            ),
        )

    def on_unmount(self):
        self._cancel_event.set()
        if self._scan_worker is not None and not self._scan_worker.is_finished:
            self._scan_worker.cancel()

    def _report_progress_detail(self, scan_event, files, directories, entries, path, apparent, allocated):
        try:
            self.app.call_from_thread(
                self._set_progress_detail, scan_event, files, directories, entries, path, apparent, allocated
            )
        except RuntimeError:
            pass

    def _set_progress_detail(self, scan_event, files, directories, entries, path, apparent, allocated):
        if scan_event is not self._cancel_event:
            return
        self.query_one("#usage-summary", Static).update(
            f"SCANNING  ·  {entries:,} entries  ·  {files:,} files  ·  {directories:,} directories  ·  {_fmt(allocated)} allocated  ·  {_fmt(apparent)} apparent"
        )
        self.query_one("#usage-details", Static).update(
            f"CURRENT DIRECTORY  {path}\n"
            f"ALLOCATED SO FAR  {_fmt(allocated)}     APPARENT SO FAR  {_fmt(apparent)}"
        )
        self.query_one("#usage-status", Static).update(
            "Scan in progress — results are being accumulated. Press C to cancel; R to restart."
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
        tree.root.data = root
        self._loaded_paths = {root.path}
        self._add_entries(tree.root, root.children)
        tree.root.expand()
        elapsed = f"{result.elapsed_seconds:,.1f}s"
        completion = "COMPLETE" if not result.cancelled and not result.truncated and not result.issues and not result.skipped_mounts else "PARTIAL / REQUIRES REVIEW"
        self.query_one("#usage-summary", Static).update(
            f"{completion}  ·  {result.entries_seen:,} entries examined  ·  "
            f"{result.scanned_files:,} files  ·  {result.scanned_directories:,} directories  ·  "
            f"{result.symlink_count:,} symlinks  ·  {elapsed}"
        )
        self.query_one("#usage-details", Static).update(
            f"SCANNED ROOT  {root.path}\n"
            f"ALLOCATED  {_fmt(root.allocated_bytes)}     APPARENT  {_fmt(root.apparent_bytes)}\n"
            f"CONTENTS  {root.file_count:,} files     {root.directory_count:,} directories"
        )
        issue_lines = []
        if result.skipped_mounts:
            issue_lines.append(f"EXCLUDED MOUNTPOINTS ({len(result.skipped_mounts)}):")
            issue_lines.extend(f"  • {path}" for path in result.skipped_mounts[:5])
            if len(result.skipped_mounts) > 5:
                issue_lines.append(f"  • … and {len(result.skipped_mounts) - 5} more")
        if result.issues:
            issue_lines.append(f"UNREADABLE / CHANGED PATHS ({len(result.issues)}):")
            issue_lines.extend(f"  • {issue.path}: {issue.message}" for issue in result.issues[:5])
            if len(result.issues) > 5:
                issue_lines.append(f"  • … and {len(result.issues) - 5} more")
        if result.cancelled:
            issue_lines.insert(0, "CANCELLED — displayed totals are incomplete.")
        if result.truncated:
            issue_lines.insert(0, "ENTRY LIMIT REACHED — displayed totals are incomplete.")
        if result.symlink_count:
            issue_lines.append(f"SYMLINKS  {result.symlink_count:,} shown but not followed (safe traversal policy).")
        self.query_one("#usage-issues", Static).update(
            "\n".join(issue_lines) if issue_lines else "No unreadable paths or excluded nested mounts were reported."
        )
        status = (
            f"{result.entries_seen:,} entries examined  ·  {len(result.issues)} issues  ·  "
            f"{len(result.skipped_mounts)} excluded mountpoints  ·  elapsed {elapsed}"
        )
        if result.cancelled or result.truncated or result.issues or result.skipped_mounts:
            status = "REVIEW SCAN COMPLETENESS  ·  " + status
        self.query_one("#usage-status", Static).update(status)
        tree.focus()
        self.refresh_treemap()

    def _add_entries(self, parent, entries):
        """Materialise only one directory level; descendants load on expansion."""
        for entry in entries:
            label = (
                f"↗ {entry.name}  ·  symlink (not followed)" if entry.is_symlink
                else f"{entry.name}  ·  {_fmt(entry.allocated_bytes)}"
            )
            if entry.is_directory and entry.children:
                parent.add(label, data=entry, expand=False, allow_expand=True)
            else:
                parent.add_leaf(label, data=entry)

    def on_tree_node_expanded(self, event: Tree.NodeExpanded):
        entry = event.node.data
        if not isinstance(entry, type(self._root_entry)) or not entry.is_directory:
            return
        if entry.path in self._loaded_paths:
            return
        self._loaded_paths.add(entry.path)
        self._add_entries(event.node, entry.children)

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
        selected_entry = node.data if node and isinstance(node.data, type(self._root_entry)) else self._root_entry
        selected_path = selected_entry.path
        view_entry = selected_entry if selected_entry.is_directory else self._root_entry
        if not selected_entry.is_directory and node is not None and node.parent is not None:
            parent_entry = node.parent.data
            if isinstance(parent_entry, type(self._root_entry)) and parent_entry.is_directory:
                view_entry = parent_entry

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
            f"{view_entry.name}  ·  {len(entries):,} immediate entries  ·  {selection_label}"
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

    def action_monitor_selected(self):
        """Open opt-in growth history for the selected file or directory."""
        tree = self.query_one("#usage-tree", Tree)
        node = tree.cursor_node
        entry = node.data if node is not None else None
        if not isinstance(entry, type(self._root_entry)):
            entry = self._root_entry
        if entry is None:
            return
        self.app.push_screen(FileMonitorScreen(entry.path))

    def action_select_root(self):
        tree = self.query_one("#usage-tree", Tree)
        tree.select_node(tree.root)
        tree.root.expand()
        self.refresh_treemap()
