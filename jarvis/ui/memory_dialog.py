"""Memory, Notes, Frequent Apps & Reminders Manager dialog."""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from jarvis.ui.theme import PALETTE


class MemoryDialog(QDialog):
    """View, add, edit, and delete local SQLite memories, reminders, and frequent apps."""

    def __init__(
        self,
        memories: list[dict[str, Any]],
        reminders: list[dict[str, Any]],
        frequent_apps: list[dict[str, Any]],
        on_save_memory: Callable[[str, str, str], None],
        on_delete_memory: Callable[[str], None],
        on_add_reminder: Callable[[str, str], None],
        on_delete_reminder: Callable[[int], None],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("JARVIS 3.0 — Memory & Reminders")
        self.setMinimumSize(620, 480)
        self._on_save_memory = on_save_memory
        self._on_delete_memory = on_delete_memory
        self._on_add_reminder = on_add_reminder
        self._on_delete_reminder = on_delete_reminder

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        hdr = QLabel("PERSONAL MEMORY, REMINDERS & ROUTINES")
        hdr.setStyleSheet(f"color:{PALETTE['cyan']}; font-size:15px; font-weight:700; letter-spacing:2px;")
        layout.addWidget(hdr)

        tabs = QTabWidget()

        # --- Tab 1: Memories & Notes ---
        mem_tab = QWidget()
        ml = QVBoxLayout(mem_tab)
        self.mem_list = QListWidget()
        self._populate_memories(memories)
        ml.addWidget(self.mem_list, stretch=1)

        add_row = QHBoxLayout()
        self.mem_key = QLineEdit()
        self.mem_key.setPlaceholderText("Key (e.g., naam, city, note_1)")
        self.mem_val = QLineEdit()
        self.mem_val.setPlaceholderText("Value (e.g., Rahul, Delhi)")
        btn_add_mem = QPushButton("Save / Update")
        btn_add_mem.setObjectName("PrimaryBtn")
        btn_add_mem.clicked.connect(self._save_memory)
        btn_del_mem = QPushButton("Delete Selected")
        btn_del_mem.clicked.connect(self._delete_memory)
        add_row.addWidget(self.mem_key, stretch=1)
        add_row.addWidget(self.mem_val, stretch=2)
        add_row.addWidget(btn_add_mem)
        add_row.addWidget(btn_del_mem)
        ml.addLayout(add_row)
        self.mem_list.itemClicked.connect(self._fill_mem_inputs)
        tabs.addTab(mem_tab, "Memories & Notes")

        # --- Tab 2: Reminders ---
        rem_tab = QWidget()
        rl = QVBoxLayout(rem_tab)
        self.rem_list = QListWidget()
        self._populate_reminders(reminders)
        rl.addWidget(self.rem_list, stretch=1)

        rrow = QHBoxLayout()
        self.rem_text = QLineEdit()
        self.rem_text.setPlaceholderText("Reminder text (e.g., Interview prep)")
        self.rem_when = QLineEdit()
        self.rem_when.setPlaceholderText("When (e.g., kal subah 8 baje / in 10 minutes)")
        btn_add_rem = QPushButton("Add Reminder")
        btn_add_rem.setObjectName("PrimaryBtn")
        btn_add_rem.clicked.connect(self._add_reminder)
        btn_del_rem = QPushButton("Delete")
        btn_del_rem.clicked.connect(self._delete_reminder)
        rrow.addWidget(self.rem_text, stretch=2)
        rrow.addWidget(self.rem_when, stretch=2)
        rrow.addWidget(btn_add_rem)
        rrow.addWidget(btn_del_rem)
        rl.addLayout(rrow)
        tabs.addTab(rem_tab, "Reminders")

        # --- Tab 3: Frequent Apps ---
        app_tab = QWidget()
        al = QVBoxLayout(app_tab)
        app_list = QListWidget()
        if not frequent_apps:
            app_list.addItem("No app usage recorded yet — ask JARVIS to open Chrome or VS Code!")
        for a in frequent_apps:
            app_list.addItem(f"{a['app_name'].title()}  —  launched {a['launch_count']} time(s)")
        al.addWidget(app_list)
        tabs.addTab(app_tab, "Frequent Apps")

        layout.addWidget(tabs, stretch=1)

        close_row = QHBoxLayout()
        close_row.addStretch()
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        close_row.addWidget(btn_close)
        layout.addLayout(close_row)

    def _populate_memories(self, memories: list[dict[str, Any]]) -> None:
        self.mem_list.clear()
        for m in memories:
            it = QListWidgetItem(f"[{m.get('category', 'general').upper()}]  {m['key']}  =  {m['value']}")
            it.setData(256, m)
            self.mem_list.addItem(it)

    def _populate_reminders(self, reminders: list[dict[str, Any]]) -> None:
        self.rem_list.clear()
        for r in reminders:
            status = "✓" if r.get("done") else "⏰"
            it = QListWidgetItem(f"{status}  #{r['id']}  [{r['due_str']}]  {r['text']}")
            it.setData(256, r["id"])
            self.rem_list.addItem(it)

    def _fill_mem_inputs(self, item: QListWidgetItem) -> None:
        data = item.data(256)
        if isinstance(data, dict):
            self.mem_key.setText(str(data.get("key", "")))
            self.mem_val.setText(str(data.get("value", "")))

    def _save_memory(self) -> None:
        k = self.mem_key.text().strip()
        v = self.mem_val.text().strip()
        if not k or not v:
            return
        self._on_save_memory(k, v, "user_fact")
        it = QListWidgetItem(f"[USER_FACT]  {k.lower()}  =  {v}")
        it.setData(256, {"key": k.lower(), "value": v, "category": "user_fact"})
        self.mem_list.insertItem(0, it)
        self.mem_key.clear()
        self.mem_val.clear()

    def _delete_memory(self) -> None:
        cur = self.mem_list.currentItem()
        if not cur:
            return
        data = cur.data(256)
        if isinstance(data, dict) and data.get("key"):
            self._on_delete_memory(str(data["key"]))
            self.mem_list.takeItem(self.mem_list.row(cur))

    def _add_reminder(self) -> None:
        txt = self.rem_text.text().strip()
        when = self.rem_when.text().strip()
        if not txt:
            return
        self._on_add_reminder(txt, when)
        self.rem_list.insertItem(0, QListWidgetItem(f"⏰  [{when or 'in 1 hr'}]  {txt}"))
        self.rem_text.clear()
        self.rem_when.clear()

    def _delete_reminder(self) -> None:
        cur = self.rem_list.currentItem()
        if not cur:
            return
        rid = cur.data(256)
        if rid is not None:
            self._on_delete_reminder(int(rid))
            self.rem_list.takeItem(self.rem_list.row(cur))
