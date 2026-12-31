"""Keyboard-first Linux storage console built on Textual.

The inventory remains read-only. Optional device-health queries and inventory
refreshes run in worker threads so they do not block navigation.
"""
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Footer, Header, Input, Select, Static, Tree
from textual.screen import Screen
from rich.text import Text
from rich.console import Group
from rich.panel import Panel
from rich import box
from rich.columns import Columns
from rich.table import Table
import os
import sys
import time
from datetime import datetime

from .disk_utils import DeviceManager
from .models import StorageNode
from .analytics import AnalyticsEngine
from .usage_tui import UsageScreen
from .filesystem_tui import FilesystemScreen
from .operation_screens import (
    CommandPaletteScreen, ConfirmOperationScreen, DiagnosticsScreen, HelpScreen,
)
from .operations import collect_kernel_diagnostics, open_mount_point

# One inventory snapshot is shared by the app and its worker callbacks.
device_manager = DeviceManager()


class DetailPanel(Static):
    can_focus = True


class DiskVisualisationScreen(Screen):
    """Dedicated full-screen disk/partition visualisation with free-space graphs."""

    def __init__(self, search_query="", sort_mode="name"):
        super().__init__()
        self.search_query = search_query
        self.sort_mode = sort_mode

    BINDINGS = [
        ("escape", "app.pop_screen", "Back to topology"),
        ("q", "app.pop_screen", "Back to topology"),
        Binding("r", "refresh_inventory", "Refresh inventory", priority=True),
        ("j", "scroll_visual_down", "Scroll down"),
        ("k", "scroll_visual_up", "Scroll up"),
        ("pagedown", "scroll_visual_page_down", "Page down"),
        ("pageup", "scroll_visual_page_up", "Page up"),
        ("home", "scroll_visual_home", "Top"),
        ("end", "scroll_visual_end", "Bottom"),
        ("h", "ignore_visual_shortcut", ""),
        ("l", "ignore_visual_shortcut", ""),
        ("left", "ignore_visual_shortcut", ""),
        ("right", "ignore_visual_shortcut", ""),
        Binding("/", "focus_visual_search", "Filter", priority=True),
        Binding("s", "focus_visual_sort", "Sort", priority=True),
        ("H", "ignore_visual_shortcut", ""),
        ("u", "ignore_visual_shortcut", ""),
        ("c", "ignore_visual_shortcut", ""),
        ("o", "ignore_visual_shortcut", ""),
        ("d", "ignore_visual_shortcut", ""),
        ("e", "ignore_visual_shortcut", ""),
        ("m", "ignore_visual_shortcut", ""),
        ("M", "ignore_visual_shortcut", ""),
        ("p", "ignore_visual_shortcut", ""),
        ("i", "ignore_visual_shortcut", ""),
        ("v", "ignore_visual_shortcut", ""),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("DISK VISUALISATION  ·  filesystem capacity and free space", id="visual-heading")
        yield Static("BLUE = USED  ·  GREEN = FREE TO USER  ·  GREY = RESERVED / UNAVAILABLE  ·  R5m/W5m = READ/WRITE TRACE", id="visual-legend")
        yield Static("Waiting for first live inventory refresh…", id="visual-status")
        with Horizontal(id="visual-toolbar"):
            yield Input(
                placeholder="Filter disks, partitions, filesystems or mount points",
                value=self.search_query, id="visual-search",
            )
            yield Select(
                [("Name", "name"), ("Capacity (largest first)", "capacity"),
                 ("Mount point", "mount"), ("Filesystem", "filesystem"),
                 ("Health (attention first)", "health")],
                value=self.sort_mode, allow_blank=False, id="visual-sort",
            )
        with VerticalScroll(id="visual-scroll"):
            yield Static("", id="visual")
        yield Footer()

    def on_mount(self) -> None:
        self.set_focus(None)
        self.refresh_visualisation()
        self.call_after_refresh(self.set_focus, None)

    def on_key(self, event) -> None:
        if event.key == "r":
            event.stop()
            self.action_refresh_inventory()

    def on_resize(self, event) -> None:
        toolbar = self.query_one("#visual-toolbar", Horizontal)
        search = self.query_one("#visual-search", Input)
        sort = self.query_one("#visual-sort", Select)
        if event.size.width < 80:
            toolbar.styles.layout = "vertical"
            toolbar.styles.height = 5
            search.styles.width = "100%"
            sort.styles.width = "100%"
        else:
            toolbar.styles.layout = "horizontal"
            toolbar.styles.height = 3
            search.styles.width = "1fr"
            sort.styles.width = 32

    def _visual_scroll(self):
        return self.query_one("#visual-scroll", VerticalScroll)

    def action_scroll_visual_down(self) -> None:
        scroll = self._visual_scroll()
        scroll.scroll_y = min(scroll.max_scroll_y, scroll.scroll_y + 1)

    def action_scroll_visual_up(self) -> None:
        scroll = self._visual_scroll()
        scroll.scroll_y = max(0, scroll.scroll_y - 1)

    def action_scroll_visual_page_down(self) -> None:
        scroll = self._visual_scroll()
        scroll.scroll_y = min(scroll.max_scroll_y, scroll.scroll_y + max(1, scroll.size.height - 2))

    def action_scroll_visual_page_up(self) -> None:
        scroll = self._visual_scroll()
        scroll.scroll_y = max(0, scroll.scroll_y - max(1, scroll.size.height - 2))

    def action_scroll_visual_home(self) -> None:
        self._visual_scroll().scroll_y = 0

    def action_scroll_visual_end(self) -> None:
        scroll = self._visual_scroll()
        scroll.scroll_y = scroll.max_scroll_y

    def action_focus_visual_search(self) -> None:
        self.query_one("#visual-search", Input).focus()

    def action_focus_visual_sort(self) -> None:
        self.query_one("#visual-sort", Select).focus()

    def action_ignore_visual_shortcut(self) -> None:
        """Keep topology and operation shortcuts scoped to the topology screen."""

    def refresh_visualisation(self) -> None:
        self.query_one("#visual", Static).update(
            self.app._render_visual_overview(self.search_query, self.sort_mode)
        )
        self.query_one("#visual-status", Static).update(self.app._refresh_status_text())

    def action_refresh_inventory(self) -> None:
        """Refresh the shared live inventory rather than merely redrawing stale data."""
        self.app.action_refresh()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "visual-search":
            self.search_query = event.value
            self.refresh_visualisation()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "visual-sort" and event.value is not Select.BLANK:
            self.sort_mode = str(event.value)
            self.refresh_visualisation()


class AnalyticsScreen(Screen):
    """Read-only analytics for one selected storage identity."""

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.pop_screen", "Back"),
        Binding("r", "refresh_analytics", "Refresh"),
    ]

    def __init__(self, identity):
        super().__init__()
        self.identity = identity
        self.window_seconds = 300

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("STORAGE ANALYTICS  ·  LIVE STORAGE OBSERVATION", id="analytics-heading")
        with Horizontal(id="analytics-toolbar"):
            yield Static("WINDOW", id="analytics-window-label")
            yield Select(
                [("5 minutes", 300), ("15 minutes", 900), ("1 hour", 3600)],
                value=300, allow_blank=False, id="analytics-window",
            )
        with VerticalScroll(id="analytics-scroll"):
            yield Static("", id="analytics-content", markup=False)
        yield Footer()

    def on_mount(self):
        self.refresh_analytics()

    def on_select_changed(self, event: Select.Changed):
        if event.select.id == "analytics-window" and event.value is not Select.BLANK:
            self.window_seconds = int(event.value)
            self.refresh_analytics()

    def refresh_analytics(self):
        self.query_one("#analytics-content", Static).update(
            self.app._render_analytics(self.identity, self.window_seconds)
        )

    def action_refresh_analytics(self):
        self.refresh_analytics()



class SystemAnalyticsScreen(Screen):
    """Host-wide storage activity and capacity overview."""

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.pop_screen", "Back"),
        Binding("r", "refresh_analytics", "Refresh"),
        Binding("enter", "open_selected_device", "Open device detail"),
        Binding("d", "open_selected_device", "Device detail"),
        Binding("a", "open_selected_device", "Device detail"),
    ]

    def __init__(self):
        super().__init__()
        self.window_seconds = 300
        devices = self.app_devices()
        self.selected_device_id = devices[0].id if devices else None

    @staticmethod
    def app_devices():
        return sorted(
            (node for node in device_manager.storage_nodes.values()
             if node.node_type.casefold() == "disk"),
            key=lambda node: node.name.casefold(),
        )

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("SYSTEM STORAGE ANALYTICS  ·  AGGREGATE OVERVIEW", id="system-analytics-heading")
        devices = self.app_devices()
        options = [
            (f"{node.name}  ·  {node.model or node.path}", node.id)
            for node in devices
        ] or [("No disk-class devices detected", "")]
        with Horizontal(id="system-analytics-toolbar"):
            yield Static("WINDOW", id="system-analytics-window-label")
            yield Select(
                [("5 minutes", 300), ("15 minutes", 900), ("1 hour", 3600)],
                value=300, allow_blank=False, id="system-analytics-window",
            )
            yield Static("INSPECT DISK", id="system-analytics-device-label")
            yield Select(
                options, value=self.selected_device_id or "",
                allow_blank=False, disabled=not devices,
                id="system-analytics-device",
            )
        with VerticalScroll(id="system-analytics-scroll"):
            yield Static("", id="system-analytics-content", markup=False)
        yield Footer()

    def on_mount(self) -> None:
        self.set_focus(None)
        self.refresh_analytics()

    def on_resize(self, event) -> None:
        toolbar = self.query_one("#system-analytics-toolbar", Horizontal)
        window = self.query_one("#system-analytics-window", Select)
        device = self.query_one("#system-analytics-device", Select)
        if event.size.width < 90:
            toolbar.styles.layout = "vertical"
            toolbar.styles.height = 7
            window.styles.width = "100%"
            device.styles.width = "100%"
        else:
            toolbar.styles.layout = "horizontal"
            toolbar.styles.height = 3
            window.styles.width = 22
            device.styles.width = 40

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "system-analytics-window" and event.value is not Select.BLANK:
            self.window_seconds = int(event.value)
            self.refresh_analytics()
        elif event.select.id == "system-analytics-device" and event.value is not Select.BLANK:
            self.selected_device_id = str(event.value)

    def refresh_analytics(self) -> None:
        devices = self.app_devices()
        picker = self.query_one("#system-analytics-device", Select)
        options = [
            (f"{node.name}  ·  {node.model or node.path}", node.id)
            for node in devices
        ] or [("No disk-class devices detected", "")]
        current_ids = {node.id for node in devices}
        if self.selected_device_id not in current_ids:
            self.selected_device_id = devices[0].id if devices else None
        picker.set_options(options)
        picker.disabled = not devices
        if self.selected_device_id:
            picker.value = self.selected_device_id
        self.query_one("#system-analytics-content", Static).update(
            self.app._render_system_analytics(self.window_seconds)
        )

    def action_open_selected_device(self) -> None:
        node = device_manager.storage_nodes.get(self.selected_device_id)
        if node is None or node.node_type.casefold() != "disk":
            self.app.notify("Select a detected disk to inspect its detailed analytics.", severity="warning")
            return
        self.app.push_screen(AnalyticsScreen(self.app._analytics_identity(node)))

    def action_refresh_analytics(self) -> None:
        self.refresh_analytics()

def terminal_uses_ascii(encoding=None, term=None):
    """Return whether the current terminal needs conservative ASCII glyphs."""
    encoding = encoding if encoding is not None else getattr(sys.stdout, "encoding", None)
    term = term if term is not None else os.environ.get("TERM", "")
    if term.casefold() == "dumb" or not encoding:
        return True
    try:
        "█░▁".encode(encoding)
    except (LookupError, UnicodeEncodeError):
        return True
    return False


def format_bytes(value):
    """Format a byte count without inventing a value for missing measurements."""
    if value is None:
        return "Unknown"
    amount = float(value)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if amount < 1024 or unit == "PiB":
            return f"{amount:,.1f} {unit}" if unit != "B" else f"{int(amount):,} B"
        amount /= 1024
    return f"{amount:,.1f} PiB"


def _capacity_label(node):
    return format_bytes(node.size)


def filesystem_capacity_validation_error(node):
    """Explain why filesystem utilisation cannot safely be presented."""
    if node.capacity_issue:
        return node.capacity_issue
    percent = node.filesystem_use_percent
    total = node.filesystem_size
    used = node.filesystem_used
    available = node.filesystem_available
    if total is None or total <= 0:
        return "Filesystem total capacity is missing or invalid."
    if used is None or not 0 <= used <= total:
        return "Filesystem used capacity is missing or outside total capacity."
    if available is not None and not 0 <= available <= total - used:
        return "Filesystem available capacity is inconsistent with total/used capacity."
    if percent is None:
        return "Utilisation percentage not reported."
    if not 0 <= percent <= 100:
        return "Reported utilisation is outside the 0–100% range."
    # The established lsblk percentage is validated against used / total.
    # Reserved/unavailable space remains a distinct part of the capacity graph.
    expected = (used / total) * 100
    if abs(percent - expected) > 1.0:
        return "Reported utilisation disagrees with used / total capacity."
    return None


def validated_usage_percent(node):
    """Return filesystem utilisation only when its capacity inputs are coherent."""
    if filesystem_capacity_validation_error(node) is not None:
        return None
    return node.filesystem_use_percent


def inventory_snapshot(nodes):
    """Capture stable user-visible inventory fields for change detection."""
    return {
        identity: (
            node.path, node.node_type, node.size, node.filesystem_size,
            node.filesystem_used, node.filesystem_available,
            node.filesystem_type, tuple(sorted(node.mount_points)),
        )
        for identity, node in nodes.items()
    }


def _material_capacity_change(previous, current):
    """Ignore ordinary small write churn; report topology or material capacity shifts."""
    if previous[2:4] != current[2:4]:
        return True
    old_total, new_total = previous[3], current[3]
    total = new_total if new_total is not None else old_total
    if total is None:
        return previous[4:6] != current[4:6]
    threshold = max(64 * 1024 * 1024, int(total * 0.01))
    for old_value, new_value in zip(previous[4:6], current[4:6]):
        if old_value is None or new_value is None:
            if old_value != new_value:
                return True
        elif abs(old_value - new_value) >= threshold:
            return True
    return False


def compare_inventory_snapshots(previous, current):
    """Summarise material inventory changes without generating per-poll noise."""
    added = sorted(current.keys() - previous.keys())
    removed = sorted(previous.keys() - current.keys())
    capacity = sorted(
        identity for identity in previous.keys() & current.keys()
        if _material_capacity_change(previous[identity], current[identity])
    )
    mounts = sorted(
        identity for identity in previous.keys() & current.keys()
        if previous[identity][7] != current[identity][7]
    )
    return {
        "added": added,
        "removed": removed,
        "capacity": capacity,
        "mounts": mounts,
    }


def compare_health_statuses(previous, current):
    """Return status transitions for devices sampled successfully in this poll."""
    return [
        (identity, previous[identity], status)
        for identity, status in sorted(current.items())
        if identity in previous and previous[identity] != status
    ]


def calculate_io_rates(previous, current, elapsed):
    """Calculate byte rates; first samples, resets and missing devices stay unknown."""
    if elapsed <= 0:
        return {}
    rates = {}
    for identity, (read_bytes, write_bytes) in current.items():
        prior = previous.get(identity)
        if prior is None:
            rates[identity] = (None, None)
            continue
        old_read, old_write = prior
        if read_bytes < old_read or write_bytes < old_write:
            rates[identity] = (None, None)
            continue
        rates[identity] = (
            (read_bytes - old_read) / elapsed,
            (write_bytes - old_write) / elapsed,
        )
    return rates


def format_rate(value):
    if value is None:
        return "—"
    amount = float(value)
    for unit in ("B/s", "KiB/s", "MiB/s", "GiB/s"):
        if amount < 1024 or unit == "GiB/s":
            return f"{amount:,.1f} {unit}" if unit != "B/s" else f"{amount:,.0f} B/s"
        amount /= 1024
    return f"{amount:,.1f} GiB/s"


def storage_identity_from_tree_data(data, storage_nodes):
    """Return a known storage ID, ignoring Textual's structural-node payloads."""
    if not isinstance(data, str):
        return None
    return data if data in storage_nodes else None


class DiskTuiApp(App):
    """A storage overview and topology explorer."""

    CSS_PATH = "disk_tui.tcss"
    TITLE = "Disk View"
    SUB_TITLE = "Linux storage console"

    BINDINGS = [
        ("j", "move_down", "Next node"),
        ("k", "move_up", "Previous node"),
        ("h", "collapse_or_parent", "Parent"),
        ("left", "collapse_or_parent", "Parent"),
        ("l", "expand_or_child", "Expand"),
        ("right", "expand_or_child", "Expand"),
        ("/", "focus_search", "Search"),
        ("s", "focus_sort", "Sort"),
        ("H", "check_health", "Device health"),
        ("u", "usage_analysis", "Filesystem usage"),
        ("f", "show_filesystems", "Filesystem navigator"),
        ("v", "show_visualisation", "Disk visualisation"),
        ("a", "show_analytics", "Selected-device analytics"),
        ("A", "show_system_analytics", "System analytics overview"),
        ("c", "copy_identifier", "Copy identifiers"),
        ("o", "open_mount_point", "Open mount point"),
        ("d", "show_diagnostics", "Kernel diagnostics"),
        ("e", "eject_device", "Safe eject"),
        ("m", "mount_partition", "Mount"),
        ("M", "umount_partition", "Unmount"),
        Binding("r", "refresh", "Refresh", priority=True),
        ("p", "toggle_expand_all", "Expand/collapse all"),
        ("i", "focus_details", "Details"),
        ("q", "quit", "Quit"),
        Binding("ctrl+p", "command_palette", "Command palette", priority=True),
        Binding("question_mark", "show_help", "Help"),
        Binding("b", "previous_selection", "Previous selection"),
    ]

    def __init__(self):
        super().__init__()
        self.b_idx = 0  # retained as harmless compatibility state for callers
        self.p_idx = 0
        self.selected_node_id = None
        self._selection_history = []
        self.search_query = ""
        self.sort_mode = "name"
        self._node_tree = {}
        self._children = {}
        self._health_snapshot = {}
        self._health_request_node = None
        self._visual_node_ids = []
        self._last_refresh_at = None
        self._last_filesystem_refresh_at = None
        self._refresh_in_flight = False
        self._refresh_interval_seconds = 30.0
        self._filesystem_refresh_interval_seconds = 15.0
        self._io_refresh_interval_seconds = 1.0
        self._filesystem_refresh_in_flight = False
        self._io_poll_in_flight = False
        self._io_previous = {}
        self._io_previous_at = None
        self._io_rates = {}
        self._io_history = {}
        self._analytics = AnalyticsEngine(max_samples=900)
        self._analytics_sample_interval_seconds = 5.0
        self._analytics_sample_at = None
        self._analytics_capacity_sample_at = None
        self._health_poll_in_flight = False
        self._last_health_refresh_at = None
        self._topology_screen = None
        self._inventory_before_refresh = {}
        self._last_inventory_changes = {"added": [], "removed": [], "capacity": [], "mounts": []}

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("Discovering storage inventory…", id="overview")
        with Horizontal(id="toolbar"):
            yield Input(placeholder="Filter by device, path, filesystem, UUID or mount point  (/)", id="search")
            yield Select(
                [("Name", "name"), ("Capacity (largest first)", "capacity"),
                 ("Mount point", "mount"), ("Filesystem", "filesystem"),
                 ("Health (attention first)", "health")],
                value="name", allow_blank=False, id="sort",
            )
        with Horizontal(id="workspace"):
            yield Tree("Storage topology", id="topology")
            with Vertical(id="detail-panel"):
                yield DetailPanel("Select a storage node to inspect its details.", id="details", markup=False)
                yield Static("Health is queried on demand. Press H on a physical disk.", id="health")
        yield Footer()

    def on_mount(self):
        self._topology_screen = self.screen
        if device_manager.last_error:
            self.notify(
                f"Storage inventory could not be refreshed: {device_manager.last_error}",
                title="Inventory error", severity="error",
            )
        self._update_overview()
        self._rebuild_topology()
        self.query_one("#topology", Tree).focus()
        if not device_manager.storage_nodes:
            self.action_refresh()
        self.set_interval(self._refresh_interval_seconds, self.action_refresh, name="live-storage-inventory")
        self.set_interval(self._filesystem_refresh_interval_seconds, self.action_refresh_filesystem_capacity, name="live-filesystem-capacity")
        self.set_interval(self._io_refresh_interval_seconds, self.action_poll_io, name="live-block-io")
        self.action_poll_io()
        self.set_timer(5.0, self.action_refresh_device_health, name="initial-device-health")
        self.set_interval(60.0, self.action_refresh_device_health, name="live-device-health")

    def _matches(self, node, query):
        if not query:
            return True
        health_cache = self._health_snapshot
        values = (
            node.name, node.path, node.node_type, node.filesystem_type,
            node.filesystem_label, node.filesystem_uuid, node.signature_uuid,
            node.partition_label, node.partition_uuid, node.model, node.vendor,
            node.transport, " ".join(node.mount_points),
            health_cache[node.id].status if node.id in health_cache else "not queried",
        )
        haystack = " ".join(str(value or "") for value in values).casefold()
        return query in haystack

    def _build_relationships(self):
        nodes = device_manager.storage_nodes
        self._health_snapshot = device_manager.health_cache
        children = {identity: [] for identity in nodes}
        for identity, node in nodes.items():
            for child_id in node.children:
                if child_id in nodes and child_id != identity and child_id not in children[identity]:
                    children[identity].append(child_id)
            if node.parent_id in nodes and identity not in children[node.parent_id]:
                children[node.parent_id].append(identity)
        self._children = children
        self._node_tree = nodes

    def _sort_key(self, identity, sort_mode=None):
        node = self._node_tree[identity]
        mode = sort_mode or self.sort_mode
        if mode == "capacity":
            return (node.size is None, -(node.size or 0), node.name.casefold())
        if mode == "mount":
            return ((min(node.mount_points).casefold() if node.mount_points else "~"),
                    node.name.casefold())
        if mode == "filesystem":
            return ((node.filesystem_type or "~").casefold(), node.name.casefold())
        if mode == "health":
            health = self._health_snapshot.get(identity)
            status = health.status if health else "not-queried"
            rank = {"warning": 0, "unknown": 1, "unavailable": 2,
                    "not-queried": 3, "healthy": 4}
            return (rank.get(status, 2), node.name.casefold())
        return node.name.casefold()

    def _visible_node_ids(self, query):
        nodes = self._node_tree
        if not query:
            return set(nodes)
        visible = {identity for identity, node in nodes.items() if self._matches(node, query)}
        # Keep ancestors visible so a matching descendant remains in context.
        for identity in tuple(visible):
            parent = nodes[identity].parent_id
            seen = set()
            while parent in nodes and parent not in seen:
                seen.add(parent)
                visible.add(parent)
                parent = nodes[parent].parent_id
        return visible

    def _node_label(self, node):
        mounted = "  [mounted]" if node.mount_points else ""
        fs = f"  {node.filesystem_type}" if node.filesystem_type != "unknown" else ""
        validated_percent = validated_usage_percent(node)
        usage = (f"  {validated_percent:.0f}% used"
                 if validated_percent is not None else "")
        health = self._health_snapshot.get(node.id)
        health_label = f"  [health: {health.status}]" if health else ""
        return Text(
            f"{node.name}  {node.node_type}{fs}  {_capacity_label(node)}"
            f"{usage}{mounted}{health_label}"
        )

    def _rebuild_topology(self, preferred_id=None):
        tree = self.query_one("#topology", Tree)
        expanded_ids = set()
        def capture_expanded(parent):
            for child in parent.children:
                identity = storage_identity_from_tree_data(
                    child.data, device_manager.storage_nodes
                )
                if identity is not None and child.is_expanded:
                    expanded_ids.add(identity)
                capture_expanded(child)
        capture_expanded(tree.root)
        tree.auto_expand = False
        if preferred_id is None:
            preferred_id = self.selected_node_id
        self._build_relationships()
        nodes = self._node_tree
        tree.clear()
        tree.root.expand()
        if not nodes:
            tree.root.add_leaf("No block devices detected", data=None)
            self.selected_node_id = None
            self._show_empty_details()
            return

        query = self.search_query.casefold().strip()
        visible = self._visible_node_ids(query)
        match_count = sum(1 for node in nodes.values() if self._matches(node, query))
        tree.root.label = Text(
            f"Storage topology · {len(nodes)} nodes · {match_count} matching"
            if query else f"Storage topology · {len(nodes)} nodes"
        )
        roots = [identity for identity, node in nodes.items()
                 if node.parent_id not in nodes or node.parent_id == identity]
        # Any cyclic or otherwise disconnected nodes are attached once below.
        roots.sort(key=self._sort_key)
        visited = set()

        def add_branch(parent, identity, depth=0):
            if identity in visited or identity not in visible:
                return None
            visited.add(identity)
            node = nodes[identity]
            children = [child for child in self._children.get(identity, []) if child in visible]
            branch = parent.add(
                self._node_label(node), data=identity,
                expand=(depth == 0 or bool(query) or identity in expanded_ids),
            ) if children else parent.add_leaf(self._node_label(node), data=identity)
            for child in sorted(children, key=self._sort_key):
                add_branch(branch, child, depth + 1)
            return branch

        for identity in roots:
            add_branch(tree.root, identity)
        for identity in sorted(visible - visited, key=self._sort_key):
            add_branch(tree.root, identity)

        target = preferred_id if preferred_id in visible else None
        if target is None:
            visible_roots = [
                identity for identity in visible
                if nodes[identity].parent_id not in visible
            ]
            candidates = visible_roots or list(visible)
            target = sorted(candidates, key=self._sort_key)[0] if candidates else None
        if target is not None:
            # Expand the path to the selected node before moving the cursor.
            ancestor = nodes[target].parent_id
            seen = set()
            while ancestor in nodes and ancestor not in seen:
                seen.add(ancestor)
                try:
                    tree.get_node_by_id(self._tree_node_ids[ancestor]).expand()
                except (AttributeError, KeyError, ValueError):
                    pass
                ancestor = nodes[ancestor].parent_id
            self.selected_node_id = target
            self._show_node_details(target)
            self.call_after_refresh(self._focus_tree_node, target)
        else:
            self.selected_node_id = None
            self._show_empty_details()

    def _render_visual_overview(self, search_query=None, sort_mode=None):
        """Build the dedicated visual screen's disk panels and free-space graphs."""
        nodes = device_manager.storage_nodes
        panels = []
        visual_ids = []
        query = self.search_query if search_query is None else search_query
        visible = self._visible_node_ids(query.casefold().strip())
        roots = [nodes[key] for key in device_manager.roots if key in nodes and key in visible]
        filesystem_by_identity = {
            filesystem.identity: filesystem for filesystem in device_manager.filesystems
        }
        memberships = {}
        for filesystem in device_manager.filesystems:
            for member_id in filesystem.member_node_ids:
                memberships.setdefault(member_id, []).append(filesystem.identity)
        uuid_matches = {}
        for filesystem in device_manager.filesystems:
            if filesystem.uuid:
                uuid_matches.setdefault(filesystem.uuid.casefold(), []).append(filesystem.identity)
        node_filesystem_identity = {
            member_id: identities[0]
            for member_id, identities in memberships.items()
            if len(identities) == 1
        }
        for node in nodes.values():
            if node.id in node_filesystem_identity or not node.filesystem_uuid:
                continue
            matches = uuid_matches.get(node.filesystem_uuid.casefold(), [])
            if len(matches) == 1:
                node_filesystem_identity[node.id] = matches[0]
        seen_filesystem_cards = {}
        for disk in sorted(roots, key=lambda item: self._sort_key(item.id, sort_mode)):
            cards = []
            # A whole-device filesystem (for example, a directly formatted
            # removable disk or loop device) is itself a visual storage layer.
            if disk.is_partition or disk.filesystem_type != "unknown" or disk.mount_points:
                pending = [disk.id]
            else:
                pending = list(self._children.get(disk.id, []))
            seen = set()
            while pending:
                identity = pending.pop(0)
                if identity in seen or identity not in nodes or identity not in visible:
                    continue
                seen.add(identity)
                node = nodes[identity]
                children = self._children.get(identity, [])
                filesystem_identity = node_filesystem_identity.get(identity, "")
                filesystem_record = filesystem_by_identity.get(filesystem_identity)
                filesystem_label = (
                    filesystem_record.uuid or filesystem_record.identity
                    if filesystem_record is not None else node.filesystem_uuid
                )
                if (
                    filesystem_identity and filesystem_identity in seen_filesystem_cards
                ):
                    first_member = seen_filesystem_cards[filesystem_identity]
                    cards.append(Panel(
                        Text(
                            f"Member of filesystem {filesystem_label}\n"
                            f"Filesystem capacity is shown with {first_member}; "
                            "this member is not counted again.",
                            style="dim",
                        ),
                        title="FILESYSTEM MEMBER",
                        border_style="grey50",
                        padding=(0, 1),
                    ))
                    pending.extend(sorted(children, key=lambda child_id: self._sort_key(child_id, sort_mode)))
                    continue
                if filesystem_identity:
                    seen_filesystem_cards[filesystem_identity] = node.path or node.name
                if node.is_partition or node.filesystem_type != "unknown" or not children:
                    visual_ids.append(identity)
                    label = node.filesystem_label or node.partition_label or node.name
                    detail = Text()
                    detail.append(f"{label}  ", style="bold")
                    detail.append(f"{node.path or node.name}  ", style="cyan")
                    capacity = node.filesystem_size if node.filesystem_size is not None else node.size
                    detail.append(format_bytes(capacity))
                    detail.append(f"  {node.filesystem_type.upper()}", style="dim")
                    detail.append("\n")
                    percent = validated_usage_percent(node)
                    total = node.filesystem_size
                    used = node.filesystem_used
                    available = node.filesystem_available
                    if percent is not None and total and used is not None and available is not None:
                        graph_width = 28
                        used_units = min(graph_width, round(used / total * graph_width))
                        free_units = min(graph_width - used_units, round(available / total * graph_width))
                        reserved_units = graph_width - used_units - free_units
                        free_percent = available / total * 100
                        detail.append("  USED      ", style="bold")
                        used_glyph = "#" if terminal_uses_ascii() else "█"
                        free_glyph = "+" if terminal_uses_ascii() else "█"
                        reserved_glyph = "." if terminal_uses_ascii() else "░"
                        detail.append(used_glyph * used_units, style="bright_blue")
                        detail.append(f"  {percent:.1f}%  {format_bytes(used)}", style="bold")
                        detail.append("\n")
                        detail.append("  FREE      ", style="bold")
                        detail.append(free_glyph * free_units, style="bright_green")
                        detail.append(reserved_glyph * reserved_units, style="grey50")
                        detail.append(f"  {free_percent:.1f}%  {format_bytes(available)} available", style="bold green")
                        detail.append("\n")
                        if reserved_units:
                            detail.append(
                                f"  Reserved / unavailable: {format_bytes(max(0, total - used - available))}",
                                style="dim",
                            )
                    elif percent is not None:
                        detail.append("  FREE SPACE GRAPH UNAVAILABLE  ·  available capacity not reported", style="yellow")
                        detail.append("\n")
                        detail.append(f"  Used: {format_bytes(used)}  ·  utilisation: {percent:.1f}%", style="bold")
                    else:
                        detail.append(
                            "  FREE SPACE GRAPH UNAVAILABLE  ·  " +
                            (filesystem_capacity_validation_error(node) or "capacity data incomplete"),
                            style="yellow",
                        )
                    detail.append("\n")
                    detail.append("  " + (", ".join(node.mount_points) if node.mount_points else "Not mounted"),
                                  style="green" if node.mount_points else "dim")
                    if node.backing_devices or node.holders:
                        detail.append("\n  Layer links: " + ", ".join(node.backing_devices + node.holders), style="dim")
                    cards.append(Panel(detail, title=node.node_type.upper(),
                                       border_style="bright_blue" if identity == self.selected_node_id else "grey50",
                                       padding=(0, 1),
                                       box=box.ASCII if terminal_uses_ascii() else box.ROUNDED))
                pending.extend(sorted(children, key=lambda identity: self._sort_key(identity, sort_mode)))
            if not cards:
                cards = [Panel(Text("No child partitions or filesystem layers reported.", style="dim"))]
            title = f"{disk.vendor} {disk.model}".strip() or disk.name
            read_rate, write_rate = self._io_rates.get(disk.id, (None, None))
            subtitle = (f"{disk.path or disk.name} · {format_bytes(disk.size)} · "
                        f"{disk.transport or 'transport unknown'} · R {format_rate(read_rate)} · "
                        f"W {format_rate(write_rate)} · R5m {self._io_sparkline(disk.id, 0)} "
                        f"W5m {self._io_sparkline(disk.id, 1)}")
            panels.append(Panel(Columns(cards, equal=True, expand=True), title=title,
                                subtitle=subtitle,
                                border_style="bright_blue" if disk.id == self.selected_node_id else "grey50",
                                box=box.ASCII if terminal_uses_ascii() else box.ROUNDED))
        self._visual_node_ids = list(dict.fromkeys(visual_ids))
        renderable = (Group(*panels) if panels
                      else Panel(Text("No block devices detected. Refresh to retry discovery.", style="yellow"),
                                 title="Storage overview"))
        return renderable

    def _focus_tree_node(self, identity):
        if identity != self.selected_node_id:
            return
        try:
            tree = self.query_one("#topology", Tree)
            tree_node = tree.get_node_by_id(self._tree_node_ids[identity])
            tree.move_cursor(tree_node)
        except (AttributeError, KeyError, ValueError):
            return

    @property
    def _tree_node_ids(self):
        """Map stable inventory IDs to the current Textual tree's internal IDs."""
        tree = self.query_one("#topology", Tree)
        result = {}
        def visit(parent):
            for child in parent.children:
                identity = storage_identity_from_tree_data(
                    child.data, device_manager.storage_nodes
                )
                if identity is not None:
                    result[identity] = child.id
                visit(child)
        visit(tree.root)
        return result

    def _refresh_status_text(self):
        updated = self._last_refresh_at or "not yet refreshed"
        state = ("STALE — refresh failed" if device_manager.last_error else
                 "INITIALISING" if self._last_refresh_at is None else "LIVE")
        health_updated = self._last_health_refresh_at or "not yet queried"
        filesystem_updated = self._last_filesystem_refresh_at or "not yet refreshed"
        return (f"{state}  ·  inventory {updated} (poll {self._refresh_interval_seconds:.0f}s)"
                f"  ·  filesystem {filesystem_updated} (poll {self._filesystem_refresh_interval_seconds:.0f}s)"
                f"  ·  I/O poll {self._io_refresh_interval_seconds:.0f}s"
                f"  ·  SMART/NVMe {health_updated} (60s)")

    def _update_overview(self):
        if self.screen is not self._topology_screen:
            return
        nodes = device_manager.storage_nodes
        roots = [nodes[key] for key in device_manager.roots if key in nodes]
        mounts = device_manager.mounts
        health = device_manager.health_cache
        largest = max((node for node in roots if node.size is not None), key=lambda node: node.size, default=None)
        largest_label = (
            f"LARGEST ROOT NODE  {largest.name} {format_bytes(largest.size)}"
            if largest else "LARGEST ROOT NODE  Unknown"
        )
        warnings = sum(1 for item in health.values() if item.status == "warning")
        discovery_warnings = len(device_manager.warnings)
        text = (
            f"DEVICES  {len(roots)}     "
            f"STORAGE LAYERS  {len(nodes)}     "
            f"MOUNT INSTANCES  {len(mounts)}     "
            f"{largest_label}     "
            f"HEALTH WARNINGS  {warnings}     "
            f"DISCOVERY WARNINGS  {discovery_warnings}     "
            f"{self._refresh_status_text()}"
        )
        self.query_one("#overview", Static).update(text)

    def _show_empty_details(self):
        self.query_one("#details", Static).update(
            "No storage node is selected.\n\n"
            "The inventory may be empty, or the current filter has no matches. "
            "Clear the search field or refresh the inventory."
        )
        self.query_one("#health", Static).update(
            "DEVICE HEALTH\nNot queried. Select a physical disk and press H."
        )

    def _show_node_details(self, identity):
        node = device_manager.storage_nodes.get(identity)
        if node is None:
            self._show_empty_details()
            return
        parent = device_manager.storage_nodes.get(node.parent_id) if node.parent_id else None
        children = [device_manager.storage_nodes[item].name
                    for item in self._children.get(identity, [])
                    if item in device_manager.storage_nodes]
        capacity = format_bytes(node.size)
        capacity_warning = filesystem_capacity_validation_error(node)
        utilisation = validated_usage_percent(node)
        lines = [
            f"{node.name}  ·  {node.node_type.upper()}",
            "",
            "DEVICE IDENTITY",
            f"PATH                 {node.path or 'Unknown'}",
            f"DEVICE CLASS        {node.transport or node.node_type or 'Unknown'}",
            f"MODEL               {' '.join(x for x in (node.vendor, node.model) if x) or 'Unknown'}",
            f"SERIAL              {node.serial or 'Unknown'}",
            f"READ ONLY           {'Yes' if node.read_only else 'No' if node.read_only is False else 'Unknown'}",
            f"ROTATIONAL          {'Yes' if node.rotational else 'No' if node.rotational is False else 'Unknown'}",
            f"REMOVABLE           {'Yes' if node.removable else 'No' if node.removable is False else 'Unknown'}",
            "",
            "BLOCK CAPACITY & ACTIVITY",
            f"BLOCK CAPACITY      {capacity}",
            f"READ RATE           {format_rate(self._io_rates.get(identity, (None, None))[0])}",
            f"WRITE RATE          {format_rate(self._io_rates.get(identity, (None, None))[1])}",
            "",
            "FILESYSTEM & PARTITION",
            f"TYPE                {node.filesystem_type or 'Unknown'}",
            f"VERSION             {node.filesystem_version or 'Unknown'}",
            f"LABEL               {node.filesystem_label or node.partition_label or 'Unknown'}",
            f"FILESYSTEM UUID     {node.filesystem_uuid or 'Unknown'}",
            f"PARTITION UUID      {node.partition_uuid or 'Unknown'}",
            f"PARTITION TYPE      {node.partition_type or 'Unknown'}",
            f"PARTITION TABLE     {node.partition_table_type or 'Unknown'}",
            f"CONTENT SIGNATURE   {node.signature_uuid or 'None'}",
            f"FILESYSTEM CAPACITY {format_bytes(node.filesystem_size)}",
            f"FILESYSTEM USED     {format_bytes(node.filesystem_used)}",
            f"AVAILABLE TO USER   {format_bytes(node.filesystem_available)}",
            f"UTILISATION         {f'{utilisation:.1f}%' if utilisation is not None else 'Unknown'}",
            f"CAPACITY VALIDATION {capacity_warning or 'Consistent / not reported'}",
            f"MOUNT STATE         {'Mounted' if node.mount_points else 'Not mounted / unknown'}",
            f"MOUNT TARGETS       {', '.join(node.mount_points) or 'None observed'}",
            "",
            "TOPOLOGY",
            f"PARENT              {parent.name if parent else node.parent_name or 'Top-level / unknown'}",
            f"CHILDREN            {', '.join(children) or 'None'}",
            f"BACKING DEVICES     {', '.join(node.backing_devices) or 'None reported'}",
            f"HOLDERS             {', '.join(node.holders) or 'None reported'}",
            f"IDENTITY            {node.id}",
            f"MAJOR:MINOR         {node.major_minor or 'Unknown'}",
        ]
        filesystem = next((
            item for item in device_manager.filesystems
            if node.id in item.member_node_ids
        ), None)
        if filesystem is None and node.filesystem_uuid:
            uuid_matches = [
                item for item in device_manager.filesystems
                if item.uuid and item.uuid.casefold() == node.filesystem_uuid.casefold()
            ]
            if len(uuid_matches) == 1:
                filesystem = uuid_matches[0]
        if filesystem is not None:
            lines.extend([
                "",
                "FILESYSTEM RELATIONSHIPS",
                f"IDENTITY SOURCE      {filesystem.identity_source}",
                f"MEMBER BLOCK NODES   {len(filesystem.member_node_ids)}",
                f"SUBVOLUMES           {len(filesystem.subvolumes)}",
            ])
            if len(filesystem.member_node_ids) > 1:
                lines.append(
                    "CAPACITY SEMANTICS   Shared filesystem-wide capacity; do not add across members."
                )
        self.query_one("#details", Static).update("\n".join(lines))
        health = device_manager.health_cache.get(identity)
        self._show_health(health, node)

    def _show_health(self, health, node):
        panel = self.query_one("#health", Static)
        panel.remove_class("warning", "unknown")
        if health is None:
            panel.add_class("unknown")
            panel.update(
                "DEVICE HEALTH  ·  NOT QUERIED\n"
                "Press H on a physical disk to request optional SMART / NVMe telemetry.\n"
                "Health is independent of filesystem utilisation."
            )
            return
        if health.status == "warning":
            panel.add_class("warning")
        elif health.status != "healthy":
            panel.add_class("unknown")
        lines = [
            f"DEVICE HEALTH  ·  {health.status.upper()}",
            f"Source: {health.source}  |  Device: {health.path}",
        ]
        if health.error:
            lines.append(f"Unavailable: {health.error}")
        for metric in health.metrics:
            suffix = f" {metric.unit}" if metric.unit else ""
            lines.append(f"{metric.name}: {metric.value}{suffix}")
        panel.update("\n".join(lines))

    def on_tree_node_highlighted(self, event: Tree.NodeHighlighted):
        identity = storage_identity_from_tree_data(
            event.node.data, device_manager.storage_nodes
        )
        if identity is not None:
            previous = self.selected_node_id
            if previous and previous != identity and previous in device_manager.storage_nodes:
                if not self._selection_history or self._selection_history[-1] != previous:
                    self._selection_history.append(previous)
                    del self._selection_history[:-50]
            self.selected_node_id = identity
            self._show_node_details(identity)


    def on_input_changed(self, event: Input.Changed):
        if event.input.id == "search":
            self.search_query = event.value
            self._rebuild_topology(self.selected_node_id)

    def on_select_changed(self, event: Select.Changed):
        if event.select.id == "sort" and event.value is not Select.BLANK:
            self.sort_mode = str(event.value)
            self._rebuild_topology(self.selected_node_id)

    def on_resize(self, event):
        # The application handler also receives resize events while pushed
        # screens are active. The topology layout belongs only to the base screen.
        if len(self.screen.query("#workspace")) == 0:
            return
        workspace = self.query_one("#workspace", Horizontal)
        tree = self.query_one("#topology", Tree)
        details = self.query_one("#detail-panel", Vertical)
        toolbar = self.query_one("#toolbar", Horizontal)
        search = self.query_one("#search", Input)
        sort = self.query_one("#sort", Select)
        overview = self.query_one("#overview", Static)
        if event.size.width < 60:
            toolbar.styles.layout = "vertical"
            toolbar.styles.height = 5
            search.styles.width = "100%"
            sort.styles.width = "100%"
            overview.styles.height = 4
        else:
            toolbar.styles.layout = "horizontal"
            toolbar.styles.height = 3
            search.styles.width = "1fr"
            sort.styles.width = 32
            overview.styles.height = 3
        if event.size.width < 110:
            workspace.styles.layout = "vertical"
            tree.styles.width = "100%"
            tree.styles.height = "2fr"
            details.styles.width = "100%"
            details.styles.height = "2fr"
        else:
            workspace.styles.layout = "horizontal"
            tree.styles.width = "62%"
            tree.styles.height = "1fr"
            details.styles.width = "38%"
            details.styles.height = "1fr"

    def action_previous_selection(self):
        """Return to the most recent still-visible storage identity."""
        if self.screen is not self._topology_screen:
            return
        tree = self.query_one("#topology", Tree)
        while self._selection_history:
            identity = self._selection_history.pop()
            if identity not in device_manager.storage_nodes:
                continue
            node_ids = self._tree_node_ids
            if identity not in node_ids:
                continue
            node = device_manager.storage_nodes[identity]
            ancestor = node.parent_id
            seen = set()
            while ancestor in device_manager.storage_nodes and ancestor not in seen:
                seen.add(ancestor)
                parent_id = node_ids.get(ancestor)
                if parent_id is not None:
                    tree.get_node_by_id(parent_id).expand()
                ancestor = device_manager.storage_nodes[ancestor].parent_id
            self.selected_node_id = identity
            tree.move_cursor(tree.get_node_by_id(node_ids[identity]))
            self._show_node_details(identity)
            return
        self.notify("No previous visible storage selection.", severity="information")

    def action_move_down(self):
        self.query_one("#topology", Tree).action_cursor_down()

    def action_move_up(self):
        self.query_one("#topology", Tree).action_cursor_up()

    def action_collapse_or_parent(self):
        tree = self.query_one("#topology", Tree)
        node = tree.cursor_node
        if node and node.children and node.is_expanded:
            node.collapse()
        elif node and node.parent and not node.parent.is_root:
            tree.move_cursor(node.parent)

    def action_expand_or_child(self):
        tree = self.query_one("#topology", Tree)
        node = tree.cursor_node
        if node and node.children:
            if node.is_collapsed:
                node.expand()
            else:
                tree.action_cursor_down()

    def action_select_node(self):
        self.query_one("#topology", Tree).action_select_cursor()

    def action_toggle_node(self):
        self.query_one("#topology", Tree).action_toggle_node()

    def action_toggle_expand_all(self):
        tree = self.query_one("#topology", Tree)
        if any(node.is_collapsed for node in tree.root.children):
            tree.root.expand_all()
        else:
            tree.root.collapse_all()

    def action_command_palette(self):
        """Open a searchable list of existing topology-screen commands."""
        if self.screen is not self._topology_screen:
            self.notify("Open the command palette from the topology screen.", severity="warning")
            return
        commands = [
            ("Refresh inventory", "refresh", "r"),
            ("Search inventory", "focus_search", "/"),
            ("Change sort order", "focus_sort", "s"),
            ("Filesystem navigator", "show_filesystems", "f"),
            ("Disk visualisation", "show_visualisation", "v"),
            ("System analytics overview", "show_system_analytics", "A"),
            ("Selected-device analytics", "show_analytics", "a"),
            ("Kernel diagnostics", "show_diagnostics", "d"),
            ("Keyboard help", "show_help", "?"),
        ]
        if any(identity in self._tree_node_ids for identity in self._selection_history):
            commands.append(("Previous selection", "previous_selection", "b"))
        node = device_manager.storage_nodes.get(self.selected_node_id)
        if node is not None:
            commands.append(("Show selected details", "focus_details", "i"))
            commands.append(("Copy device identifiers", "copy_identifier", "c"))
            if node.node_type.lower() == "disk":
                commands.append(("Device health", "check_health", "H"))
                if node.removable is True or (node.transport or "").casefold() == "usb":
                    commands.append(("Safe eject (guarded)", "eject_device", "e"))
            if node.mount_points:
                commands.append(("Filesystem usage analysis", "usage_analysis", "u"))
                commands.append(("Open mount point", "open_mount_point", "o"))
            partition = self._selected_partition()
            if partition is not None:
                if partition.mount_points or partition.mount_point:
                    commands.append(("Unmount filesystem (guarded)", "umount_partition", "M"))
                else:
                    commands.append(("Mount filesystem (guarded)", "mount_partition", "m"))
        self.push_screen(CommandPaletteScreen(commands), self._run_palette_command)

    def _run_palette_command(self, action):
        if action:
            getattr(self, f"action_{action}")()

    def action_show_help(self):
        self.push_screen(HelpScreen())

    def action_show_visualisation(self):
        """Open the disk visualisation as a separate screen."""
        self.push_screen(DiskVisualisationScreen(self.search_query, self.sort_mode))

    @staticmethod
    def _analytics_identity(node):
        """Bind history to kernel identity plus durable hardware/filesystem hints."""
        return f"{node.id}|{node.serial or node.path or node.name}|{node.filesystem_uuid or ''}"

    def action_show_analytics(self):
        """Open passive analytics for the currently selected storage node."""
        node = device_manager.storage_nodes.get(self.selected_node_id)
        if node is None:
            self.notify("Select a storage node before opening analytics.", severity="warning")
            return
        self.push_screen(AnalyticsScreen(self._analytics_identity(node)))

    def action_show_system_analytics(self):
        """Open aggregate host storage analytics without requiring a node selection."""
        self.push_screen(SystemAnalyticsScreen())

    def _analytics_disk_nodes(self):
        """Return one node per Linux disk-class block device; never include partitions."""
        return sorted(
            (node for node in device_manager.storage_nodes.values()
             if node.node_type.casefold() == "disk"),
            key=lambda node: node.name.casefold(),
        )

    def _analytics_unique_mounted_filesystems(self):
        """Return one filesystem-capacity view per canonical filesystem identity."""
        nodes = device_manager.storage_nodes
        unique = {}
        for filesystem in device_manager.filesystems:
            if not filesystem.mounts and not filesystem.mount_targets:
                continue
            members = [
                nodes[identity] for identity in filesystem.member_node_ids
                if identity in nodes
            ]
            representative = next((
                node for node in members
                if node.filesystem_size is not None and node.filesystem_size > 0
            ), members[0] if members else None)
            if representative is None:
                # Remote, virtual and mount-only filesystems may have no block
                # member. Their canonical FilesystemInfo is still a mounted
                # filesystem and must participate once in capacity totals.
                representative = StorageNode(
                    id=f"filesystem:{filesystem.identity}",
                    name=filesystem.label or filesystem.uuid or filesystem.identity,
                    path=filesystem.source,
                    node_type="filesystem",
                    filesystem_type=filesystem.filesystem_type,
                    filesystem_version=filesystem.version,
                    filesystem_label=filesystem.label,
                    filesystem_uuid=filesystem.uuid,
                    filesystem_uuid_source=filesystem.identity_source,
                )
            view = representative.model_copy(deep=True)
            # This is an analytics projection of a filesystem, not a block
            # member. Give it a unique canonical ID even when one block node
            # participates in multiple unresolved filesystem relationships.
            view.id = f"filesystem:{filesystem.identity}"
            view.capacity_issue = filesystem.capacity_issue
            view.filesystem_uuid = filesystem.uuid
            view.filesystem_uuid_source = filesystem.identity_source
            view.filesystem_size = (
                filesystem.size if filesystem.size is not None else representative.filesystem_size
            )
            view.filesystem_used = (
                filesystem.used if filesystem.used is not None else representative.filesystem_used
            )
            view.filesystem_available = (
                filesystem.available if filesystem.available is not None
                else representative.filesystem_available
            )
            view.filesystem_use_percent = (
                (view.filesystem_used / view.filesystem_size) * 100
                if view.filesystem_size and view.filesystem_used is not None else None
            )
            view.mount_points = list(filesystem.mount_targets or representative.mount_points)
            unique[filesystem.identity] = view
        return sorted(
            unique.values(),
            key=lambda node: min(node.mount_points) if node.mount_points else "",
        )

    def _analytics_local_reference(self, identity, counter, window_seconds):
        """Compare a device's selected-window median with its preceding retained history.

        The reference is deliberately device-local. Its median and 95th percentile
        describe observed rates, not a hardware capability or vendor specification.
        """
        if counter not in {"read_bytes", "write_bytes"}:
            raise ValueError("unsupported reference counter")
        summary = self._analytics.summary(identity, window_seconds)
        latest = summary.get("latest_sample_timestamp")
        if latest is None:
            return {"available": False, "reason": "waiting for samples"}

        current_key = f"{counter}_per_second"
        current = summary.get(current_key)
        history_window = (
            self._analytics.max_samples * self._analytics_sample_interval_seconds
        )
        observed = self._analytics.rate_series(identity, counter, history_window)
        if len(observed) < 2:
            return {"available": False, "reason": "insufficient retained history"}

        first_timestamp = observed[0][0]
        preceding_end = latest - window_seconds
        preceding_span = preceding_end - first_timestamp
        baseline_window = min(window_seconds, preceding_span)
        if baseline_window < 60:
            return {"available": False, "reason": "waiting for a preceding comparison window"}

        baseline_start = preceding_end - baseline_window
        baseline_values = [
            value for timestamp, value in observed
            if baseline_start < timestamp <= preceding_end
        ]
        if len(baseline_values) < 12:
            return {
                "available": False,
                "reason": "need at least 12 valid prior intervals",
                "sample_count": len(baseline_values),
                "window_seconds": baseline_window,
                "current": current,
            }

        ordered = sorted(baseline_values)
        count = len(ordered)
        middle = count // 2
        baseline_median = (
            ordered[middle] if count % 2
            else (ordered[middle - 1] + ordered[middle]) / 2
        )
        p95 = ordered[round((count - 1) * 0.95)]
        change_percent = (
            ((current / baseline_median) - 1) * 100
            if current is not None and baseline_median > 0 else None
        )
        return {
            "available": True,
            "current": current,
            "median": baseline_median,
            "p95": p95,
            "change_percent": change_percent,
            "window_seconds": baseline_window,
            "sample_count": count,
        }

    @staticmethod
    def _format_reference_change(reference):
        if not reference.get("available"):
            return "warming"
        current = reference.get("current")
        baseline = reference.get("median")
        if current is None:
            return "current unavailable"
        if baseline == 0:
            return "new activity" if current > 0 else "idle"
        change = reference.get("change_percent")
        return "—" if change is None else f"{change:+.0f}%"

    def _aggregate_rate_trace(self, identities, counter, window_seconds):
        """Sum only timestamps for which every included disk has a valid rate."""
        series = [
            dict(self._analytics.rate_series(identity, counter, window_seconds))
            for identity in identities
        ]
        if not series or any(not item for item in series):
            return ()
        common_times = set(series[0])
        for item in series[1:]:
            common_times.intersection_update(item)
        return tuple(
            (timestamp, sum(item[timestamp] for item in series))
            for timestamp in sorted(common_times)
        )

    @staticmethod
    def _analytics_filesystem_capacity_valid(node):
        """Accept only a complete, coherent, current canonical observation."""
        total = node.filesystem_size
        used = node.filesystem_used
        available = node.filesystem_available
        return (
            not node.capacity_issue
            and total is not None and total > 0 and used is not None
            and available is not None and 0 <= used <= total
            and 0 <= available <= total - used
        )

    def _render_system_analytics(self, window_seconds=300):
        """Render a host overview with explicit aggregation coverage and visual comparisons."""
        panel_box = box.ASCII if terminal_uses_ascii() else box.ROUNDED
        window_label = {
            300: "5 minutes", 900: "15 minutes", 3600: "1 hour",
        }.get(window_seconds, f"{window_seconds} seconds")

        def panel(title, body, accent="#42627d"):
            return Panel(
                body, title=Text(title, style=f"bold {accent}"),
                border_style=accent, box=panel_box, padding=(1, 2), expand=True,
            )

        def metric_table():
            result = Table.grid(padding=(0, 2), expand=True)
            result.add_column(ratio=1)
            result.add_column(justify="right")
            return result

        def aggregate_value(devices, field):
            known = [
                device["summary"].get(field)
                for device in devices
                if device["summary"].get(field) is not None
            ]
            return (sum(known), len(known)) if known else (None, 0)

        def format_coverage(value, known, total):
            display = "—" if value is None else format_rate(value)
            return f"{display}  ·  {known}/{total} disks reporting"

        def sparkline(values):
            if not values:
                return "insufficient aligned history"
            if max(values) == min(values):
                return "flat"
            levels = ".:-=+*#" if terminal_uses_ascii() else "▁▂▃▄▅▆▇█"
            if len(values) > 32:
                last = len(values) - 1
                values = [values[round(i * last / 31)] for i in range(32)]
            low, high = min(values), max(values)
            return "".join(
                levels[min(
                    len(levels) - 1,
                    int((value - low) / (high - low) * (len(levels) - 1)),
                )]
                for value in values
            )

        disks = self._analytics_disk_nodes()
        disk_data = []
        for node in disks:
            identity = self._analytics_identity(node)
            summary = self._analytics.summary(identity, window_seconds)
            disk_data.append({"node": node, "identity": identity, "summary": summary})

        total_disks = len(disk_data)
        read_total, read_coverage = aggregate_value(disk_data, "read_bytes_per_second")
        write_total, write_coverage = aggregate_value(disk_data, "write_bytes_per_second")
        read_iops_total, read_iops_coverage = aggregate_value(disk_data, "read_iops")
        write_iops_total, write_iops_coverage = aggregate_value(disk_data, "write_iops")

        io_overview = metric_table()
        io_overview.add_row(
            Text("AGGREGATE READ", style="bold #86b9ff"),
            Text(format_coverage(read_total, read_coverage, total_disks), style="bold #86b9ff"),
        )
        io_overview.add_row(
            Text("AGGREGATE WRITE", style="bold #e4ad71"),
            Text(format_coverage(write_total, write_coverage, total_disks), style="bold #e4ad71"),
        )
        read_iops_label = (
            "—" if read_iops_total is None
            else f"{read_iops_total:,.1f} ops/s  ({read_iops_coverage}/{total_disks} disks)"
        )
        write_iops_label = (
            "—" if write_iops_total is None
            else f"{write_iops_total:,.1f} ops/s  ({write_iops_coverage}/{total_disks} disks)"
        )
        io_overview.add_row(
            Text("Read / write IOPS", style="#a9bfd1"),
            Text(f"R {read_iops_label}  ·  W {write_iops_label}", style="#e6f1ff"),
        )
        io_overview.add_row(
            Text("Observation window", style="#a9bfd1"),
            Text(f"{window_label} · median per-disk interval rates, then summed", style="#d5e5f3"),
        )
        if not disks:
            io_overview.add_row(
                Text("Block-disk inventory", style="#a9bfd1"),
                Text("No Linux disk-class block devices detected", style="#d8cfad"),
            )

        identities = [item["identity"] for item in disk_data]
        read_history = self._aggregate_rate_trace(identities, "read_bytes", window_seconds)
        write_history = self._aggregate_rate_trace(identities, "write_bytes", window_seconds)
        trend = metric_table()
        trend.add_row(Text("READ TREND", style="#86b9ff"), Text(sparkline([v for _, v in read_history]), style="#86b9ff"))
        trend.add_row(Text("WRITE TREND", style="#e4ad71"), Text(sparkline([v for _, v in write_history]), style="#e4ad71"))
        if read_history or write_history:
            trend.add_row(
                Text("Aligned intervals", style="#a9bfd1"),
                Text(str(min(len(read_history), len(write_history))), style="#e6f1ff"),
            )
        else:
            trend.add_row(
                Text("Trend availability", style="#a9bfd1"),
                Text("Waiting for continuous history on every listed disk", style="#d8cfad"),
            )

        throughput_values = [
            value
            for item in disk_data
            for value in (
                item["summary"].get("read_bytes_per_second"),
                item["summary"].get("write_bytes_per_second"),
            )
            if value is not None
        ]
        common_scale = max(throughput_values, default=0.0)
        total_observed_bytes = sum(throughput_values)
        ascii_mode = terminal_uses_ascii()
        full_glyph, empty_glyph = ("#", ".") if ascii_mode else ("█", "·")

        def rate_bar(value, width=18):
            if value is None:
                return Text("not available", style="#718b9f")
            if common_scale <= 0:
                return Text(empty_glyph * width, style="#718b9f")
            filled = min(width, max(0, round(value / common_scale * width)))
            result = Text()
            result.append(full_glyph * filled, style="#86b9ff")
            result.append(empty_glyph * (width - filled), style="#334a5d")
            return result

        def device_panel(item):
            node = item["node"]
            summary = item["summary"]
            read_rate = summary.get("read_bytes_per_second")
            write_rate = summary.get("write_bytes_per_second")
            item_total = (
                read_rate + write_rate
                if read_rate is not None and write_rate is not None else None
            )
            share = (
                f"{item_total / total_observed_bytes * 100:.1f}% of observed bytes"
                if item_total is not None and total_observed_bytes > 0 else
                "traffic share unavailable; both counters required"
            )
            busy = summary.get("device_busy_percent")
            queue = summary.get("average_queue_depth")
            read_latency = summary.get("average_read_latency_ms")
            write_latency = summary.get("average_write_latency_ms")

            def metric(value, suffix=""):
                return "—" if value is None else f"{value:.2f}{suffix}"

            latest = summary.get("latest_sample_timestamp")
            age = None if latest is None else max(0.0, time.monotonic() - latest)
            freshness = (
                "warming" if age is None else
                f"stale {age:.0f}s" if age > 30 else f"sampled {age:.0f}s ago"
            )
            body = Table.grid(padding=(0, 1), expand=True)
            body.add_column(width=6)
            body.add_column(justify="right", width=16)
            body.add_column(ratio=1)
            body.add_row(Text("READ", style="#86b9ff"), Text(format_rate(read_rate), style="#86b9ff"), rate_bar(read_rate))
            body.add_row(Text("WRITE", style="#e4ad71"), Text(format_rate(write_rate), style="#e4ad71"), rate_bar(write_rate))
            body.add_row(
                Text("IOPS", style="#a9bfd1"),
                Text(f"R {metric(summary.get('read_iops'), ' ops/s')}  W {metric(summary.get('write_iops'), ' ops/s')}", style="#d5e5f3"),
                Text(share, style="#91a7b8"),
            )
            read_reference = self._analytics_local_reference(item["identity"], "read_bytes", window_seconds)
            write_reference = self._analytics_local_reference(item["identity"], "write_bytes", window_seconds)
            body.add_row(
                Text("VS OWN", style="#a9bfd1"),
                Text(
                    f"Read {self._format_reference_change(read_reference)}  /  "
                    f"Write {self._format_reference_change(write_reference)}",
                    style="#d8cfad",
                ),
                Text("versus prior device history", style="#91a7b8"),
            )
            body.add_row(
                Text("RESPONSE", style="#a9bfd1"),
                Text(f"busy {metric(busy, '%')}  queue {metric(queue)}", style="#d5e5f3"),
                Text(f"latency R {metric(read_latency, 'ms')} / W {metric(write_latency, 'ms')}", style="#91a7b8"),
            )
            model = node.model or node.vendor or "model not reported"
            transport = node.transport.upper() if node.transport else "transport unknown"
            title = f"{node.name}  ·  {model[:36]}  ·  {transport}"
            return panel(
                title,
                Group(
                    body,
                    Text(f"{node.path or node.name}  ·  {format_bytes(node.size)}  ·  {freshness}", style="#91a7b8"),
                ),
                "#285276",
            )

        ordered_devices = sorted(
            disk_data,
            key=lambda item: (
                item["summary"].get("read_bytes_per_second") is None
                and item["summary"].get("write_bytes_per_second") is None,
                -((item["summary"].get("read_bytes_per_second") or 0)
                  + (item["summary"].get("write_bytes_per_second") or 0)),
                item["node"].name.casefold(),
            ),
        )
        device_panels = [device_panel(item) for item in ordered_devices]
        if not device_panels:
            device_panels = [
                panel(
                    "NO DISK-CLASS DEVICES",
                    Text("No Linux block devices with type 'disk' are currently present in the inventory.", style="#d8cfad"),
                    "#8b7d57",
                )
            ]

        filesystems = self._analytics_unique_mounted_filesystems()
        valid_filesystems = []
        for node in filesystems:
            total = node.filesystem_size
            used = node.filesystem_used
            available = node.filesystem_available
            if self._analytics_filesystem_capacity_valid(node):
                valid_filesystems.append((node, total, used, available))
        total_capacity = sum(row[1] for row in valid_filesystems)
        total_used = sum(row[2] for row in valid_filesystems)
        total_available = sum(row[3] for row in valid_filesystems)
        reserved = total_capacity - total_used - total_available
        capacity = metric_table()
        valid_identity_ids = {node.id for node, *_ in valid_filesystems}
        unavailable_filesystems = [
            node for node in filesystems if node.id not in valid_identity_ids
        ]
        capacity.add_row(
            Text("Unique mounted filesystems", style="#a9bfd1"),
            Text(f"{len(filesystems)} identities  ·  {len(valid_filesystems)} with valid capacity", style="#e6f1ff"),
        )
        capacity.add_row(
            Text("Unavailable observations", style="#a9bfd1"),
            Text(str(len(unavailable_filesystems)), style="#d8cfad" if unavailable_filesystems else "#9cd6ad"),
        )
        capacity.add_row(Text("Combined filesystem capacity", style="#a9bfd1"), Text(format_bytes(total_capacity) if valid_filesystems else "—", style="#e6f1ff"))
        capacity.add_row(Text("Used", style="#86b9ff"), Text(format_bytes(total_used) if valid_filesystems else "—", style="#86b9ff"))
        capacity.add_row(Text("Available to users", style="#9cd6ad"), Text(format_bytes(total_available) if valid_filesystems else "—", style="#9cd6ad"))
        capacity.add_row(Text("Reserved / unavailable", style="#91a7b8"), Text(format_bytes(reserved) if valid_filesystems else "—", style="#91a7b8"))
        if valid_filesystems and total_capacity > 0:
            bar = Text()
            bar_width = 28
            used_width = round(total_used / total_capacity * bar_width)
            available_width = round(total_available / total_capacity * bar_width)
            reserved_width = max(0, bar_width - used_width - available_width)
            used_glyph, free_glyph, reserved_glyph = (
                ("#", "-", ".") if ascii_mode else ("█", "░", "·")
            )
            bar.append(used_glyph * used_width, style="#64a6f7")
            bar.append(free_glyph * available_width, style="#9cd6ad")
            bar.append(reserved_glyph * reserved_width, style="#718b9f")
            capacity.add_row(bar, Text(f"{total_used / total_capacity * 100:.1f}% used", style="#e6f1ff"))

        filesystem_table = Table.grid(padding=(0, 1), expand=True)
        filesystem_table.add_column(ratio=1)
        filesystem_table.add_column(justify="right")
        for node, total, used, available in sorted(
            valid_filesystems, key=lambda row: row[2] / row[1], reverse=True
        )[:8]:
            target = min(node.mount_points, key=lambda path: (path.count("/"), path))
            percent = used / total * 100
            filesystem_table.add_row(
                Text(target[:34], style="#a9bfd1"),
                Text(f"{percent:.1f}%  ·  {format_bytes(used)} / {format_bytes(total)}", style="#e6f1ff"),
            )
        if not valid_filesystems:
            filesystem_table.add_row(
                Text("Capacity data", style="#a9bfd1"),
                Text("No mounted filesystem has complete, coherent capacity figures.", style="#d8cfad"),
            )
        for node in unavailable_filesystems[:4]:
            target = (
                min(node.mount_points, key=lambda path: (path.count("/"), path))
                if node.mount_points else node.name
            )
            reason = node.capacity_issue or "No complete, coherent capacity observation."
            filesystem_table.add_row(
                Text(target[:34], style="#a9bfd1"),
                Text(f"Unavailable · {reason[:88]}", style="#d8cfad"),
            )
        if len(unavailable_filesystems) > 4:
            filesystem_table.add_row(
                Text("Additional unavailable", style="#a9bfd1"),
                Text(f"{len(unavailable_filesystems) - 4} more identities", style="#d8cfad"),
            )

        reference_note = Text(
            "No universal drive score: throughput is summed across disk-class nodes; "
            "device response and performance references remain device-specific. "
            "Partitions and mapper layers are excluded from disk totals to avoid parent/child double-counting. "
            "IOPS means completed operations per second; busy is the percentage of elapsed time with I/O in progress; "
            "queue depth is the average number of outstanding requests; latency is milliseconds per completed operation. "
            "Traffic share uses measured read + write throughput only where both counters are available.",
            style="#a9bfd1",
        )
        capacity_note = Text(
            "Capacity totals deduplicate mounted filesystem identities (UUID, falling back to source path). "
            "These are filesystem totals, not raw physical-media capacity.",
            style="#91a7b8",
        )
        return Group(
            panel("SYSTEM I/O  ·  SUM OF DISK-CLASS DEVICES", io_overview, "#285276"),
            panel(f"AGGREGATE TREND  ·  {window_label}", trend, "#42627d"),
            Text("PER-DEVICE THROUGHPUT  ·  MiB/s  ·  SHARED ABSOLUTE BAR SCALE", style="bold #9eb7ca"),
            *device_panels,
            panel("FILESYSTEM FOOTPRINT  ·  UNIQUE MOUNTED IDENTITIES", Group(capacity, filesystem_table, capacity_note), "#285276"),
            panel("INTERPRETATION", reference_note, "#46613f"),
        )

    def _analytics_rate_trace(self, identity, counter, window_seconds):
        rates = [value for _, value in self._analytics.rate_series(
            identity, counter, window_seconds
        )]
        if not rates:
            return "warming"
        peak = max(rates)
        if peak <= 0:
            return "idle"
        if len(rates) > 60:
            last_index = len(rates) - 1
            rates = [rates[round(index * last_index / 59)] for index in range(60)]
        levels = ".:-=+*#" if terminal_uses_ascii() else "▁▂▃▄▅▆▇█"
        return "".join(
            levels[min(len(levels) - 1, int(value / peak * (len(levels) - 1)))]
            for value in rates
        )

    def _render_analytics(self, identity, window_seconds=300):
        """Build a structured, terminal-responsive analytics dashboard."""
        node = next((item for item in device_manager.storage_nodes.values()
                     if self._analytics_identity(item) == identity), None)
        panel_box = box.ASCII if terminal_uses_ascii() else box.ROUNDED

        def panel(title, body, accent="#42627d"):
            return Panel(
                body,
                title=Text(title, style=f"bold {accent}"),
                border_style=accent,
                box=panel_box,
                padding=(1, 2),
                expand=True,
            )

        def grid():
            table = Table.grid(padding=(0, 1), expand=True)
            table.add_column(ratio=1)
            table.add_column(justify="right")
            return table

        def metric_card(label, value, detail, accent):
            body = Table.grid(padding=(0, 0), expand=True)
            body.add_column()
            body.add_row(Text(label.upper(), style="bold #9eb7ca"))
            body.add_row(Text(value, style=f"bold {accent}"))
            body.add_row(Text(detail, style="#91a7b8"))
            return Panel(
                body, border_style=accent, box=panel_box,
                padding=(1, 2), expand=True,
            )

        def method_panel():
            method = Table.grid(padding=(0, 1), expand=True)
            method.add_column()
            method.add_row(Text(
                "READ-ONLY  ·  VOLATILE  ·  NO STORAGE WORKLOADS",
                style="bold #9cd6ad",
            ))
            method.add_row(Text(
                "I/O: existing Linux block counters. Capacity: statvfs metadata.",
                style="#a9bfd1",
            ))
            method.add_row(Text(
                "No directory crawl, benchmark, analytics file, cache flush or analytics-triggered SMART/NVMe query.",
                style="#a9bfd1",
            ))
            method.add_row(Text(
                "Time-to-full extrapolates qualified recent positive growth; acceleration requires at least 120 seconds.",
                style="#a9bfd1",
            ))
            return panel("HOW TO READ THIS VIEW", method, "#46613f")

        if node is None:
            return Group(
                panel(
                    "SELECTION UNAVAILABLE",
                    Text(
                        "This storage identity is no longer present in the live inventory. "
                        "Return to the topology view and select the device again.",
                        style="#f0b6ad",
                    ),
                    "#c85c54",
                ),
                method_panel(),
            )

        summary = self._analytics.summary(identity, window_seconds)
        window_label = {
            300: "5 minutes", 900: "15 minutes", 3600: "1 hour",
        }.get(window_seconds, f"{window_seconds} seconds")
        sample_count = summary.get("sample_count", 0)
        latest_timestamp = summary.get("latest_sample_timestamp")
        sample_age = (
            max(0.0, time.monotonic() - latest_timestamp)
            if latest_timestamp is not None else None
        )
        stale = sample_age is not None and sample_age > 30
        freshness = (
            "WAITING FOR FIRST SAMPLE" if sample_age is None
            else f"STALE · {sample_age:.0f}s since sample" if stale
            else f"LIVE · sampled {sample_age:.0f}s ago"
        )
        freshness_style = "#d8cfad" if stale else "#9cd6ad"
        mounts = ", ".join(sorted(node.mount_points)) if node.mount_points else "not mounted"
        if len(mounts) > 48:
            mounts = mounts[:45] + "…"
        filesystem = node.filesystem_type or "filesystem type unknown"

        hero = grid()
        hero.add_row(
            Text(f"{node.name}  ·  {node.path or 'device path unavailable'}",
                 style="bold #e6f1ff"),
            Text(freshness, style=f"bold {freshness_style}"),
        )
        hero.add_row(
            Text(f"{filesystem}  ·  {mounts}", style="#a9bfd1"),
            Text(
                f"OBSERVATION  {window_label}  ·  "
                f"{summary.get('window_sample_count', 0)} valid samples",
                style="#9eb7ca",
            ),
        )
        hero_panel = panel("SELECTED STORAGE", hero, "#285276")

        if sample_count < 2:
            warmup = Table.grid(padding=(0, 1), expand=True)
            warmup.add_column()
            if sample_count == 0:
                warmup.add_row(Text(
                    "Waiting for the first valid telemetry sample.",
                    style="bold #e6f1ff",
                ))
                warmup.add_row(Text(
                    "The view will populate as the existing passive sampler observes the device.",
                    style="#a9bfd1",
                ))
            else:
                warmup.add_row(Text(
                    "One sample received — an interval is needed before rates can be calculated.",
                    style="bold #e6f1ff",
                ))
                warmup.add_row(Text(
                    "Unknown values remain unknown; they are not presented as zero activity.",
                    style="#a9bfd1",
                ))
            warmup.add_row(Text(
                "History is held in memory only and begins afresh when Disk View restarts.",
                style="#91a7b8",
            ))
            return Group(
                hero_panel,
                panel("OBSERVATION WARMING UP", warmup, "#8b7d57"),
                method_panel(),
            )

        def rate(key):
            return format_rate(summary.get(key))

        def count_rate(key):
            value = summary.get(key)
            return "—" if value is None else f"{value:,.1f} ops/s"

        def optional_ms(key):
            value = summary.get(key)
            return "—" if value is None else f"{value:.2f} ms/op"

        read_ratio = summary.get("read_write_ratio")
        ratio_text = (
            "—" if read_ratio is None
            else f"{read_ratio * 100:.1f}% read  /  {(1 - read_ratio) * 100:.1f}% write"
        )
        busy = summary.get("device_busy_percent")
        busy_text = "—" if busy is None else f"{busy:.1f}%"
        queue_depth = summary.get("average_queue_depth")
        queue_text = "—" if queue_depth is None else f"{queue_depth:.2f}"

        total = node.filesystem_size
        used = node.filesystem_used
        available = node.filesystem_available
        capacity_percent = (
            (used / total) * 100
            if total is not None and total > 0 and used is not None
            and 0 <= used <= total else None
        )
        capacity_card_value = (
            f"{capacity_percent:.1f}%" if capacity_percent is not None else "Unknown"
        )
        capacity_detail = (
            f"{format_bytes(used)} used of {format_bytes(total)}"
            if used is not None and total is not None else "Capacity measurement unavailable"
        )
        read_card = metric_card(
            "Read throughput", rate("read_bytes_per_second"),
            f"{count_rate('read_iops')}  ·  {window_label}", "#86b9ff",
        )
        write_card = metric_card(
            "Write throughput", rate("write_bytes_per_second"),
            f"{count_rate('write_iops')}  ·  {window_label}", "#e4ad71",
        )
        capacity_card = metric_card(
            "Filesystem used", capacity_card_value,
            capacity_detail + "  ·  filesystem-wide, not device-local", "#64a6f7",
        )
        growth_card = metric_card(
            "Net filesystem growth", rate("filesystem_growth_bytes_per_second"),
            "Filesystem-wide statvfs change; not attributable to a subvolume", "#9cd6ad",
        )

        def compact_trace(values, ascii_mode=False):
            if not values:
                return "warming"
            if max(values) == min(values):
                return "flat"
            levels = ".:-=+*#" if ascii_mode else "▁▂▃▄▅▆▇█"
            if len(values) > 24:
                last_index = len(values) - 1
                values = [
                    values[round(index * last_index / 23)]
                    for index in range(24)
                ]
            low, high = min(values), max(values)
            return "".join(
                levels[min(
                    len(levels) - 1,
                    int((value - low) / (high - low) * (len(levels) - 1)),
                )]
                for value in values
            )

        ascii_mode = terminal_uses_ascii()
        read_trace = self._analytics_rate_trace(
            identity, "read_bytes", window_seconds
        )[-24:]
        write_trace = self._analytics_rate_trace(
            identity, "write_bytes", window_seconds
        )[-24:]
        activity = grid()
        activity.add_row(
            Text("Read throughput", style="#86b9ff"),
            Text(rate("read_bytes_per_second"), style="bold #86b9ff"),
        )
        activity.add_row(
            Text(read_trace, style="#86b9ff"),
            Text("recent intervals", style="#718b9f"),
        )
        activity.add_row(
            Text("Write throughput", style="#e4ad71"),
            Text(rate("write_bytes_per_second"), style="bold #e4ad71"),
        )
        activity.add_row(
            Text(write_trace, style="#e4ad71"),
            Text("recent intervals", style="#718b9f"),
        )
        activity.add_row(
            Text("Read operations", style="#a9bfd1"),
            Text(count_rate("read_iops"), style="#d5e5f3"),
        )
        activity.add_row(
            Text("Write operations", style="#a9bfd1"),
            Text(count_rate("write_iops"), style="#d5e5f3"),
        )

        response = grid()
        response.add_row(Text("Device busy", style="#a9bfd1"), Text(busy_text, style="#e6f1ff"))
        response.add_row(Text("Average queue depth", style="#a9bfd1"), Text(queue_text, style="#e6f1ff"))
        response.add_row(Text("Average read latency", style="#a9bfd1"), Text(optional_ms("average_read_latency_ms"), style="#e6f1ff"))
        response.add_row(Text("Average write latency", style="#a9bfd1"), Text(optional_ms("average_write_latency_ms"), style="#e6f1ff"))
        response.add_row(Text("Read/write byte mix", style="#a9bfd1"), Text(ratio_text, style="#e6f1ff"))
        response.add_row(
            Text("Sustained write signal", style="#a9bfd1"),
            Text(summary.get("write_activity_change") or "No sustained change detected",
                 style="#d8cfad"),
        )

        capacity = grid()
        bar_width = 24
        capacity_bar = Text()
        if (
            total is not None and total > 0 and used is not None
            and available is not None and 0 <= used <= total
            and 0 <= available <= total - used
        ):
            used_slots = min(bar_width, round((used / total) * bar_width))
            available_slots = min(
                bar_width - used_slots,
                round((available / total) * bar_width),
            )
            reserved_slots = bar_width - used_slots - available_slots
            used_glyph, free_glyph, reserved_glyph = (
                ("#", "-", ".") if ascii_mode else ("█", "░", "·")
            )
            capacity_bar.append(used_glyph * used_slots, style="#64a6f7")
            capacity_bar.append(free_glyph * available_slots, style="#9cd6ad")
            capacity_bar.append(reserved_glyph * reserved_slots, style="#718b9f")
        else:
            capacity_bar.append("Capacity allocation unavailable", style="#d8cfad")
        capacity.add_row(capacity_bar, Text(
            f"{capacity_percent:.1f}% used" if capacity_percent is not None else "Unknown",
            style="#e6f1ff",
        ))
        capacity.add_row(Text("Total capacity", style="#a9bfd1"), Text(format_bytes(total), style="#e6f1ff"))
        capacity.add_row(Text("Used", style="#a9bfd1"), Text(format_bytes(used), style="#86b9ff"))
        capacity.add_row(Text("Available to user", style="#a9bfd1"), Text(format_bytes(available), style="#9cd6ad"))
        reserved = (
            total - used - available
            if total is not None and used is not None and available is not None
            and total >= used + available else None
        )
        capacity.add_row(Text("Reserved / unavailable", style="#a9bfd1"), Text(format_bytes(reserved), style="#91a7b8"))
        capacity_series = self._analytics.series(identity, "fs_used", window_seconds)
        capacity_values = [value for _, value in capacity_series]
        capacity_trace = compact_trace(capacity_values, ascii_mode)
        capacity.add_row(Text("Used-space trace", style="#a9bfd1"), Text(capacity_trace, style="#86b9ff"))

        acceleration = summary.get("filesystem_acceleration_bytes_per_second_squared")
        acceleration_text = (
            "—" if acceleration is None
            else f"{acceleration * 3600 * 3600 / (1024 * 1024):+.3f} MiB/hour²"
        )
        seconds = summary.get("time_to_full_seconds")
        if seconds is None:
            forecast_text = "Not qualified"
            forecast_note = "Requires sufficient, continuous positive net growth."
        else:
            days, remainder = divmod(int(seconds), 86400)
            hours = remainder // 3600
            duration = f"{days}d {hours}h" if days else f"{hours}h"
            forecast_text = f"~{duration}"
            forecast_note = f"{summary.get('forecast_quality', 'unknown')} confidence; extrapolates recent growth."
        write_growth_ratio = summary.get("write_to_net_growth_ratio")
        write_growth_text = (
            "—" if write_growth_ratio is None
            else f"{write_growth_ratio:.2f}x device writes / net filesystem growth"
        )
        outlook = grid()
        outlook.add_row(Text("Growth rate", style="#a9bfd1"), Text(rate("filesystem_growth_bytes_per_second"), style="#9cd6ad"))
        outlook.add_row(Text("Growth acceleration", style="#a9bfd1"), Text(acceleration_text, style="#e6f1ff"))
        outlook.add_row(Text("Conditional time-to-full", style="#a9bfd1"), Text(forecast_text, style="bold #d8cfad"))
        outlook.add_row(Text(forecast_note, style="#718b9f"), Text(""))
        outlook.add_row(Text("Write / net-growth ratio", style="#a9bfd1"), Text(write_growth_text, style="#e6f1ff"))

        reference_table = Table.grid(padding=(0, 1), expand=True)
        reference_table.add_column(width=7)
        reference_table.add_column(ratio=1)
        for label, counter, accent in (
            ("READ", "read_bytes", "#86b9ff"),
            ("WRITE", "write_bytes", "#e4ad71"),
        ):
            reference = self._analytics_local_reference(identity, counter, window_seconds)
            if reference.get("available"):
                duration = reference["window_seconds"]
                duration_label = f"previous {duration / 60:.0f} min"
                change = self._format_reference_change(reference)
                explanation = (
                    f"Current {format_rate(reference['current'])}  ·  "
                    f"{duration_label} median {format_rate(reference['median'])}  ·  "
                    f"prior P95 {format_rate(reference['p95'])}  ·  {change}"
                )
            else:
                explanation = (
                    f"Reference warming up: {reference.get('reason', 'insufficient history')}. "
                    "Unknown is not zero."
                )
            reference_table.add_row(Text(label, style=f"bold {accent}"), Text(explanation, style="#d5e5f3"))
        reference_table.add_row(
            Text("NOTE", style="bold #a9bfd1"),
            Text(
                "The reference is this device's preceding retained history, not a hardware maximum. "
                "The 95th percentile is an observed envelope, not a performance rating.",
                style="#91a7b8",
            ),
        )

        return Group(
            hero_panel,
            Columns(
                [capacity_card, read_card, write_card, growth_card],
                equal=True, expand=True, padding=(0, 1),
            ),
            Columns(
                [
                    panel("I/O THROUGHPUT", activity, "#285276"),
                    panel("DEVICE RESPONSE", response, "#42627d"),
                ],
                equal=True, expand=True, padding=(0, 1),
            ),
            Columns(
                [
                    panel("FILESYSTEM CAPACITY", capacity, "#285276"),
                    panel("CAPACITY OUTLOOK", outlook, "#8b7d57"),
                ],
                equal=True, expand=True, padding=(0, 1),
            ),
            panel("DEVICE-LOCAL PERFORMANCE REFERENCE", reference_table, "#8b7d57"),
            method_panel(),
        )

    def action_focus_search(self):
        self.query_one("#search", Input).focus()

    def action_focus_sort(self):
        self.query_one("#sort", Select).focus()

    def action_focus_details(self):
        self.query_one("#details", DetailPanel).focus()

    def action_show_info(self):
        self.action_focus_details()

    def _selected_partition(self):
        identity = self.selected_node_id
        node = device_manager.storage_nodes.get(identity) if identity else None
        if node is None:
            return None
        for partitions in device_manager.partitions.values():
            for partition in partitions:
                if partition.node_id == identity or partition.path == node.path:
                    return partition
        return None

    def action_mount_partition(self):
        partition = self._selected_partition()
        if partition is None:
            self.notify("Select a filesystem-bearing storage node first.", severity="warning")
            return
        target = os.path.join("/mnt", partition.uuid or partition.name)
        details = (
            f"Device: {partition.path}\nFilesystem: {partition.type}\n"
            f"Proposed mount target: {target}\n\n"
            "This changes the system mount table and may require polkit/sudo authorisation. "
            "No formatting or filesystem modification will be performed."
        )
        self.push_screen(
            ConfirmOperationScreen("Confirm filesystem mount", details, "Mount"),
            lambda confirmed: self._run_storage_operation("mount", partition) if confirmed else None,
        )

    def action_umount_partition(self):
        partition = self._selected_partition()
        if partition is None:
            self.notify("Select a filesystem-bearing storage node first.", severity="warning")
            return
        targets = list(partition.mount_points) or ([partition.mount_point] if partition.mount_point else [])
        if not targets:
            self.notify("The selected filesystem is not mounted.", severity="warning")
            return
        details = (
            f"Device: {partition.path}\nMount targets to unmount:\n"
            + "\n".join(f"  • {target}" for target in targets)
            + "\n\nApplications using these filesystems may receive I/O errors. "
              "Unmount is not forced; busy targets will be reported."
        )
        self.push_screen(
            ConfirmOperationScreen("Confirm filesystem unmount", details, "Unmount"),
            lambda confirmed: self._run_storage_operation("unmount", partition) if confirmed else None,
        )

    def _run_storage_operation(self, operation, partition):
        self.notify(f"{operation.title()} requested for {partition.path}…")
        def work():
            result = (device_manager.mount_partition(partition) if operation == "mount"
                      else device_manager.umount_partition(partition))
            self.call_from_thread(self._complete_storage_operation, operation, partition.path, result)
        self.run_worker(work, name=f"storage-{operation}", group="storage-operation",
                        exclusive=True, thread=True, exit_on_error=False)

    def _complete_storage_operation(self, operation, path, result):
        success, message = result
        if success:
            self.notify(message or f"{operation.title()} completed and verified for {path}.")
        else:
            self.notify(message, title=f"{operation.title()} not verified", severity="error")
        self._update_overview()
        self._rebuild_topology(self.selected_node_id)

    def action_copy_identifier(self):
        node = device_manager.storage_nodes.get(self.selected_node_id)
        if node is None:
            self.notify("Select a storage node first.", severity="warning")
            return
        values = [f"Device: {node.path or node.name}"]
        if node.filesystem_uuid:
            values.append(f"Filesystem UUID: {node.filesystem_uuid}")
        if node.partition_uuid:
            values.append(f"PARTUUID: {node.partition_uuid}")
        if node.signature_uuid and node.signature_uuid not in {node.filesystem_uuid, node.partition_uuid}:
            values.append(f"Signature UUID: {node.signature_uuid}")
        self.copy_to_clipboard("\n".join(values))
        self.notify("Selected device identifiers copied to the terminal clipboard.")

    def action_open_mount_point(self):
        node = device_manager.storage_nodes.get(self.selected_node_id)
        if node is None or not node.mount_points:
            self.notify("Select a mounted filesystem node first.", severity="warning")
            return
        target = sorted(node.mount_points, key=lambda value: (value.count("/"), value))[0]
        def work():
            result = open_mount_point(target)
            self.call_from_thread(self._complete_open_mount_point, target, result)
        self.run_worker(work, name="open-mount-point", group="storage-convenience",
                        exclusive=True, thread=True, exit_on_error=False)

    def _complete_open_mount_point(self, target, result):
        success, message = result
        if success:
            self.notify(f"Opened mount point: {target}")
        else:
            self.notify(message, title="Open mount point", severity="error")

    def action_show_diagnostics(self):
        self.notify("Collecting recent kernel warnings and errors…")
        def work():
            content, source = collect_kernel_diagnostics()
            self.call_from_thread(self._show_diagnostics, content, source)
        self.run_worker(work, name="kernel-diagnostics", group="storage-convenience",
                        exclusive=True, thread=True, exit_on_error=False)

    def _show_diagnostics(self, content, source):
        self.push_screen(DiagnosticsScreen(f"KERNEL DIAGNOSTICS · {source}", content))

    def action_eject_device(self):
        identity = self.selected_node_id
        node = device_manager.storage_nodes.get(identity) if identity else None
        if node is None or node.node_type.lower() != "disk":
            self.notify("Select a physical disk before requesting safe eject.", severity="warning")
            return
        if node.removable is not True and (node.transport or "").casefold() != "usb":
            self.notify("Safe eject is available only for disks identified as removable or USB.",
                        severity="warning")
            return
        details = (
            f"Device: {node.path}\nModel: {node.vendor} {node.model}\n"
            f"Transport: {node.transport or 'unknown'}\n\n"
            "The device will be asked to power off. All descendant filesystems must be unmounted. "
            "This action disconnects the device from the running system."
        )
        self.push_screen(
            ConfirmOperationScreen("Confirm device power-off", details, "Power off"),
            lambda confirmed: self._run_eject(identity, node.path) if confirmed else None,
        )

    def _run_eject(self, identity, path):
        self.notify(f"Requesting safe power-off for {path}…")
        def work():
            result = device_manager.eject_device(identity)
            self.call_from_thread(self._complete_eject, path, result)
        self.run_worker(work, name="storage-eject", group="storage-operation",
                        exclusive=True, thread=True, exit_on_error=False)

    def _complete_eject(self, path, result):
        success, message = result
        if success:
            self.notify(f"Device powered off and removal verified: {path}.")
        else:
            self.notify(message, title="Device power-off not verified", severity="error")
        self._update_overview()
        self._rebuild_topology(self.selected_node_id)

    def action_check_health(self):
        identity = self.selected_node_id
        node = device_manager.storage_nodes.get(identity) if identity else None
        if node is None:
            self.notify("Select a physical disk before requesting health telemetry.", severity="warning")
            return
        if node.node_type.lower() != "disk":
            self.notify("Health telemetry is queried on physical disk nodes, not partitions or mapper layers.", severity="warning")
            return
        self._health_request_node = identity
        self.query_one("#health", Static).update(
            f"DEVICE HEALTH  ·  QUERYING {node.path}\n"
            "Optional SMART / NVMe command running in the background…"
        )
        def work():
            try:
                health = device_manager.request_health(identity).result(timeout=12)
            except Exception as error:
                self.call_from_thread(self._complete_health, identity, None, str(error))
                return
            self.call_from_thread(self._complete_health, identity, health, "")
        self.run_worker(work, name="device-health", group="device-health",
                        exclusive=True, thread=True, exit_on_error=False)

    def _complete_health(self, identity, health, error):
        if error:
            self.notify(f"Health query failed: {error}", title="Device health", severity="error")
        self._update_overview()
        self._rebuild_topology(identity)
        if identity == self.selected_node_id:
            node = device_manager.storage_nodes.get(identity)
            if node:
                self._show_health(health, node)

    def action_refresh_device_health(self):
        """Refresh optional SMART/NVMe health independently of filesystem polling."""
        if self._health_poll_in_flight:
            return
        identities = [
            node.id for node in device_manager.storage_nodes.values()
            if node.node_type.lower() == "disk"
        ]
        if not identities:
            return
        self._health_poll_in_flight = True
        previous_statuses = {identity: health.status for identity, health in device_manager.health_cache.items()}
        def work():
            results = []
            for identity in identities:
                try:
                    results.append((identity, device_manager.request_health(identity).result(timeout=12), ""))
                except Exception as error:
                    results.append((identity, None, str(error)))
            self.call_from_thread(self._complete_health_poll, results, previous_statuses)
        self.run_worker(work, name="device-health-refresh", group="device-health-refresh",
                        exclusive=True, thread=True, exit_on_error=False)

    def _complete_health_poll(self, results, previous_statuses=None):
        self._health_poll_in_flight = False
        self._last_health_refresh_at = datetime.now().astimezone().strftime("%H:%M:%S %Z")
        current_statuses = {}
        for identity, health, error in results:
            if health is not None:
                current_statuses[identity] = health.status
            elif error:
                self.notify(f"Health telemetry unavailable for {identity}: {error}",
                            title="Device health", severity="warning")
        changes = compare_health_statuses(previous_statuses or {}, current_statuses)
        if changes:
            summary = "; ".join(
                f"{identity}: {old} → {new}" for identity, old, new in changes[:4]
            )
            if len(changes) > 4:
                summary += f"; and {len(changes) - 4} more"
            severity = "warning" if any(new in {"warning", "unknown", "unavailable"}
                                        for _, _, new in changes) else "information"
            self.notify(summary, title="Device health changed", severity=severity)
        self._update_overview()
        if isinstance(self.screen, DiskVisualisationScreen):
            self._build_relationships()
            self.screen.refresh_visualisation()
        elif self.screen is self._topology_screen:
            self._rebuild_topology(self.selected_node_id)
            if self.selected_node_id in device_manager.storage_nodes:
                self._show_node_details(self.selected_node_id)

    def _io_sparkline(self, identity, direction=0):
        """Render a compact 5-minute read or write trace in 30 ten-second buckets."""
        samples = self._io_history.get(identity, [])[-300:]
        samples = [None] * (300 - len(samples)) + samples
        ascii_mode = terminal_uses_ascii()
        levels = ".:-=+*#" if ascii_mode else "▁▂▃▄▅▆▇█"
        gap_glyph = "." if ascii_mode else "·"
        bucket_values = []
        for start in range(0, 300, 10):
            bucket = samples[start:start + 10]
            values = [
                sample[direction] for sample in bucket
                if sample is not None and sample[direction] is not None
            ]
            bucket_values.append(sum(values) / len(values) if values else None)
        valid = [value for value in bucket_values if value is not None]
        if not valid:
            return "pending"
        peak = max(valid)
        if peak <= 0:
            return "idle"
        return "".join(
            levels[min(len(levels) - 1, int(value / peak * (len(levels) - 1)))] if value is not None else gap_glyph
            for value in bucket_values
        )

    def action_poll_io(self):
        if self._io_poll_in_flight:
            return
        self._io_poll_in_flight = True
        def work():
            metrics = device_manager.read_io_metrics()
            sampled_at = time.monotonic()
            self.call_from_thread(self._complete_io_sample, metrics, sampled_at)
        self.run_worker(work, name="block-io-sample", group="block-io",
                        exclusive=True, thread=True, exit_on_error=False)

    def _complete_io_sample(self, metrics, sampled_at):
        self._io_poll_in_flight = False
        counters = {identity: (values[0], values[1]) for identity, values in metrics.items()}
        elapsed = sampled_at - self._io_previous_at if self._io_previous_at is not None else 0
        self._io_rates = calculate_io_rates(self._io_previous, counters, elapsed)
        for identity, (read_rate, write_rate) in self._io_rates.items():
            history = self._io_history.setdefault(identity, [])
            history.append(
                (read_rate, write_rate)
                if read_rate is not None and write_rate is not None else None
            )
            del history[:-300]
        active = set(counters)
        nodes_by_id = device_manager.storage_nodes
        analytics_due = (
            self._analytics_sample_at is None
            or sampled_at - self._analytics_sample_at
            >= self._analytics_sample_interval_seconds
        )
        capacity_due = (
            self._analytics_capacity_sample_at is None
            or sampled_at - self._analytics_capacity_sample_at
            >= self._filesystem_refresh_interval_seconds
        )
        capacity_recorded = False
        if analytics_due:
            sample_nodes = list(nodes_by_id.items())
            # Keep the currently selected identity freshest when the global
            # history ceiling is reached on unusually large inventories.
            sample_nodes.sort(key=lambda item: item[0] == self.selected_node_id)
            for node_id, node in sample_nodes:
                values = metrics.get(node_id)
                sample_capacity = (
                    capacity_due and bool(node.mount_points)
                    and node.filesystem_size is not None and node.filesystem_size > 0
                    and node.filesystem_used is not None
                )
                self._analytics.record(
                    self._analytics_identity(node), sampled_at,
                    read_bytes=values[0] if values is not None else None,
                    write_bytes=values[1] if values is not None else None,
                    read_ops=values[2] if values is not None else None,
                    write_ops=values[3] if values is not None else None,
                    read_ms=values[4] if values is not None else None,
                    write_ms=values[5] if values is not None else None,
                    busy_ms=values[6] if values is not None else None,
                    weighted_io_ms=values[7] if values is not None else None,
                    fs_total=node.filesystem_size if sample_capacity else None,
                    fs_used=node.filesystem_used if sample_capacity else None,
                    fs_available=node.filesystem_available if sample_capacity else None,
                    io_discontinuity=values is None,
                )
                capacity_recorded = capacity_recorded or sample_capacity
            self._analytics_sample_at = sampled_at
        if capacity_recorded:
            self._analytics_capacity_sample_at = sampled_at
        self._analytics.retain(
            self._analytics_identity(node) for node in nodes_by_id.values()
        )
        self._io_previous = dict(counters)
        self._io_previous_at = sampled_at
        for identity in list(self._io_history):
            if identity not in active:
                self._io_history.pop(identity, None)
                self._io_rates.pop(identity, None)
        if isinstance(self.screen, DiskVisualisationScreen):
            self.screen.refresh_visualisation()
        elif isinstance(self.screen, (AnalyticsScreen, SystemAnalyticsScreen)) and analytics_due:
            self.screen.refresh_analytics()
        elif self.screen is self._topology_screen and self.selected_node_id:
            self._show_node_details(self.selected_node_id)

    def action_refresh_filesystem_capacity(self):
        if self._filesystem_refresh_in_flight:
            return
        self._filesystem_refresh_in_flight = True
        def work():
            updated = device_manager.refresh_filesystem_capacity()
            self.call_from_thread(self._complete_filesystem_capacity_refresh, updated)
        self.run_worker(work, name="filesystem-capacity-refresh", group="filesystem-capacity",
                        exclusive=True, thread=True, exit_on_error=False)

    def _complete_filesystem_capacity_refresh(self, updated):
        self._filesystem_refresh_in_flight = False
        self._last_filesystem_refresh_at = datetime.now().astimezone().strftime("%H:%M:%S %Z")
        if isinstance(self.screen, DiskVisualisationScreen):
            self.screen.refresh_visualisation()
        elif isinstance(self.screen, (AnalyticsScreen, SystemAnalyticsScreen)):
            self.screen.refresh_analytics()
        elif self.screen is self._topology_screen:
            self._update_overview()
            if self.selected_node_id:
                self._show_node_details(self.selected_node_id)

    def action_refresh(self):
        if (self.screen is not self._topology_screen
                and not isinstance(self.screen, DiskVisualisationScreen)):
            return
        if self._refresh_in_flight:
            return
        self._refresh_in_flight = True
        selected = self.selected_node_id
        if self.screen is self._topology_screen:
            self.screen.query_one("#overview", Static).update("REFRESHING STORAGE INVENTORY…")
        def work():
            success = device_manager.refresh()
            self.call_from_thread(self._complete_inventory_refresh, success, selected)
        self.run_worker(work, name="inventory-refresh", group="inventory",
                        exclusive=True, thread=True, exit_on_error=False)

    def _complete_inventory_refresh(self, success, selected_id):
        self._refresh_in_flight = False
        if not success:
            self._update_overview()
            if isinstance(self.screen, DiskVisualisationScreen):
                self.screen.refresh_visualisation()
            self.notify(
                f"Inventory refresh failed; retaining the last known snapshot: {device_manager.last_error}",
                title="Refresh failed", severity="error",
            )
            return
        self._last_refresh_at = datetime.now().astimezone().strftime("%H:%M:%S %Z")
        # Inventory may have been empty during initial mount; seed filesystem
        # capacity as soon as the first successful topology snapshot exists.
        self.action_refresh_filesystem_capacity()
        current_snapshot = inventory_snapshot(device_manager.storage_nodes)
        self._analytics.retain(
            self._analytics_identity(node) for node in device_manager.storage_nodes.values()
        )
        changes = compare_inventory_snapshots(self._inventory_before_refresh, current_snapshot)
        self._last_inventory_changes = changes
        if self._inventory_before_refresh and any(changes.values()):
            summary = (
                f"+{len(changes['added'])} added · -{len(changes['removed'])} removed · "
                f"{len(changes['capacity'])} capacity changed · {len(changes['mounts'])} mount changes"
            )
            self.notify(summary, title="Storage inventory changed", severity="warning"
                        if changes["removed"] else "information")
        self._update_overview()
        if isinstance(self.screen, DiskVisualisationScreen):
            self._build_relationships()
            self.screen.refresh_visualisation()
        elif isinstance(self.screen, (AnalyticsScreen, SystemAnalyticsScreen)):
            self.screen.refresh_analytics()
        elif self.screen is self._topology_screen:
            self._rebuild_topology(selected_id)

    def action_show_filesystems(self):
        """Open the filesystem-first view without changing block topology."""
        device_manager.discover_filesystem_subvolumes()
        warnings = list(device_manager.warnings)
        if (
            any(item.filesystem_type.lower() == "btrfs" for item in device_manager.filesystems)
            and device_manager.capabilities.get("btrfs_subvolume_list") is False
        ):
            warnings.append(
                "Optional unmounted Btrfs subvolume discovery is unavailable; "
                "mounted subvolumes remain visible."
            )
        self.push_screen(FilesystemScreen(
            device_manager.filesystems, device_manager.storage_nodes, self.selected_node_id,
            warnings,
        ))

    @staticmethod
    def _usage_mount_metadata(filesystem):
        metadata = {}
        by_target = {}
        for mount in filesystem.mounts:
            record = {
                "uuid": mount.uuid or filesystem.uuid,
                "filesystem_identity": mount.filesystem_identity or filesystem.identity,
                "subvolume_id": mount.subvolume_id,
            }
            by_target.setdefault(mount.target, []).append(record)
            if mount.mount_id is not None:
                metadata[f"mount_id:{mount.mount_id}"] = record
        for target, records in by_target.items():
            if records and all(record == records[0] for record in records[1:]):
                metadata[target] = records[0]
        return metadata

    def action_usage_analysis(self):
        """Open a read-only scan for the selected filesystem or choose its mount root."""
        node = device_manager.storage_nodes.get(self.selected_node_id)
        if node is None:
            self.notify(
                "Select a mounted filesystem-bearing storage node before opening usage analysis.",
                title="Filesystem usage", severity="warning",
            )
            return
        filesystems = [
            item for item in device_manager.filesystems
            if node.id in item.member_node_ids
            or (node.filesystem_uuid and item.uuid.casefold() == node.filesystem_uuid.casefold())
        ]
        mounts = []
        metadata = {}
        for filesystem in filesystems:
            metadata.update(self._usage_mount_metadata(filesystem))
            mounts.extend(filesystem.mounts)
        targets = list(dict.fromkeys(mount.target for mount in mounts))
        if not targets:
            targets = list(dict.fromkeys(node.mount_points))
        if not targets:
            self.notify("No mounted root is available for the selected filesystem.",
                        title="Filesystem usage", severity="warning")
            return
        stacked_targets = {
            target for target in targets
            if sum(
                1 for filesystem in device_manager.filesystems
                for mount in filesystem.mounts if mount.target == target
            ) > 1
        }
        if len(mounts) > 1 or len(targets) > 1 or stacked_targets:
            self.notify(
                "This filesystem has multiple mount instances or roots. Choose the intended mount/subvolume in the filesystem navigator.",
                title="Filesystem usage", severity="information",
            )
            self.action_show_filesystems()
            return
        mount_path = mounts[0].target if mounts else targets[0]
        if not os.path.isdir(mount_path):
            self.notify(
                f"Mount target is no longer accessible: {mount_path}",
                title="Filesystem usage", severity="error",
            )
            return
        if (
            filesystem is not None
            and filesystem.filesystem_type.lower() == "btrfs"
            and not filesystem.uuid
        ):
            self.notify(
                "Canonical Btrfs filesystem UUID is unavailable. Nested subvolume mounts will remain scan boundaries.",
                title="Filesystem identity", severity="warning",
            )
        selected_mount_id = mounts[0].mount_id if len(mounts) == 1 else None
        self.push_screen(UsageScreen(mount_path, metadata, selected_mount_id))

    def action_quit(self):
        self.exit()


def main():
    DiskTuiApp().run()


if __name__ == "__main__":
    main()
