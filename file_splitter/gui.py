import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import threading
import queue
from typing import Optional, Callable
import webbrowser

from .core import FileSplitter, SplitError, RebuildError, DEFAULT_CHUNK_SIZE
from .utils import (
    scan_directory_for_parts,
    format_size,
    estimate_split_parts,
    find_incomplete_sets,
)


class FileSplitterGUI:

    COLORS = {
        "bg_primary": "#0d1117",
        "bg_secondary": "#161b22",
        "bg_elevated": "#21262d",
        "bg_hover": "#30363d",
        "border": "#30363d",
        "accent_primary": "#3fb950",
        "accent_hover": "#2ea043",
        "accent_active": "#26a641",
        "text_primary": "#f0f6fc",
        "text_secondary": "#8b949e",
        "text_muted": "#484f58",
        "error": "#f85149",
        "warning": "#d29922",
        "success": "#3fb950",
        "info": "#58a6ff",
    }

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Mohazum's File Splitter")
        self.root.geometry("1000x700")
        self.root.minsize(850, 600)

        self.input_path: Optional[Path] = None
        self.output_dir: Optional[Path] = None
        self.chunk_size: int = DEFAULT_CHUNK_SIZE
        self.splitter = FileSplitter()
        self.operation_thread: Optional[threading.Thread] = None
        self.is_operating = False

        self.message_queue: queue.Queue = queue.Queue()

        self.hovered_widget = None
        self.pulse_phase = 0

        self._selected_part_files: list[Path] = []
        self._rebuild_from_files = False

        self._setup_styles()
        self._setup_theme()
        self._create_widgets()
        self._setup_drag_and_drop()

        self._process_queue()

        self._start_pulse_animation()

    def _setup_styles(self):
        style = ttk.Style()

        try:
            style.theme_use("clam")
        except:
            pass

        c = self.COLORS

        style.configure("TFrame", background=c["bg_primary"])

        style.configure(
            "TLabel",
            background=c["bg_primary"],
            foreground=c["text_primary"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "Title.TLabel",
            font=("Segoe UI Semibold", 20),
            foreground=c["accent_primary"],
        )
        style.configure(
            "Subtitle.TLabel",
            font=("Segoe UI", 11),
            foreground=c["text_secondary"],
        )

        style.configure(
            "TLabelframe",
            background=c["bg_secondary"],
            foreground=c["text_primary"],
        )
        style.configure(
            "TLabelframe.Label",
            background=c["bg_elevated"],
            foreground=c["text_secondary"],
            font=("Segoe UI Semibold", 10),
            padding=(15, 8),
        )

        style.configure(
            "TButton",
            background=c["bg_elevated"],
            foreground=c["text_primary"],
            font=("Segoe UI Semibold", 10),
            padding=12,
            borderwidth=1,
            focuscolor=c["bg_hover"],
        )
        style.map(
            "TButton",
            background=[
                ("active", c["bg_hover"]),
                ("pressed", c["bg_elevated"]),
                ("disabled", c["bg_secondary"]),
            ],
            foreground=[
                ("active", c["text_primary"]),
                ("pressed", c["text_secondary"]),
                ("disabled", c["text_muted"]),
            ],
        )

        style.configure(
            "Accent.TButton",
            background=c["accent_primary"],
            foreground="#ffffff",
            font=("Segoe UI Semibold", 11),
            padding=(20, 14),
        )
        style.map(
            "Accent.TButton",
            background=[
                ("active", c["accent_hover"]),
                ("pressed", c["accent_active"]),
                ("disabled", c["bg_elevated"]),
            ],
            foreground=[
                ("active", "#ffffff"),
                ("pressed", "#ffffff"),
                ("disabled", c["text_muted"]),
            ],
        )

        style.configure(
            "TEntry",
            fieldbackground=c["bg_primary"],
            foreground=c["text_primary"],
            insertcolor=c["accent_primary"],
            padding=10,
        )

        style.configure(
            "TCombobox",
            fieldbackground=c["bg_primary"],
            foreground=c["text_primary"],
            arrowcolor=c["accent_primary"],
            padding=8,
        )
        style.map(
            "TCombobox",
            fieldbackground=[
                ("readonly", c["bg_primary"]),
                ("focus", c["bg_elevated"]),
            ],
        )

        style.configure(
            "TCheckbutton",
            background=c["bg_primary"],
            foreground=c["text_primary"],
            font=("Segoe UI", 10),
        )
        style.map("TCheckbutton", background=[("active", c["bg_primary"])])

        style.configure(
            "Horizontal.TProgressbar",
            troughcolor=c["bg_elevated"],
            background=c["accent_primary"],
            bordercolor=c["accent_primary"],
            lightcolor=c["accent_primary"],
            darkcolor=c["accent_hover"],
        )

    def _setup_theme(self):
        self.root.configure(bg=self.COLORS["bg_primary"])

    def _create_widgets(self):
        c = self.COLORS

        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.grid(row=0, column=0, sticky="nsew")

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)

        row = 0

        header_frame = ttk.Frame(main_frame)
        header_frame.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(0, 20))
        header_frame.columnconfigure(0, weight=1)

        title_label = ttk.Label(
            header_frame,
            text="⬡ Mohazum's File Splitter",
            style="Title.TLabel",
        )
        title_label.grid(row=0, column=0, sticky="w")

        subtitle_label = ttk.Label(
            header_frame,
            text="Split and reassemble files with precision",
            style="Subtitle.TLabel",
        )
        subtitle_label.grid(row=1, column=0, sticky="w", pady=(5, 0))

        row += 1

        quick_frame = ttk.LabelFrame(main_frame, text="QUICK START", padding="15")
        quick_frame.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(0, 15))
        quick_frame.columnconfigure(1, weight=1)

        ttk.Label(
            quick_frame,
            text="📄 File: Select a file to split\n📑 Parts: Select part files to rebuild\n📁 Folder: Select folder with parts",
            font=("Segoe UI", 10),
            foreground=c["text_secondary"],
        ).grid(row=0, column=0, columnspan=3, sticky="w")

        row += 1

        input_frame = ttk.LabelFrame(main_frame, text="INPUT", padding="15")
        input_frame.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(0, 15))
        input_frame.columnconfigure(1, weight=1)

        ttk.Label(input_frame, text="Source:", foreground=c["text_secondary"]).grid(
            row=0, column=0, sticky="w"
        )

        self.input_var = tk.StringVar()
        self.input_entry = tk.Entry(
            input_frame,
            textvariable=self.input_var,
            state="readonly",
            bg=c["bg_primary"],
            fg=c["text_primary"],
            insertbackground=c["accent_primary"],
            relief="flat",
            font=("Consolas", 9),
            highlightthickness=1,
            highlightbackground=c["border"],
        )
        self.input_entry.grid(row=0, column=1, sticky="ew", padx=(15, 10), pady=8)

        input_btn_frame = ttk.Frame(input_frame)
        input_btn_frame.grid(row=0, column=2, sticky="e", pady=8)

        self.input_btn = ttk.Button(
            input_btn_frame, text="📄 File", command=self._browse_input
        )
        self.input_btn.pack(side="left", padx=3)

        parts_btn = ttk.Button(
            input_btn_frame, text="📑 Parts", command=self._browse_parts
        )
        parts_btn.pack(side="left", padx=3)

        folder_btn = ttk.Button(
            input_btn_frame, text="📁 Folder", command=self._browse_folder
        )
        folder_btn.pack(side="left", padx=3)

        self.input_info_var = tk.StringVar(value="Select file(s) or folder to split or rebuild")
        self.input_info_label = ttk.Label(
            input_frame, textvariable=self.input_info_var, foreground=c["text_muted"],
            font=("Segoe UI", 9),
        )
        self.input_info_label.grid(row=1, column=0, columnspan=3, sticky="w")

        row += 1

        output_frame = ttk.LabelFrame(main_frame, text="OUTPUT", padding="15")
        output_frame.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(0, 15))
        output_frame.columnconfigure(1, weight=1)

        ttk.Label(output_frame, text="Destination:", foreground=c["text_secondary"]).grid(row=0, column=0, sticky="w")

        self.output_var = tk.StringVar()
        self.output_entry = tk.Entry(
            output_frame,
            textvariable=self.output_var,
            state="readonly",
            bg=c["bg_primary"],
            fg=c["text_primary"],
            insertbackground=c["accent_primary"],
            relief="flat",
            font=("Consolas", 9),
            highlightthickness=1,
            highlightbackground=c["border"],
        )
        self.output_entry.grid(row=0, column=1, sticky="ew", padx=(15, 10), pady=8)

        self.output_btn = ttk.Button(
            output_frame, text="📂 Browse", command=self._browse_output
        )
        self.output_btn.grid(row=0, column=2, sticky="e", pady=8)

        row += 1

        options_frame = ttk.LabelFrame(main_frame, text="SETTINGS", padding="15")
        options_frame.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(0, 15))

        ttk.Label(options_frame, text="Chunk Size:", foreground=c["text_secondary"]).grid(row=0, column=0, sticky="w", padx=(0, 15))

        self.chunk_var = tk.StringVar(value="8 MB (Default)")
        chunk_combo = ttk.Combobox(
            options_frame,
            textvariable=self.chunk_var,
            values=[opt[0] for opt in self.splitter.get_chunk_options()],
            state="readonly",
            width=20,
        )
        chunk_combo.grid(row=0, column=1, sticky="w")
        chunk_combo.bind("<<ComboboxSelected>>", self._on_chunk_size_change)
        ttk.Label(
            options_frame,
            text="(Applies to new splits)",
            font=("Segoe UI", 9),
            foreground=c["text_muted"],
        ).grid(row=0, column=2, sticky="w", padx=(15, 0))

        self.verify_var = tk.BooleanVar(value=True)
        self.verify_check = ttk.Checkbutton(
            options_frame,
            text="Verify checksums during rebuild",
            variable=self.verify_var,
        )
        self.verify_check.grid(row=1, column=0, columnspan=3, sticky="w", pady=(10, 0))

        row += 1

        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=row, column=0, columnspan=3, pady=(0, 20))
        button_frame.columnconfigure(0, weight=1)
        button_frame.columnconfigure(1, weight=1)

        self.split_btn = ttk.Button(
            button_frame,
            text="✂️ Split File",
            command=self._start_split,
        )
        self.split_btn.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.rebuild_btn = ttk.Button(
            button_frame,
            text="🔧 Rebuild File",
            command=self._start_rebuild,
        )
        self.rebuild_btn.grid(row=0, column=1, sticky="ew", padx=(8, 0))

        row += 1

        progress_frame = ttk.LabelFrame(main_frame, text="PROGRESS", padding="15")
        progress_frame.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(0, 15))
        progress_frame.columnconfigure(0, weight=1)

        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(
            progress_frame,
            variable=self.progress_var,
            maximum=100,
            mode="determinate",
            style="Horizontal.TProgressbar",
        )
        self.progress_bar.grid(row=0, column=0, sticky="ew")

        self.progress_label = ttk.Label(
            progress_frame,
            text="Ready",
            foreground=c["accent_primary"],
            font=("Consolas", 10),
        )
        self.progress_label.grid(row=1, column=0, sticky="w", pady=(8, 0))

        self.cancel_btn = ttk.Button(
            progress_frame,
            text="⏹ Cancel",
            command=self._cancel_operation,
            state="disabled",
        )
        self.cancel_btn.grid(row=0, column=1, rowspan=2, padx=(15, 0))

        row += 1

        log_frame = ttk.LabelFrame(main_frame, text="LOG", padding="15")
        log_frame.grid(row=row, column=0, columnspan=3, sticky="nsew", pady=(0, 15))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        main_frame.rowconfigure(row, weight=1)

        log_container = tk.Frame(log_frame)
        log_container.grid(row=0, column=0, sticky="nsew")
        log_container.columnconfigure(0, weight=1)
        log_container.rowconfigure(0, weight=1)

        self.log_text = tk.Text(
            log_container,
            height=10,
            wrap="word",
            state="disabled",
            bg=c["bg_primary"],
            fg=c["text_primary"],
            insertbackground=c["accent_primary"],
            relief="flat",
            font=("Consolas", 9),
            highlightthickness=1,
            highlightbackground=c["border"],
        )
        self.log_text.grid(row=0, column=0, sticky="nsew")

        self.log_text.tag_configure("error", foreground=c["error"])
        self.log_text.tag_configure("success", foreground=c["success"])
        self.log_text.tag_configure("warning", foreground=c["warning"])
        self.log_text.tag_configure("info", foreground=c["text_secondary"])

        log_scrollbar = tk.Scrollbar(
            log_container,
            orient="vertical",
            command=self.log_text.yview,
            bg=c["bg_elevated"],
            activebackground=c["accent_primary"],
            troughcolor=c["bg_secondary"],
        )
        log_scrollbar.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=log_scrollbar.set)

        clear_btn = ttk.Button(
            log_frame,
            text="Clear Log",
            command=self._clear_log,
        )
        clear_btn.grid(row=1, column=0, sticky="e", pady=(8, 0))

        row += 1

        footer_frame = tk.Frame(main_frame, bg=c["bg_elevated"], height=40)
        footer_frame.grid(row=row + 1, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        footer_frame.columnconfigure(0, weight=1)

        self.status_var = tk.StringVar(value="Ready")
        status_label = tk.Label(
            footer_frame,
            textvariable=self.status_var,
            bg=c["bg_elevated"],
            fg=c["text_secondary"],
            font=("Segoe UI", 9),
            anchor="w",
            padx=15,
        )
        status_label.grid(row=0, column=0, sticky="ew")

    def _start_pulse_animation(self):
        self.pulse_phase = (self.pulse_phase + 0.05) % (2 * 3.14159)
        self.root.after(50, self._start_pulse_animation)

    def _bind_hover_effect(self, widget):
        c = self.COLORS

        def on_enter(event):
            self.hovered_widget = widget
            try:
                widget.configure(style="Accent.TButton")
            except:
                pass

        def on_leave(event):
            self.hovered_widget = None
            try:
                widget.configure(style="Accent.TButton")
            except:
                pass

        widget.bind("<Enter>", on_enter)
        widget.bind("<Leave>", on_leave)

        def on_click(event):
            widget.configure(state="disabled")
            self.root.after(100, lambda: widget.configure(state="normal"))

        widget.bind("<Button-1>", on_click)

    def _setup_drag_and_drop(self):
        self.drop_target = self.root

        try:
            from tkinterdnd2 import TkinterDnD, DND_FILES

            self.root.drop_target_register(DND_FILES)
            self.root.dnd_bind("<<Drop>>", self._on_drop)
            self._log("Drag-and-drop enabled", "info")
        except ImportError:
            self._setup_basic_drop()
            self._log("Basic drag-and-drop available", "info")

    def _setup_basic_drop(self):
        self.root.bind("<Button-3>", self._show_context_menu)

        self.input_entry.bind("<FocusIn>", lambda e: self._highlight_drop_target())
        self.input_entry.bind("<FocusOut>", lambda e: self._unhighlight_drop_target())

    def _highlight_drop_target(self):
        self.input_entry.configure(background="#e0e0ff")

    def _unhighlight_drop_target(self):
        self.input_entry.configure(background="")

    def _show_context_menu(self, event):
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Paste path", command=self._paste_path)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _paste_path(self):
        try:
            path_str = self.root.clipboard_get().strip()
            path = Path(path_str)
            if path.exists():
                self._set_input_path(path)
        except tk.TclError:
            pass

    def _on_drop(self, event):
        dropped = event.data

        if dropped.startswith("{") and dropped.endswith("}"):
            dropped = dropped[1:-1]
        dropped = dropped.strip('"').strip("'")

        path = Path(dropped)
        if path.exists():
            self._set_input_path(path)
        return "break"

    def _set_input_path(self, path: Path):
        self.input_path = path
        self.input_var.set(str(path))

        if path.is_file():
            from .core import PART_PATTERN
            match = PART_PATTERN.match(path.name)
            if match:
                self.input_info_var.set(
                    f"Part file detected: {match.group(1)} (part {match.group(2)} of {match.group(3)})"
                )
            else:
                size = path.stat().st_size
                parts = estimate_split_parts(size, self.chunk_size)
                self.input_info_var.set(
                    f"File: {format_size(size)} → ~{parts} parts at current chunk size"
                )
        elif path.is_dir():
            groups = scan_directory_for_parts(path)
            if groups:
                total_parts = sum(len(p) for p in groups.values())
                self.input_info_var.set(
                    f"Folder contains {len(groups)} file set(s) with {total_parts} total parts"
                )

                incomplete = find_incomplete_sets(path)
                if incomplete:
                    msgs = [f"{name}: missing {len(missing)}/{total} parts"
                            for name, missing, total in incomplete]
                    self._log(f"Warning: Incomplete sets found: {'; '.join(msgs)}", "warning")
            else:
                self.input_info_var.set("Folder selected (will be used as output for split)")

    def _set_input_paths(self, paths: list[Path]):
        if not paths:
            return

        self.input_path = paths[0]
        self._selected_part_files = paths

        if len(paths) == 1:
            self.input_var.set(str(paths[0]))
        else:
            self.input_var.set(f"{len(paths)} files selected")

        from .core import PART_PATTERN
        part_info = []
        for p in paths:
            match = PART_PATTERN.match(p.name)
            if match:
                part_info.append({
                    "name": match.group(1),
                    "part": int(match.group(2)),
                    "total": int(match.group(3)),
                })

        if part_info:
            names = set(info["name"] for info in part_info)
            if len(names) == 1:
                file_name = names.pop()
                parts_found = len(part_info)
                total_expected = part_info[0]["total"]
                self.input_info_var.set(
                    f"Selected {parts_found}/{total_expected} parts for '{file_name}'"
                )

                found_parts = set(info["part"] for info in part_info)
                missing = set(range(1, total_expected + 1)) - found_parts
                if missing:
                    self._log(
                        f"Warning: Missing parts: {sorted(missing)}",
                        "warning"
                    )
            else:
                self.input_info_var.set(
                    f"Selected {len(paths)} part files from {len(names)} different set(s)"
                )
                self._log(
                    f"Warning: Mixed file sets detected: {names}",
                    "warning"
                )
        else:
            self.input_info_var.set(f"{len(paths)} files selected")
            self._log("Warning: Some selected files don't match part naming pattern", "warning")

    def _browse_input(self):
        path = filedialog.askopenfilename(
            title="Select File to Split or Part File",
            filetypes=[
                ("All files", "*.*"),
                ("Part files", "*-p????of????"),
            ],
        )
        if path:
            self._set_input_path(Path(path))

    def _browse_parts(self):
        paths = filedialog.askopenfilenames(
            title="Select Part Files for Rebuild",
            filetypes=[
                ("Part files", "*-p????of????"),
                ("All files", "*.*"),
            ],
        )
        if paths:
            self._set_input_paths([Path(p) for p in paths])

    def _browse_folder(self):
        path = filedialog.askdirectory(
            title="Select Folder Containing Parts"
        )
        if path:
            self._set_input_path(Path(path))

    def _browse_output(self):
        path = filedialog.askdirectory(
            title="Select Output Folder"
        )
        if path:
            self.output_dir = Path(path)
            self.output_var.set(str(path))

    def _on_chunk_size_change(self, event):
        for name, size in self.splitter.get_chunk_options():
            if name == self.chunk_var.get():
                self.chunk_size = size
                self.splitter.chunk_size = size

                # Update info if file is selected
                if self.input_path and self.input_path.is_file():
                    size_bytes = self.input_path.stat().st_size
                    parts = estimate_split_parts(size_bytes, self.chunk_size)
                    self.input_info_var.set(
                        f"File: {format_size(size_bytes)} → ~{parts} parts at {self.chunk_var.get()}"
                    )
                break

    def _log(self, message: str, level: str = "info"):
        self.message_queue.put((message, level))

    def _process_queue(self):
        try:
            while True:
                message, level = self.message_queue.get_nowait()

                self.log_text.configure(state="normal")
                from datetime import datetime
                timestamp = datetime.now().strftime("%H:%M:%S")

                if level == "error":
                    self.log_text.insert("end", f"[{timestamp}] ERROR: {message}\n", "error")
                elif level == "success":
                    self.log_text.insert("end", f"[{timestamp}] ✓ {message}\n", "success")
                elif level == "warning":
                    self.log_text.insert("end", f"[{timestamp}] ⚠ {message}\n", "warning")
                else:
                    self.log_text.insert("end", f"[{timestamp}] {message}\n")

                self.log_text.see("end")
                self.log_text.configure(state="disabled")

                self.status_var.set(message)

        except queue.Empty:
            pass

        self.root.after(100, self._process_queue)

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")
        self._log("Log cleared", "info")

    def _update_progress(self, current: int, total: int):
        if total > 0:
            percent = (current / total) * 100
            self.root.after(0, lambda: self.progress_var.set(percent))
            self.root.after(0, lambda: self.progress_label.configure(
                text=f"{percent:5.1f}% - Processing..."
            ))

    def _update_status(self, message: str):
        self.message_queue.put((message, "info"))

    def _set_operating_state(self, operating: bool):
        self.is_operating = operating
        c = self.COLORS

        state = "disabled" if operating else "normal"
        self.split_btn.configure(state=state)
        self.rebuild_btn.configure(state=state)
        self.input_btn.configure(state=state)
        self.output_btn.configure(state=state)
        self.cancel_btn.configure(state="normal" if operating else "disabled")

        if operating:
            self.progress_label.configure(foreground=c["accent_primary"])
        else:
            self.root.after(0, lambda: self.progress_var.set(0))
            self.root.after(0, lambda: self.progress_label.configure(text="Ready"))
            self.root.after(2000, lambda: self.progress_label.configure(
                foreground=c["text_secondary"]
            ))

    def _cancel_operation(self):
        if messagebox.askyesno("Confirm Cancel", "Cancel current operation?"):
            self.splitter.cancel()
            self._log("Cancelling operation...", "warning")

    def _start_split(self):
        if not self.input_path:
            messagebox.showerror("Error", "Please select an input file")
            return

        if not self.input_path.is_file():
            messagebox.showerror("Error", "Selected input is not a file")
            return

        from .core import PART_PATTERN
        if PART_PATTERN.match(self.input_path.name):
            messagebox.showwarning(
                "Wrong Operation",
                "This appears to be a part file. Use 'Rebuild File' to reassemble parts."
            )
            return

        output_dir = self.output_dir
        if not output_dir:
            output_dir = self.input_path.parent

        self.splitter.progress_callback = lambda c, t: self.root.after(
            0, lambda: self._update_progress(c, t)
        )
        self.splitter.status_callback = lambda m: self.root.after(
            0, lambda: self._update_status(m)
        )

        # Start operation in thread
        self._set_operating_state(True)
        self.progress_var.set(0)

        self.operation_thread = threading.Thread(
            target=self._do_split,
            args=(self.input_path, output_dir),
            daemon=True,
        )
        self.operation_thread.start()

    def _do_split(self, input_path: Path, output_dir: Path):
        try:
            self.splitter.chunk_size = self.chunk_size
            parts = self.splitter.split_file(input_path, output_dir)

            self.root.after(0, lambda: self._log(
                f"Successfully split into {len(parts)} parts",
                "success"
            ))
            self.root.after(0, lambda: messagebox.showinfo(
                "Split Complete",
                f"File split into {len(parts)} parts\nOutput: {output_dir}"
            ))

        except SplitError as e:
            self.root.after(0, lambda: self._log(str(e), "error"))
            self.root.after(0, lambda: messagebox.showerror("Split Error", str(e)))
        except Exception as e:
            self.root.after(0, lambda: self._log(f"Unexpected error: {e}", "error"))
            self.root.after(0, lambda: messagebox.showerror("Error", str(e)))
        finally:
            self.root.after(0, lambda: self._set_operating_state(False))

    def _start_rebuild(self):
        if not self.input_path:
            messagebox.showerror("Error", "Please select part files or a folder containing parts")
            return

        if hasattr(self, '_selected_part_files') and self._selected_part_files:
            search_path = self._selected_part_files[0]
            self._rebuild_from_files = True
        else:
            search_path = self.input_path
            self._rebuild_from_files = False

        output_dir = self.output_dir

        self.splitter.progress_callback = lambda c, t: self.root.after(
            0, lambda: self._update_progress(c, t)
        )
        self.splitter.status_callback = lambda m: self.root.after(
            0, lambda: self._update_status(m)
        )

        # Start operation in thread
        self._set_operating_state(True)
        self.progress_var.set(0)

        self.operation_thread = threading.Thread(
            target=self._do_rebuild,
            args=(search_path, output_dir),
            daemon=True,
        )
        self.operation_thread.start()

    def _do_rebuild(self, search_path: Path, output_dir: Optional[Path]):
        try:
            self.splitter.chunk_size = self.chunk_size

            # Determine where to search for parts
            if self._rebuild_from_files and self._selected_part_files:
                # Use the directory containing the selected files
                search_dir = self._selected_part_files[0].parent
                self.root.after(0, lambda: self._log(
                    f"Rebuilding from {len(self._selected_part_files)} selected files",
                    "info"
                ))
            else:
                search_dir = search_path

            # Find and validate parts
            original_filename, parts = self.splitter.find_parts(search_dir)

            self.root.after(0, lambda: self._log(
                f"Found {len(parts)} parts for '{original_filename}'",
                "info"
            ))

            # Rebuild
            rebuilt_path = self.splitter.rebuild_file(
                search_dir,
                output_dir,
                verify_checksums=self.verify_var.get(),
            )

            self.root.after(0, lambda: self._log(
                f"Successfully rebuilt '{original_filename}'",
                "success"
            ))
            self.root.after(0, lambda: messagebox.showinfo(
                "Rebuild Complete",
                f"File rebuilt successfully!\n\nOriginal: {original_filename}\nOutput: {rebuilt_path}"
            ))

        except RebuildError as e:
            self.root.after(0, lambda: self._log(str(e), "error"))
            self.root.after(0, lambda: messagebox.showerror("Rebuild Error", str(e)))
        except Exception as e:
            self.root.after(0, lambda: self._log(f"Unexpected error: {e}", "error"))
            self.root.after(0, lambda: messagebox.showerror("Error", str(e)))
        finally:
            self._rebuild_from_files = False
            self._selected_part_files = []
            self.root.after(0, lambda: self._set_operating_state(False))


def create_app() -> tk.Tk:
    root = tk.Tk()

    # Set app icon if available
    try:
        # Windows
        root.iconbitmap(default="")
    except:
        pass

    # Configure for high DPI displays
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except:
        pass

    return root


def run_app():
    root = create_app()
    app = FileSplitterGUI(root)
    root.mainloop()
