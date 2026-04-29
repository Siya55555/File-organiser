import hashlib
import json
import shutil
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

DEFAULT_FILE_CATEGORIES = {
    "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".svg"],
    "Documents": [".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".xls", ".xlsx", ".ppt", ".pptx"],
    "Audio": [".mp3", ".wav", ".aac", ".flac", ".ogg", ".m4a"],
    "Video": [".mp4", ".mov", ".avi", ".mkv", ".wmv", ".flv", ".webm"],
    "Archives": [".zip", ".rar", ".tar", ".gz", ".7z", ".bz2"],
    "Scripts": [".py", ".js", ".ts", ".sh", ".bat", ".ps1", ".rb", ".php", ".java", ".cs"],
    "Code": [".html", ".css", ".json", ".yaml", ".yml", ".xml", ".md"],
}

CATEGORY_RULES_PATH = Path.home() / ".smart_file_organizer_categories.json"
PRESETS_FILE_PATH = Path.home() / ".smart_file_organizer_presets.json"
HISTORY_FILE_NAME = ".smart_file_organizer_history.json"
RECYCLE_FOLDER_NAME = ".smart_file_organizer_recycle"
RECYCLE_MANIFEST_NAME = ".smart_file_organizer_recycle_manifest.json"
OLD_FILE_DEFAULT_DAYS = 365

class SmartFileOrganizer(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Smart File Organizer")
        self.geometry("980x720")
        self.minsize(840, 620)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        self.selected_folder = tk.StringVar()
        self.organize_mode = tk.StringVar(value="category")
        self.use_recursive = tk.BooleanVar(value=False)
        self.watch_mode = tk.BooleanVar(value=False)
        self.watch_interval = tk.IntVar(value=5)
        self.schedule_interval = tk.StringVar(value="15")
        self.schedule_active = False
        self.schedule_job_id = None
        self.watch_job_id = None
        self._last_watch_snapshot = {}
        self.log_messages = []
        self.category_rules = {}
        self.presets = {}
        self.history_data = None
        self.preview_plan = {}
        self.search_text = tk.StringVar()
        self.selected_preset = tk.StringVar()
        self.use_recycle = tk.BooleanVar(value=True)
        self.old_file_days = tk.IntVar(value=OLD_FILE_DEFAULT_DAYS)
        self.duplicate_groups = []
        self.empty_folders = []
        self.old_files = []
        self.recycle_manifest = {}
        self._sort_column = None
        self._sort_reverse = False

        self._load_category_rules()
        self._load_presets()
        self._load_recycle_manifest()
        self._load_presets()
        self._build_ui()

    def _build_ui(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass

        top_frame = ttk.Frame(self, padding=12)
        top_frame.grid(row=0, column=0, sticky=tk.EW)
        top_frame.columnconfigure(1, weight=1)

        ttk.Label(top_frame, text="Select folder:").grid(row=0, column=0, sticky=tk.W)
        folder_entry = ttk.Entry(top_frame, textvariable=self.selected_folder)
        folder_entry.grid(row=0, column=1, sticky=tk.EW, padx=(8, 8))
        ttk.Button(top_frame, text="Browse...", command=self._browse_folder).grid(row=0, column=2)

        options_frame = ttk.LabelFrame(top_frame, text="Organize options", padding=12)
        options_frame.grid(row=1, column=0, columnspan=3, sticky=tk.EW, pady=(12, 0))
        options_frame.columnconfigure(1, weight=1)

        ttk.Label(options_frame, text="Organize by:").grid(row=0, column=0, sticky=tk.W)
        radiobuttons = [
            ("Category", "category"),
            ("Extension", "extension"),
            ("Date (year-month)", "date"),
        ]
        for idx, (label, value) in enumerate(radiobuttons):
            ttk.Radiobutton(options_frame, text=label, variable=self.organize_mode, value=value).grid(row=0, column=1 + idx, sticky=tk.W, padx=(6, 0))

        ttk.Checkbutton(options_frame, text="Include subfolders", variable=self.use_recursive).grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=(8, 0))
        ttk.Button(options_frame, text="Edit categories...", command=self._edit_category_rules).grid(row=1, column=3, sticky=tk.E)

        action_frame = ttk.Frame(self, padding=(12, 6, 12, 0))
        action_frame.grid(row=1, column=0, sticky=tk.EW)
        action_frame.columnconfigure(0, weight=1)

        ttk.Button(action_frame, text="Preview", command=self._preview).grid(row=0, column=0, sticky=tk.W)
        ttk.Button(action_frame, text="Organize Now", command=self._organize_now).grid(row=0, column=1, sticky=tk.W, padx=(8, 0))
        self.undo_button = ttk.Button(action_frame, text="Undo Last", command=self._undo_last)
        self.undo_button.grid(row=0, column=2, sticky=tk.W, padx=(8, 0))
        ttk.Button(action_frame, text="Export Log", command=self._export_log).grid(row=0, column=3, sticky=tk.W, padx=(8, 0))

        automation_frame = ttk.LabelFrame(self, text="Automation", padding=12)
        automation_frame.grid(row=2, column=0, sticky=tk.EW, pady=(8, 0), padx=12)
        automation_frame.columnconfigure(1, weight=1)
        automation_frame.columnconfigure(3, weight=0)
        automation_frame.columnconfigure(5, weight=1)

        ttk.Checkbutton(automation_frame, text="Watch for new files", variable=self.watch_mode, command=self._toggle_watch_mode).grid(row=0, column=0, columnspan=2, sticky=tk.W)
        ttk.Label(automation_frame, text="Poll every:").grid(row=0, column=2, sticky=tk.E)
        ttk.Spinbox(automation_frame, from_=2, to=60, textvariable=self.watch_interval, width=4).grid(row=0, column=3, sticky=tk.W, padx=(4, 0))
        ttk.Label(automation_frame, text="sec").grid(row=0, column=4, sticky=tk.W, padx=(4, 0))
        self.automation_status_label = ttk.Label(automation_frame, text="Watch: off | Scheduler: stopped", foreground="#333333")
        self.automation_status_label.grid(row=0, column=5, sticky=tk.E, padx=(12, 0))

        ttk.Label(automation_frame, text="Schedule every:").grid(row=1, column=0, sticky=tk.W, pady=(8, 0))
        ttk.Entry(automation_frame, width=6, textvariable=self.schedule_interval).grid(row=1, column=1, sticky=tk.W, padx=(8, 0), pady=(8, 0))
        ttk.Label(automation_frame, text="minutes").grid(row=1, column=2, sticky=tk.W, pady=(8, 0))
        ttk.Button(automation_frame, text="Start schedule", command=self._toggle_scheduler).grid(row=1, column=3, sticky=tk.W, padx=(8, 0), pady=(8, 0))
        ttk.Button(automation_frame, text="Stop schedule", command=self._stop_scheduler).grid(row=1, column=4, sticky=tk.W, padx=(8, 0), pady=(8, 0))

        preset_frame = ttk.Frame(automation_frame)
        preset_frame.grid(row=2, column=0, columnspan=6, sticky=tk.EW, pady=(8, 0))
        preset_frame.columnconfigure(1, weight=1)
        ttk.Label(preset_frame, text="Preset:").grid(row=0, column=0, sticky=tk.W)
        self.preset_combobox = ttk.Combobox(preset_frame, textvariable=self.selected_preset, values=list(self.presets.keys()), state="readonly")
        self.preset_combobox.grid(row=0, column=1, sticky=tk.EW, padx=(8, 8))
        ttk.Button(preset_frame, text="Load", command=self._load_preset).grid(row=0, column=2, sticky=tk.W)
        ttk.Button(preset_frame, text="Save", command=self._save_preset_dialog).grid(row=0, column=3, sticky=tk.W, padx=(8, 0))
        ttk.Button(preset_frame, text="Delete", command=self._delete_preset).grid(row=0, column=4, sticky=tk.W, padx=(8, 0))

        main_pane = ttk.Panedwindow(self, orient=tk.HORIZONTAL)
        main_pane.grid(row=3, column=0, sticky=tk.NSEW, padx=12, pady=(8, 0))

        left_panel = ttk.Frame(main_pane)
        right_panel = ttk.Frame(main_pane)
        main_pane.add(left_panel, weight=3)
        main_pane.add(right_panel, weight=2)

        preview_frame = ttk.LabelFrame(left_panel, text="Preview", padding=10)
        preview_frame.pack(fill=tk.BOTH, expand=True)

        search_frame = ttk.Frame(preview_frame)
        search_frame.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(search_frame, text="Search:").pack(side=tk.LEFT)
        ttk.Entry(search_frame, textvariable=self.search_text).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 8))
        ttk.Button(search_frame, text="Refresh", command=self._update_preview_view).pack(side=tk.LEFT)

        self.preview_summary_label = ttk.Label(preview_frame, text="Preview: 0 items", anchor=tk.W)
        self.preview_summary_label.pack(fill=tk.X, pady=(0, 8))

        columns = ("file", "destination", "category")
        self.preview_tree = ttk.Treeview(preview_frame, columns=columns, show="headings", selectmode="browse")
        self.preview_tree.heading("file", text="File", command=lambda c="file": self._sort_preview_column(c))
        self.preview_tree.heading("destination", text="Destination", command=lambda c="destination": self._sort_preview_column(c))
        self.preview_tree.heading("category", text="Category", command=lambda c="category": self._sort_preview_column(c))
        self.preview_tree.column("file", width=300, minwidth=120, anchor=tk.W, stretch=True)
        self.preview_tree.column("destination", width=300, minwidth=180, anchor=tk.W, stretch=True)
        self.preview_tree.column("category", width=120, minwidth=100, anchor=tk.W, stretch=True)
        self.preview_tree.pack(fill=tk.BOTH, expand=True, side=tk.LEFT)

        preview_scroll = ttk.Scrollbar(preview_frame, orient=tk.VERTICAL, command=self.preview_tree.yview)
        preview_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.preview_tree.configure(yscrollcommand=preview_scroll.set)

        stats_frame = ttk.LabelFrame(right_panel, text="Statistics", padding=10)
        stats_frame.pack(fill=tk.BOTH, expand=False, pady=(0, 8))
        self.stats_text = tk.Text(stats_frame, height=10, wrap=tk.WORD, state=tk.DISABLED)
        self.stats_text.pack(fill=tk.BOTH, expand=True)

        maintenance_frame = ttk.LabelFrame(right_panel, text="Maintenance", padding=10)
        maintenance_frame.pack(fill=tk.BOTH, expand=False, pady=(0, 8))

        maintenance_buttons = ttk.Frame(maintenance_frame)
        maintenance_buttons.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(maintenance_buttons, text="Scan Duplicates", command=self._scan_duplicates).pack(side=tk.LEFT)
        ttk.Button(maintenance_buttons, text="Recycle Duplicates", command=self._recycle_duplicate_copies).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(maintenance_buttons, text="Cleanup Empty Folders", command=self._find_empty_folders).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(maintenance_buttons, text="Flag Old Files", command=self._find_old_files).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(maintenance_buttons, text="Archive Old Files", command=self._archive_old_files).pack(side=tk.LEFT, padx=(8, 0))

        recycle_frame = ttk.Frame(maintenance_frame)
        recycle_frame.pack(fill=tk.X, pady=(0, 8))
        ttk.Checkbutton(recycle_frame, text="Use recycle bin", variable=self.use_recycle).pack(side=tk.LEFT)
        ttk.Button(recycle_frame, text="Open Recycle Bin", command=self._open_recycle_bin).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Label(recycle_frame, text="Old files older than:").pack(side=tk.LEFT, padx=(16, 0))
        ttk.Entry(recycle_frame, width=6, textvariable=self.old_file_days).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Label(recycle_frame, text="days").pack(side=tk.LEFT, padx=(4, 0))

        self.maintenance_text = tk.Text(maintenance_frame, height=10, wrap=tk.WORD, state=tk.DISABLED)
        self.maintenance_text.pack(fill=tk.BOTH, expand=True)

        log_frame = ttk.LabelFrame(right_panel, text="Log", padding=10)
        log_frame.pack(fill=tk.BOTH, expand=True)
        self.log_text = tk.Text(log_frame, wrap=tk.WORD, state=tk.DISABLED)
        self.log_text.pack(fill=tk.BOTH, expand=True, side=tk.LEFT)
        log_scroll = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.config(yscrollcommand=log_scroll.set)

        self.progress_bar = ttk.Progressbar(self, mode="determinate", maximum=100)
        self.progress_bar.grid(row=4, column=0, sticky=tk.EW, padx=12, pady=(8, 0))
        self.status_bar = ttk.Label(self, text="Ready", relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.grid(row=5, column=0, sticky=tk.EW, padx=0, pady=(6, 0))

        self._update_action_state()
        self._populate_preset_combobox()
        self._update_automation_status()

    def _set_progress(self, value):
        self.progress_bar["value"] = value
        self.update_idletasks()

    def _append_maintenance(self, message):
        self.maintenance_text.config(state=tk.NORMAL)
        self.maintenance_text.insert(tk.END, f"{message}\n")
        self.maintenance_text.see(tk.END)
        self.maintenance_text.config(state=tk.DISABLED)

    def _reset_maintenance(self):
        self.maintenance_text.config(state=tk.NORMAL)
        self.maintenance_text.delete("1.0", tk.END)
        self.maintenance_text.config(state=tk.DISABLED)

    def _get_scan_files(self):
        folder = self.selected_folder.get().strip()
        root = Path(folder)
        if not folder or not root.exists():
            return []
        files = []
        for path in root.rglob("*") if self.use_recursive.get() else root.iterdir():
            if not path.is_file():
                continue
            if path.name == HISTORY_FILE_NAME or path.name == RECYCLE_MANIFEST_NAME:
                continue
            if RECYCLE_FOLDER_NAME in path.parts:
                continue
            files.append(path)
        return files

    def _file_hash(self, path):
        digest = hashlib.sha256()
        try:
            with open(path, "rb") as file:
                for chunk in iter(lambda: file.read(8192), b""):
                    digest.update(chunk)
        except OSError:
            return None
        return digest.hexdigest()

    def _scan_duplicates(self):
        self._reset_maintenance()
        files = self._get_scan_files()
        if not files:
            self._append_maintenance("No files found for duplicate scanning.")
            return
        size_map = {}
        for path in files:
            size_map.setdefault(path.stat().st_size, []).append(path)
        duplicates = []
        for same_size_files in size_map.values():
            if len(same_size_files) < 2:
                continue
            hash_map = {}
            for path in same_size_files:
                file_hash = self._file_hash(path)
                if not file_hash:
                    continue
                hash_map.setdefault(file_hash, []).append(path)
            for group in hash_map.values():
                if len(group) > 1:
                    duplicates.append(sorted(group, key=str))
        self.duplicate_groups = duplicates
        if not duplicates:
            self._append_maintenance("No duplicate files found.")
            self._append_log("Duplicate scan complete: no duplicates found.")
            return
        self._append_maintenance(f"Found {len(duplicates)} duplicate group(s):")
        for index, group in enumerate(duplicates, start=1):
            self._append_maintenance(f"Group {index}:")
            for file_path in group:
                self._append_maintenance(f"  {file_path.relative_to(self.selected_folder.get())}")
        self._append_maintenance("\nUse 'Recycle Duplicates' to move duplicate copies to the recycle bin.")
        self._append_log(f"Duplicate scan complete: {len(duplicates)} duplicate groups found.")

    def _recycle_duplicate_copies(self):
        folder = self.selected_folder.get().strip()
        if not folder:
            messagebox.showwarning("No folder selected", "Please select a folder first.")
            return
        if not self.duplicate_groups:
            messagebox.showinfo("Recycle Duplicates", "Please scan for duplicates first.")
            return
        if not messagebox.askyesno("Recycle duplicates", "Move duplicate copies to the recycle bin?"):
            return
        root = Path(folder)
        moved = 0
        for group in self.duplicate_groups:
            keeper = group[0]
            for duplicate_path in group[1:]:
                if duplicate_path.exists():
                    self._move_to_recycle(duplicate_path, root, duplicate_path.relative_to(root))
                    moved += 1
        self._save_recycle_manifest(root)
        self._append_maintenance(f"Moved {moved} duplicate copies to recycle bin.")
        self._append_log(f"Moved {moved} duplicate copies to recycle bin.")
        self.duplicate_groups = []

    def _find_empty_folders(self):
        self._reset_maintenance()
        folder = self.selected_folder.get().strip()
        if not folder:
            self._append_maintenance("Please select a folder first.")
            return
        root = Path(folder)
        empty_dirs = []
        for path in sorted(root.rglob("*"), key=lambda p: str(p), reverse=True):
            if not path.is_dir():
                continue
            if RECYCLE_FOLDER_NAME in path.parts:
                continue
            try:
                if not any(path.iterdir()):
                    empty_dirs.append(path)
            except OSError:
                pass
        self.empty_folders = empty_dirs
        if not empty_dirs:
            self._append_maintenance("No empty folders found.")
            self._append_log("Empty folder scan complete: none found.")
            return
        self._append_maintenance(f"Found {len(empty_dirs)} empty folder(s):")
        for empty in empty_dirs:
            self._append_maintenance(f"  {empty.relative_to(root)}")
        if messagebox.askyesno("Remove empty folders", "Remove all empty folders found?"):
            removed = 0
            for empty in empty_dirs:
                try:
                    empty.rmdir()
                    removed += 1
                except OSError as exc:
                    self._append_maintenance(f"Failed to remove {empty}: {exc}")
            self._append_maintenance(f"Removed {removed} empty folder(s).")
            self._append_log(f"Removed {removed} empty folders.")
        else:
            self._append_maintenance("Empty folder cleanup canceled.")

    def _find_old_files(self):
        self._reset_maintenance()
        folder = self.selected_folder.get().strip()
        if not folder:
            self._append_maintenance("Please select a folder first.")
            return
        root = Path(folder)
        threshold_days = max(1, self.old_file_days.get())
        cutoff = datetime.now().timestamp() - threshold_days * 86400
        old_files = []
        for path in self._get_scan_files():
            try:
                if path.stat().st_mtime < cutoff:
                    old_files.append(path)
            except OSError:
                pass
        self.old_files = old_files
        if not old_files:
            self._append_maintenance(f"No files older than {threshold_days} days found.")
            self._append_log(f"Old-file scan complete: none older than {threshold_days} days.")
            return
        self._append_maintenance(f"Found {len(old_files)} old file(s) older than {threshold_days} days:")
        for old in old_files[:50]:
            self._append_maintenance(f"  {old.relative_to(root)}")
        if len(old_files) > 50:
            self._append_maintenance(f"  ...and {len(old_files) - 50} more")
        self._append_maintenance("\nUse 'Archive Old Files' to move these files into an archive folder.")
        self._append_log(f"Old-file scan complete: {len(old_files)} files found.")

    def _archive_old_files(self):
        folder = self.selected_folder.get().strip()
        if not folder:
            messagebox.showwarning("No folder selected", "Please select a folder first.")
            return
        root = Path(folder)
        if not self.old_files:
            self._find_old_files()
            if not self.old_files:
                return
        if not messagebox.askyesno("Archive old files", f"Move {len(self.old_files)} old files to archive?"):
            return
        archive_root = root / "Archive" / datetime.now().strftime("%Y-%m-%d")
        moved = 0
        for old_file in self.old_files:
            if not old_file.exists():
                continue
            try:
                if self.use_recycle.get():
                    self._move_to_recycle(old_file, root, old_file.relative_to(root))
                else:
                    dest = archive_root / old_file.name
                    dest = self._make_unique_destination(dest) if dest.exists() else dest
                    self._make_folder(dest.parent)
                    shutil.move(str(old_file), str(dest))
                moved += 1
            except Exception as exc:
                self._append_maintenance(f"Failed to archive {old_file}: {exc}")
        if self.use_recycle.get():
            self._save_recycle_manifest(root)
        self._append_maintenance(f"Archived {moved} old file(s).")
        self._append_log(f"Archived {moved} old file(s).")
        self.old_files = []

    def _open_recycle_bin(self):
        folder = self.selected_folder.get().strip()
        if not folder:
            messagebox.showwarning("No folder selected", "Please select a folder first.")
            return
        root = Path(folder)
        recycle_root = self._recycle_root(folder)
        if not recycle_root or not recycle_root.exists():
            messagebox.showinfo("Recycle Bin", "Recycle bin is empty.")
            return
        self._load_recycle_manifest()
        window = tk.Toplevel(self)
        window.title("Recycle Bin")
        window.geometry("760x520")

        tree = ttk.Treeview(window, columns=("recycle", "original", "timestamp"), show="headings", selectmode="browse")
        tree.heading("recycle", text="Recycled Path")
        tree.heading("original", text="Original Path")
        tree.heading("timestamp", text="Deleted At")
        tree.column("recycle", width=320, anchor=tk.W)
        tree.column("original", width=320, anchor=tk.W)
        tree.column("timestamp", width=120, anchor=tk.W)
        tree.pack(fill=tk.BOTH, expand=True, padx=12, pady=(12, 0))

        for recycle_rel, entry in sorted(self.recycle_manifest.items()):
            tree.insert("", tk.END, iid=recycle_rel, values=(recycle_rel, entry.get("original", ""), entry.get("timestamp", "")))

        button_frame = ttk.Frame(window)
        button_frame.pack(fill=tk.X, padx=12, pady=12)
        ttk.Button(button_frame, text="Restore Selected", command=lambda: self._restore_recycle_item(tree, root)).pack(side=tk.LEFT)
        ttk.Button(button_frame, text="Restore All", command=lambda: self._restore_all_recycle(root, window)).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(button_frame, text="Empty Recycle Bin", command=lambda: self._empty_recycle_bin(root, window)).pack(side=tk.LEFT, padx=(8, 0))

    def _move_to_recycle(self, file_path, root, original_relative):
        recycle_root = self._recycle_root(str(root))
        if not recycle_root:
            return
        dest_dir = recycle_root / datetime.now().strftime("%Y-%m-%d")
        self._make_folder(dest_dir)
        dest = dest_dir / file_path.name
        if dest.exists():
            dest = self._make_unique_destination(dest)
        shutil.move(str(file_path), str(dest))
        recycle_rel = str(dest.relative_to(root))
        self.recycle_manifest[recycle_rel] = {
            "original": str(original_relative),
            "timestamp": datetime.now().isoformat(),
        }

    def _restore_recycle_item(self, tree, root, window=None):
        selection = tree.selection()
        if not selection:
            messagebox.showinfo("Restore", "Select a recycled item first.")
            return
        key = selection[0]
        entry = self.recycle_manifest.get(key)
        if not entry:
            return
        source = root / key
        target = root / entry["original"]
        self._make_folder(target.parent)
        if target.exists():
            target = self._make_unique_destination(target)
        try:
            shutil.move(str(source), str(target))
            self.recycle_manifest.pop(key, None)
            self._save_recycle_manifest(root)
            tree.delete(key)
            self._append_log(f"Restored recycled item: {entry['original']}")
            if window is None:
                self._set_status(f"Restored: {target.name}")
        except Exception as exc:
            messagebox.showerror("Restore Failed", f"Failed to restore file: {exc}")

    def _restore_all_recycle(self, root, window):
        keys = list(self.recycle_manifest.keys())
        for key in keys:
            self._restore_recycle_item_stub(key, root)
        self._save_recycle_manifest(root)
        self._append_log("Restored all recycled items.")
        if window:
            window.destroy()

    def _restore_recycle_item_stub(self, key, root):
        entry = self.recycle_manifest.get(key)
        if not entry:
            return
        source = root / key
        target = root / entry["original"]
        self._make_folder(target.parent)
        if target.exists():
            target = self._make_unique_destination(target)
        try:
            shutil.move(str(source), str(target))
        except Exception:
            pass
        self.recycle_manifest.pop(key, None)

    def _empty_recycle_bin(self, root, window):
        if not messagebox.askyesno("Empty Recycle Bin", "Permanently delete all files in the recycle bin?"):
            return
        recycle_root = self._recycle_root(str(root))
        if not recycle_root or not recycle_root.exists():
            messagebox.showinfo("Empty Recycle Bin", "Recycle bin is already empty.")
            return
        for path in sorted(recycle_root.rglob("*"), key=lambda p: str(p), reverse=True):
            try:
                if path.is_file():
                    path.unlink()
                elif path.is_dir():
                    path.rmdir()
            except Exception:
                pass
        self.recycle_manifest = {}
        self._save_recycle_manifest(root)
        if window is not None:
            window.destroy()
        self._append_log("Recycle bin emptied.")

    def _update_automation_status(self):
        watch_state = "on" if self.watch_mode.get() else "off"
        scheduler_state = "running" if self.schedule_active else "stopped"
        self.automation_status_label.config(text=f"Watch: {watch_state} | Scheduler: {scheduler_state}")

    def _sort_preview_column(self, column):
        column_index = {"file": 0, "destination": 1, "category": 2}[column]
        items = [(self.preview_tree.set(child, column), child) for child in self.preview_tree.get_children("")]
        reverse = self._sort_column == column and not self._sort_reverse
        sorted_items = sorted(items, key=lambda pair: pair[0].lower(), reverse=reverse)
        self._sort_column = column
        self._sort_reverse = reverse
        for index, (_, item) in enumerate(sorted_items):
            self.preview_tree.move(item, "", index)

    def _browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.selected_folder.set(folder)
            self._load_history_for_folder(folder)
            self._load_recycle_manifest()
            self._reset_watch_snapshot()
            self._set_status(f"Selected folder: {folder}")
            self._update_action_state()
            self._update_automation_status()

    def _preview(self):
        folder = self.selected_folder.get().strip()
        if not folder:
            messagebox.showwarning("No folder selected", "Please select a folder first.")
            return

        self._append_log(f"Previewing organization for: {folder}")
        self.preview_plan = self._get_organization_plan(folder)
        if not self.preview_plan:
            self._append_log("No files found to organize.")
            self._update_preview_view()
            self._update_stats()
            self._set_status("Preview complete: no files found.")
            return

        self._append_log(f"Found {len(self.preview_plan)} files to move.")
        self._update_preview_view()
        self._update_stats()
        self._set_status(f"Preview ready: {len(self.preview_plan)} files.")

    def _organize_now(self):
        folder = self.selected_folder.get().strip()
        if not folder:
            messagebox.showwarning("No folder selected", "Please select a folder first.")
            return
        if not messagebox.askyesno("Confirm organize", "Organize files now? This will move files in the selected folder."):
            return

        plan = self._get_organization_plan(folder)
        if not plan:
            self._append_log("No files found to organize.")
            self._set_status("No files to organize.")
            return

        moved = 0
        self._set_progress(0)
        self._append_log(f"Organizing {len(plan)} files...")
        for index, (src, dest) in enumerate(plan.items(), start=1):
            self._make_folder(dest.parent)
            try:
                shutil.move(str(src), str(dest))
                moved += 1
                self._append_log(f"Moved: {src.relative_to(folder)} -> {dest.relative_to(folder)}")
            except Exception as exc:
                self._append_log(f"Failed to move {src.relative_to(folder)}: {exc}")
            self._set_progress(int(index / len(plan) * 100))

        self._save_history(folder, plan)
        self._set_progress(100)
        self.preview_plan = self._get_organization_plan(folder)
        self._append_log(f"Organization complete. {moved} files moved.")
        self._update_preview_view()
        self._update_stats()
        self._set_status(f"Organized {moved} files.")
        messagebox.showinfo("Done", f"Organization complete. {moved} files moved.")
        self._update_action_state()

    def _get_organization_plan(self, folder):
        root = Path(folder)
        plan = {}
        iterator = root.rglob("*") if self.use_recursive.get() else root.iterdir()

        for path in iterator:
            if not path.is_file() or path.name == HISTORY_FILE_NAME:
                continue
            dest_folder = self._get_destination_folder(root, path)
            if dest_folder is None or dest_folder == path.parent:
                continue
            dest = dest_folder / path.name
            if dest.exists() or dest in plan.values():
                dest = self._make_unique_destination(dest)
            plan[path] = dest
        return plan

    def _get_destination_folder(self, root, file_path):
        mode = self.organize_mode.get()
        if mode == "extension":
            return root / (file_path.suffix[1:].upper() if file_path.suffix else "NoExtension")
        if mode == "date":
            month = datetime.fromtimestamp(file_path.stat().st_mtime).strftime("%Y-%m")
            return root / month
        return root / self._get_category_name(file_path)

    def _get_category_name(self, file_path):
        suffix = file_path.suffix.lower()
        for category, extensions in self.category_rules.items():
            if suffix in extensions:
                return category
        return "Others"

    def _make_folder(self, folder_path):
        folder_path.mkdir(parents=True, exist_ok=True)

    def _make_unique_destination(self, destination):
        base = destination.stem
        suffix = destination.suffix
        parent = destination.parent
        count = 1
        while True:
            candidate = parent / f"{base} ({count}){suffix}"
            if not candidate.exists():
                return candidate
            count += 1

    def _append_log(self, message):
        line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}"
        self.log_messages.append(line)
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"{line}\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _update_preview_view(self):
        self.preview_tree.delete(*self.preview_tree.get_children())
        query = self.search_text.get().strip().lower()
        visible_count = 0
        for src, dest in sorted(self.preview_plan.items(), key=lambda item: str(item[0])):
            filename = str(src.relative_to(self.selected_folder.get()))
            if query and query not in filename.lower():
                continue
            category = dest.parent.name
            self.preview_tree.insert("", tk.END, values=(filename, str(dest.relative_to(self.selected_folder.get())), category))
            visible_count += 1

        if visible_count == 0:
            if self.preview_plan:
                self.preview_tree.insert("", tk.END, values=("No preview results match the search.", "", ""))
            else:
                self.preview_tree.insert("", tk.END, values=("No files to preview. Click Preview to scan.", "", ""))
        self.preview_summary_label.config(text=f"Preview: {len(self.preview_plan)} files, {visible_count} visible")

    def _update_stats(self):
        total_files = len(self.preview_plan)
        total_size = sum(src.stat().st_size for src in self.preview_plan)
        categories = {}
        for src in self.preview_plan:
            category = self._get_category_name(src)
            categories[category] = categories.get(category, 0) + 1
        lines = [
            f"Files to move: {total_files}",
            f"Total size: {self._format_size(total_size)}",
            "",
            "Category breakdown:",
        ]
        for category, count in sorted(categories.items(), key=lambda item: item[1], reverse=True):
            lines.append(f"  {category}: {count}")
        self.stats_text.config(state=tk.NORMAL)
        self.stats_text.delete("1.0", tk.END)
        self.stats_text.insert(tk.END, "\n".join(lines))
        self.stats_text.config(state=tk.DISABLED)

    def _format_size(self, size):
        for unit in ["B", "KB", "MB", "GB", "TB"]:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} PB"

    def _export_log(self):
        if not self.log_messages:
            messagebox.showinfo("Export Log", "No log messages to export.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        with open(path, "w", encoding="utf-8") as file:
            file.write("\n".join(self.log_messages))
        self._append_log(f"Exported log to: {path}")
        self._set_status(f"Log exported: {path}")
        messagebox.showinfo("Export Log", f"Exported log to:\n{path}")

    def _undo_last(self):
        folder = self.selected_folder.get().strip()
        if not folder:
            messagebox.showwarning("No folder selected", "Please select a folder first.")
            return
        history = self._load_history(folder)
        if not history or not history.get("moves"):
            messagebox.showinfo("Undo", "No undo history available for this folder.")
            return
        if not messagebox.askyesno("Undo Last", "Undo the last organization operation?"):
            return
        root = Path(folder)
        restored = 0
        for entry in reversed(history["moves"]):
            original = root / entry["original"]
            current = root / entry["destination"]
            if not current.exists():
                self._append_log(f"Skipping missing file: {entry['destination']}")
                continue
            self._make_folder(original.parent)
            target = original
            if target.exists():
                target = self._make_unique_destination(original)
            try:
                shutil.move(str(current), str(target))
                restored += 1
                self._append_log(f"Restored: {entry['destination']} -> {target.relative_to(root)}")
            except Exception as exc:
                self._append_log(f"Failed to restore {entry['destination']}: {exc}")
        history_file = root / HISTORY_FILE_NAME
        if history_file.exists():
            history_file.unlink()
        self._append_log(f"Undo complete. {restored} files restored.")
        self._set_status(f"Undo complete: {restored} files restored.")
        self._update_action_state()

    def _save_history(self, folder, plan):
        if not plan:
            return
        root = Path(folder)
        history = {
            "timestamp": datetime.now().isoformat(),
            "moves": [{
                "original": str(src.relative_to(folder)),
                "destination": str(dest.relative_to(folder)),
            } for src, dest in plan.items()],
        }
        with open(root / HISTORY_FILE_NAME, "w", encoding="utf-8") as file:
            json.dump(history, file, indent=2)
        self._append_log(f"Saved undo history to {HISTORY_FILE_NAME}")
        self.history_data = history
        self._update_action_state()

    def _load_history(self, folder):
        history_path = Path(folder) / HISTORY_FILE_NAME
        if not history_path.exists():
            return None
        try:
            with open(history_path, "r", encoding="utf-8") as file:
                history = json.load(file)
            self.history_data = history
            self._update_action_state()
            return history
        except Exception as exc:
            self._append_log(f"Failed to load history: {exc}")
            return None

    def _load_history_for_folder(self, folder):
        self.history_data = self._load_history(folder)
        self._update_action_state()

    def _update_action_state(self):
        if self.history_data:
            self.undo_button.state(["!disabled"])
        else:
            self.undo_button.state(["disabled"])

    def _set_status(self, text):
        self.status_bar.config(text=text)

    def _load_presets(self):
        if PRESETS_FILE_PATH.exists():
            try:
                with open(PRESETS_FILE_PATH, "r", encoding="utf-8") as file:
                    self.presets = json.load(file)
                    return
            except Exception:
                pass
        self.presets = {}

    def _save_presets(self):
        try:
            with open(PRESETS_FILE_PATH, "w", encoding="utf-8") as file:
                json.dump(self.presets, file, indent=2)
        except Exception as exc:
            self._append_log(f"Failed to save presets: {exc}")

    def _populate_preset_combobox(self):
        if hasattr(self, 'preset_combobox'):
            self.preset_combobox["values"] = list(self.presets.keys())
            if self.selected_preset.get() not in self.presets:
                self.selected_preset.set("")

    def _save_preset_dialog(self):
        name = simpledialog.askstring("Save Preset", "Preset name:", parent=self)
        if not name:
            return
        self._save_preset(name.strip())

    def _save_preset(self, name):
        if not name:
            return
        self.presets[name] = {
            "folder": self.selected_folder.get(),
            "mode": self.organize_mode.get(),
            "recursive": self.use_recursive.get(),
            "watch": self.watch_mode.get(),
            "watch_interval": self.watch_interval.get(),
            "schedule_interval": self.schedule_interval.get(),
        }
        self._save_presets()
        self._populate_preset_combobox()
        self.selected_preset.set(name)
        self._append_log(f"Saved preset '{name}'.")
        self._set_status(f"Preset saved: {name}")

    def _load_preset(self):
        name = self.selected_preset.get()
        if not name or name not in self.presets:
            messagebox.showinfo("Load Preset", "Select a preset first.")
            return
        preset = self.presets[name]
        self.selected_folder.set(preset.get("folder", ""))
        self.organize_mode.set(preset.get("mode", "category"))
        self.use_recursive.set(preset.get("recursive", False))
        self.watch_interval.set(preset.get("watch_interval", 5))
        self.schedule_interval.set(preset.get("schedule_interval", "15"))
        self.watch_mode.set(preset.get("watch", False))
        self._load_history_for_folder(self.selected_folder.get())
        self._load_recycle_manifest()
        self._reset_watch_snapshot()
        if self.watch_mode.get():
            self._toggle_watch_mode()
        self._update_automation_status()
        self._append_log(f"Loaded preset '{name}'.")
        self._set_status(f"Preset loaded: {name}")

    def _delete_preset(self):
        name = self.selected_preset.get()
        if not name or name not in self.presets:
            messagebox.showinfo("Delete Preset", "Select a preset first.")
            return
        if messagebox.askyesno("Delete Preset", f"Delete preset '{name}'?"):
            self.presets.pop(name, None)
            self._save_presets()
            self.selected_preset.set("")
            self._populate_preset_combobox()
            self._append_log(f"Deleted preset '{name}'.")
            self._set_status(f"Preset deleted: {name}")

    def _toggle_watch_mode(self):
        if self.watch_mode.get():
            self._reset_watch_snapshot()
            self._schedule_watch_task()
            self._append_log("Watch mode enabled.")
            self._set_status("Watch mode enabled.")
        else:
            if self.watch_job_id:
                self.after_cancel(self.watch_job_id)
                self.watch_job_id = None
            self._append_log("Watch mode disabled.")
            self._set_status("Watch mode disabled.")
        self._update_automation_status()

    def _reset_watch_snapshot(self):
        folder = self.selected_folder.get().strip()
        if folder and Path(folder).exists():
            self._last_watch_snapshot = self._scan_folder_snapshot(folder)
        else:
            self._last_watch_snapshot = {}

    def _schedule_watch_task(self):
        if not self.watch_mode.get():
            return
        interval_ms = max(2000, self.watch_interval.get() * 1000)
        self.watch_job_id = self.after(interval_ms, self._watch_tick)

    def _watch_tick(self):
        folder = self.selected_folder.get().strip()
        if folder and Path(folder).exists():
            current_snapshot = self._scan_folder_snapshot(folder)
            if current_snapshot != self._last_watch_snapshot:
                self._append_log("Changes detected during watch. Auto-organizing...")
                self._auto_organize_now()
                self._last_watch_snapshot = self._scan_folder_snapshot(folder)
        self._schedule_watch_task()

    def _scan_folder_snapshot(self, folder):
        root = Path(folder)
        snapshot = {}
        for path in root.rglob("*") if self.use_recursive.get() else root.iterdir():
            if path.is_file() and path.name != HISTORY_FILE_NAME:
                try:
                    snapshot[str(path.relative_to(root))] = path.stat().st_mtime
                except OSError:
                    pass
        return snapshot

    def _auto_organize_now(self):
        folder = self.selected_folder.get().strip()
        if not folder or not Path(folder).exists():
            return
        plan = self._get_organization_plan(folder)
        if not plan:
            self._append_log("Auto-organization found no files to move.")
            return
        moved = 0
        self._set_progress(0)
        self._append_log(f"Auto-organizing {len(plan)} files...")
        for index, (src, dest) in enumerate(plan.items(), start=1):
            self._make_folder(dest.parent)
            try:
                shutil.move(str(src), str(dest))
                moved += 1
                self._append_log(f"Moved: {src.relative_to(folder)} -> {dest.relative_to(folder)}")
            except Exception as exc:
                self._append_log(f"Failed to move {src.relative_to(folder)}: {exc}")
            self._set_progress(int(index / len(plan) * 100))
        self._save_history(folder, plan)
        self._set_progress(100)
        self.preview_plan = self._get_organization_plan(folder)
        self._update_preview_view()
        self._update_stats()
        self._set_status(f"Auto-organized {moved} files.")
        self._append_log(f"Auto-organization complete. {moved} files moved.")
        self._update_action_state()

    def _toggle_scheduler(self):
        if self.schedule_active:
            self._stop_scheduler()
            return
        self._start_scheduler()

    def _start_scheduler(self):
        try:
            minutes = float(self.schedule_interval.get())
            if minutes <= 0:
                raise ValueError()
        except ValueError:
            messagebox.showwarning("Invalid interval", "Please enter a valid schedule interval in minutes.")
            return
        self.schedule_active = True
        self._append_log(f"Scheduled organization every {minutes} minutes.")
        self._set_status(f"Scheduler active: every {minutes} min.")
        self._update_automation_status()
        self._run_scheduled_task()

    def _stop_scheduler(self):
        if self.schedule_job_id:
            self.after_cancel(self.schedule_job_id)
            self.schedule_job_id = None
        self.schedule_active = False
        self._append_log("Scheduler stopped.")
        self._set_status("Scheduler stopped.")
        self._update_automation_status()

    def _run_scheduled_task(self):
        if not self.schedule_active:
            return
        self._append_log("Scheduled task triggered. Organizing now...")
        self._auto_organize_now()
        try:
            minutes = float(self.schedule_interval.get())
            interval_ms = max(1000, int(minutes * 60 * 1000))
        except ValueError:
            interval_ms = 15 * 60 * 1000
        self.schedule_job_id = self.after(interval_ms, self._run_scheduled_task)

    def _edit_category_rules(self):
        editor = tk.Toplevel(self)
        editor.title("Edit Category Rules")
        editor.geometry("640x420")
        editor.resizable(False, False)

        text = tk.Text(editor, wrap=tk.WORD)
        text.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)
        text.insert(tk.END, self._serialize_category_rules())

        button_frame = ttk.Frame(editor)
        button_frame.pack(fill=tk.X, padx=12, pady=(0, 12))
        ttk.Button(button_frame, text="Save", command=lambda: self._save_category_rules_from_editor(text, editor)).pack(side=tk.RIGHT)
        ttk.Button(button_frame, text="Reset to defaults", command=lambda: self._reset_category_rules(text)).pack(side=tk.RIGHT, padx=(0, 8))

    def _serialize_category_rules(self):
        lines = []
        for category, extensions in self.category_rules.items():
            lines.append(f"{category}: {', '.join(extensions)}")
        return "\n".join(lines)

    def _save_category_rules_from_editor(self, text_widget, editor_window):
        raw = text_widget.get("1.0", tk.END).strip()
        new_rules = {}
        for line in raw.splitlines():
            if not line.strip() or line.strip().startswith("#"):
                continue
            if ":" not in line:
                messagebox.showwarning("Invalid format", "Each line must be in the format: Category: .ext, .ext")
                return
            category, extensions = line.split(":", 1)
            category = category.strip()
            extensions = [ext.strip().lower() for ext in extensions.split(",") if ext.strip()]
            if not category or not extensions:
                messagebox.showwarning("Invalid format", "Each category must contain at least one extension.")
                return
            new_rules[category] = extensions
        self.category_rules = new_rules
        self._save_category_rules()
        self._append_log("Category rules updated.")
        editor_window.destroy()

    def _reset_category_rules(self, text_widget):
        self.category_rules = {k: list(v) for k, v in DEFAULT_FILE_CATEGORIES.items()}
        text_widget.delete("1.0", tk.END)
        text_widget.insert(tk.END, self._serialize_category_rules())

    def _load_category_rules(self):
        if CATEGORY_RULES_PATH.exists():
            try:
                with open(CATEGORY_RULES_PATH, "r", encoding="utf-8") as file:
                    self.category_rules = json.load(file)
                    return
            except Exception:
                pass
        self.category_rules = {k: list(v) for k, v in DEFAULT_FILE_CATEGORIES.items()}

    def _load_recycle_manifest(self):
        folder = self.selected_folder.get().strip()
        recycle_path = self._recycle_root(folder)
        manifest_file = recycle_path / RECYCLE_MANIFEST_NAME if recycle_path else None
        if manifest_file and manifest_file.exists():
            try:
                with open(manifest_file, "r", encoding="utf-8") as file:
                    self.recycle_manifest = json.load(file)
                    return
            except Exception:
                pass
        self.recycle_manifest = {}

    def _save_recycle_manifest(self, root):
        recycle_path = self._recycle_root(root)
        if not recycle_path:
            return
        try:
            self._make_folder(recycle_path)
            with open(recycle_path / RECYCLE_MANIFEST_NAME, "w", encoding="utf-8") as file:
                json.dump(self.recycle_manifest, file, indent=2)
        except Exception as exc:
            self._append_log(f"Failed to update recycle manifest: {exc}")

    def _recycle_root(self, folder):
        if not folder:
            return None
        return Path(folder) / RECYCLE_FOLDER_NAME

    def _save_category_rules(self):
        try:
            with open(CATEGORY_RULES_PATH, "w", encoding="utf-8") as file:
                json.dump(self.category_rules, file, indent=2)
        except Exception as exc:
            self._append_log(f"Failed to save category rules: {exc}")


def main():
    app = SmartFileOrganizer()
    app.mainloop()


if __name__ == "__main__":
    main()
