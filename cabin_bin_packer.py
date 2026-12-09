"""
Cabin Bin Space Packer
======================
A standalone Tkinter application for visualising how carry-on luggage
fits inside an overhead bin compartment.

Dependencies: Python standard library only (tkinter, math, dataclasses,
              typing, datetime, json, os).
"""

from __future__ import annotations

import math
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from tkinter import (
    Tk, Frame, Canvas, Label, Button, Scrollbar, Listbox,
    StringVar, messagebox, filedialog,
    BOTH, LEFT, RIGHT, TOP, BOTTOM, X, Y, END, SINGLE,
    VERTICAL, HORIZONTAL, NW, ALL, W, E, N, S,
)
from typing import Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

APP_TITLE  = "Cabin Bin Space Packer"
APP_W, APP_H = 1100, 680

# Overhead bin interior dimensions (inches) – FAA-typical carry-on limits
BIN_W_IN  = 22   # width  (left-right)
BIN_H_IN  = 14   # height (front-back / depth)
BIN_D_IN  = 10   # depth  (shown as the third dimension, used for volume only)

# Canvas pixel scale: 1 inch = SCALE pixels
SCALE = 28   # 22 in × 28 = 616 px wide  |  14 in × 28 = 392 px tall

CANVAS_PAD   = 30          # padding around the bin outline
CANVAS_W     = BIN_W_IN * SCALE + CANVAS_PAD * 2
CANVAS_H     = BIN_H_IN * SCALE + CANVAS_PAD * 2

BIN_VOLUME   = BIN_W_IN * BIN_H_IN * BIN_D_IN   # cubic inches

# Colours
CLR_BG       = "#1e1f2b"
CLR_PANEL    = "#2a2b3d"
CLR_ACCENT   = "#5b8dee"
CLR_ACCENT2  = "#a78bfa"
CLR_SUCCESS  = "#34d399"
CLR_WARNING  = "#fbbf24"
CLR_DANGER   = "#f87171"
CLR_TEXT     = "#e2e8f0"
CLR_MUTED    = "#94a3b8"
CLR_BIN_FILL = "#2d3748"
CLR_BIN_EDGE = "#63b3ed"
CLR_GRID     = "#3a3f5c"

SUITCASE_PALETTE = [
    "#5b8dee", "#a78bfa", "#34d399", "#fbbf24",
    "#f87171", "#38bdf8", "#fb923c", "#e879f9",
]

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class SuitcasePreset:
    name:  str
    w_in:  float   # width  in inches
    h_in:  float   # height in inches
    d_in:  float   # depth  in inches (used for volume)

    @property
    def volume(self) -> float:
        return self.w_in * self.h_in * self.d_in

    @property
    def label(self) -> str:
        return f"{self.name}  ({self.w_in:.0f}×{self.h_in:.0f}×{self.d_in:.0f}\")"


PRESETS: list[SuitcasePreset] = [
    SuitcasePreset("Small Roller",     18,  9,  8),
    SuitcasePreset("Medium Roller",    21, 13,  9),
    SuitcasePreset("Large Roller",     22, 14, 10),
    SuitcasePreset("Personal Bag",     14,  9,  6),
    SuitcasePreset("Backpack (Small)", 16, 11,  7),
    SuitcasePreset("Backpack (Large)", 18, 13,  9),
    SuitcasePreset("Garment Bag",      22, 14,  3),
    SuitcasePreset("Laptop Bag",       15,  9,  4),
    SuitcasePreset("Duffel (Small)",   18, 10,  8),
    SuitcasePreset("Duffel (Large)",   22, 12, 10),
    SuitcasePreset("Hat Box",          14, 14,  8),
    SuitcasePreset("Briefcase",        18,  5,  3),
]


@dataclass
class PlacedItem:
    preset:  SuitcasePreset
    x_in:    float          # top-left x in inches (bin coords)
    y_in:    float          # top-left y in inches (bin coords)
    color:   str
    canvas_id:  int = field(default=0, repr=False)
    label_id:   int = field(default=0, repr=False)
    handle_id:  int = field(default=0, repr=False)

    @property
    def x2_in(self) -> float:
        return self.x_in + self.preset.w_in

    @property
    def y2_in(self) -> float:
        return self.y_in + self.preset.h_in

    def to_dict(self) -> dict:
        return {
            "name":  self.preset.name,
            "w_in":  self.preset.w_in,
            "h_in":  self.preset.h_in,
            "d_in":  self.preset.d_in,
            "x_in":  round(self.x_in, 2),
            "y_in":  round(self.y_in, 2),
            "color": self.color,
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def in_to_px(inches: float) -> float:
    return inches * SCALE

def px_to_in(pixels: float) -> float:
    return pixels / SCALE

def bin_origin() -> tuple[float, float]:
    """Canvas pixel coordinate of the bin's top-left corner."""
    return CANVAS_PAD, CANVAS_PAD


# ---------------------------------------------------------------------------
# Sidebar (preset list)
# ---------------------------------------------------------------------------

class SidebarPanel(Frame):
    def __init__(self, master, on_add_callback, **kwargs):
        super().__init__(master, bg=CLR_PANEL, **kwargs)
        self._on_add = on_add_callback
        self._build()

    def _build(self):
        hdr = Label(
            self, text="✈  Luggage Presets",
            bg=CLR_PANEL, fg=CLR_ACCENT,
            font=("Segoe UI", 11, "bold"), anchor=W, padx=10, pady=8,
        )
        hdr.pack(fill=X)

        sep = Frame(self, bg=CLR_GRID, height=1)
        sep.pack(fill=X, padx=10)

        hint = Label(
            self, text="Select a piece, then click  Add →",
            bg=CLR_PANEL, fg=CLR_MUTED,
            font=("Segoe UI", 8), anchor=W, padx=10, pady=4,
        )
        hint.pack(fill=X)

        list_frame = Frame(self, bg=CLR_PANEL)
        list_frame.pack(fill=BOTH, expand=True, padx=8, pady=4)

        scrollbar = Scrollbar(list_frame, orient=VERTICAL, troughcolor=CLR_PANEL)
        scrollbar.pack(side=RIGHT, fill=Y)

        self.listbox = Listbox(
            list_frame,
            bg="#1a1b2e", fg=CLR_TEXT,
            selectbackground=CLR_ACCENT, selectforeground="#ffffff",
            font=("Segoe UI", 9),
            relief="flat", bd=0,
            activestyle="none",
            yscrollcommand=scrollbar.set,
            selectmode=SINGLE,
            highlightthickness=0,
        )
        self.listbox.pack(side=LEFT, fill=BOTH, expand=True)
        scrollbar.config(command=self.listbox.yview)

        for preset in PRESETS:
            self.listbox.insert(END, f"  {preset.label}")

        self.listbox.select_set(0)
        self.listbox.bind("<Double-Button-1>", lambda _e: self._on_add())

        # Volume badge
        self.vol_var = StringVar(value="")
        self.listbox.bind("<<ListboxSelect>>", self._on_select)
        self._on_select()

        vol_lbl = Label(
            self, textvariable=self.vol_var,
            bg=CLR_PANEL, fg=CLR_MUTED,
            font=("Segoe UI", 8, "italic"), anchor=W, padx=12,
        )
        vol_lbl.pack(fill=X)

        sep2 = Frame(self, bg=CLR_GRID, height=1)
        sep2.pack(fill=X, padx=10, pady=4)

        add_btn = Button(
            self, text="＋  Add Suitcase",
            bg=CLR_ACCENT, fg="#ffffff", activebackground="#4a7ad6",
            font=("Segoe UI", 9, "bold"), relief="flat",
            cursor="hand2", bd=0, padx=10, pady=7,
            command=self._on_add,
        )
        add_btn.pack(fill=X, padx=10, pady=(0, 10))

    def _on_select(self, _event=None):
        sel = self.listbox.curselection()
        if sel:
            preset = PRESETS[sel[0]]
            self.vol_var.set(
                f"  Volume: {preset.volume:.0f} cu in  "
                f"({preset.volume / BIN_VOLUME * 100:.1f}% of bin)"
            )

    @property
    def selected_preset(self) -> Optional[SuitcasePreset]:
        sel = self.listbox.curselection()
        return PRESETS[sel[0]] if sel else None


# ---------------------------------------------------------------------------
# Capacity readout bar
# ---------------------------------------------------------------------------

class CapacityBar(Frame):
    def __init__(self, master, **kwargs):
        super().__init__(master, bg=CLR_BG, **kwargs)
        self._build()

    def _build(self):
        Label(
            self, text="BIN CAPACITY", bg=CLR_BG, fg=CLR_MUTED,
            font=("Segoe UI", 8, "bold"), padx=12,
        ).pack(side=LEFT, pady=6)

        self._bar_bg = Frame(self, bg=CLR_PANEL, height=18, width=260)
        self._bar_bg.pack(side=LEFT, padx=4, pady=6)
        self._bar_bg.pack_propagate(False)

        self._bar_fill = Frame(self._bar_bg, bg=CLR_SUCCESS, height=18, width=0)
        self._bar_fill.place(x=0, y=0, height=18)

        self._pct_var = StringVar(value="0%  used")
        Label(
            self, textvariable=self._pct_var,
            bg=CLR_BG, fg=CLR_TEXT,
            font=("Segoe UI", 9, "bold"), padx=6,
        ).pack(side=LEFT)

        self._rem_var = StringVar(value="")
        Label(
            self, textvariable=self._rem_var,
            bg=CLR_BG, fg=CLR_MUTED,
            font=("Segoe UI", 8), padx=4,
        ).pack(side=LEFT)

    def update(self, used_volume: float):
        pct = min(used_volume / BIN_VOLUME, 1.0)
        bar_w = int(pct * 260)
        if pct < 0.60:
            color = CLR_SUCCESS
        elif pct < 0.85:
            color = CLR_WARNING
        else:
            color = CLR_DANGER
        self._bar_fill.config(bg=color)
        self._bar_fill.place(x=0, y=0, width=bar_w, height=18)
        self._pct_var.set(f"{pct*100:.1f}%  used")
        remaining_in = (BIN_VOLUME - used_volume) / BIN_D_IN   # sq-in footprint remaining
        self._rem_var.set(
            f"  |  Remaining: {max(BIN_VOLUME - used_volume, 0):.0f} cu in"
            f"  ({max(100 - pct*100, 0):.1f}% free)"
        )


# ---------------------------------------------------------------------------
# Bin Canvas
# ---------------------------------------------------------------------------

class BinCanvas(Frame):
    def __init__(self, master, on_change_callback, **kwargs):
        super().__init__(master, bg=CLR_BG, **kwargs)
        self._on_change = on_change_callback
        self._items: list[PlacedItem] = []
        self._color_index = 0
        self._drag_state: Optional[dict] = None
        self._selected_item: Optional[PlacedItem] = None
        self._build()

    def _build(self):
        title = Label(
            self, text="Overhead Bin  —  Interior View (22 × 14 in)",
            bg=CLR_BG, fg=CLR_TEXT, font=("Segoe UI", 10, "bold"),
            anchor=W, padx=4, pady=4,
        )
        title.pack(fill=X, padx=10, pady=(8, 0))

        self.canvas = Canvas(
            self,
            width=CANVAS_W, height=CANVAS_H,
            bg=CLR_BG, highlightthickness=0,
        )
        self.canvas.pack(padx=20, pady=8)

        self._draw_static()
        self.canvas.bind("<Button-1>",    self._on_mouse_down)
        self.canvas.bind("<B1-Motion>",   self._on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_mouse_up)

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def _draw_static(self):
        """Draw bin outline and grid; called once then preserved as 'static' tags."""
        ox, oy = bin_origin()
        bw = in_to_px(BIN_W_IN)
        bh = in_to_px(BIN_H_IN)

        # Grid lines (inch marks)
        for col in range(BIN_W_IN + 1):
            x = ox + in_to_px(col)
            self.canvas.create_line(x, oy, x, oy + bh, fill=CLR_GRID, tags="grid")
        for row in range(BIN_H_IN + 1):
            y = oy + in_to_px(row)
            self.canvas.create_line(ox, y, ox + bw, y, fill=CLR_GRID, tags="grid")

        # Bin interior fill
        self.canvas.create_rectangle(
            ox, oy, ox + bw, oy + bh,
            fill=CLR_BIN_FILL, outline="", tags="bin_fill",
        )

        # Dimension labels (top ruler)
        label_font = ("Segoe UI", 7)
        for col in range(0, BIN_W_IN + 1, 2):
            x = ox + in_to_px(col)
            self.canvas.create_text(
                x, oy - 10, text=str(col), fill=CLR_MUTED,
                font=label_font, tags="ruler",
            )
        for row in range(0, BIN_H_IN + 1, 2):
            y = oy + in_to_px(row)
            self.canvas.create_text(
                ox - 14, y, text=str(row), fill=CLR_MUTED,
                font=label_font, tags="ruler",
            )

        # Inch labels
        self.canvas.create_text(
            ox + bw / 2, oy - 20,
            text='← width (in) →', fill=CLR_MUTED,
            font=("Segoe UI", 7, "italic"), tags="ruler",
        )
        self.canvas.create_text(
            ox - 24, oy + bh / 2,
            text='depth\n(in)', fill=CLR_MUTED,
            font=("Segoe UI", 7, "italic"), tags="ruler",
        )

        # Bin outline (on top of fill)
        self.canvas.create_rectangle(
            ox, oy, ox + bw, oy + bh,
            outline=CLR_BIN_EDGE, width=2, tags="bin_outline",
        )

        # Corner radius hint lines
        for corner_x, corner_y in [(ox, oy), (ox + bw, oy), (ox, oy + bh), (ox + bw, oy + bh)]:
            self.canvas.create_oval(
                corner_x - 3, corner_y - 3,
                corner_x + 3, corner_y + 3,
                fill=CLR_BIN_EDGE, outline="", tags="bin_outline",
            )

    def _redraw_items(self):
        """Remove and redraw all placed items (keeps static layers intact)."""
        self.canvas.delete("item")
        for item in self._items:
            self._draw_item(item)
        self._update_selection_highlight()

    def _draw_item(self, item: PlacedItem):
        ox, oy = bin_origin()
        x1 = ox + in_to_px(item.x_in)
        y1 = oy + in_to_px(item.y_in)
        x2 = ox + in_to_px(item.x2_in)
        y2 = oy + in_to_px(item.y2_in)

        # Shadow
        self.canvas.create_rectangle(
            x1 + 3, y1 + 3, x2 + 3, y2 + 3,
            fill="#000000", stipple="gray25", outline="", tags="item",
        )

        # Body
        rid = self.canvas.create_rectangle(
            x1, y1, x2, y2,
            fill=item.color, outline="#ffffff", width=1,
            tags=("item", f"item_{id(item)}"),
        )
        item.canvas_id = rid

        # Label text
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        short = item.preset.name
        dim_txt = f"{item.preset.w_in:.0f}×{item.preset.h_in:.0f}\""
        lid = self.canvas.create_text(
            cx, cy - 6, text=short,
            fill="#ffffff", font=("Segoe UI", 8, "bold"),
            tags=("item", f"label_{id(item)}"),
        )
        item.label_id = lid
        self.canvas.create_text(
            cx, cy + 8, text=dim_txt,
            fill="#cccccc", font=("Segoe UI", 7),
            tags=("item", f"dim_{id(item)}"),
        )

    def _update_selection_highlight(self):
        self.canvas.delete("selection")
        if self._selected_item is not None:
            ox, oy = bin_origin()
            item = self._selected_item
            x1 = ox + in_to_px(item.x_in) - 2
            y1 = oy + in_to_px(item.y_in) - 2
            x2 = ox + in_to_px(item.x2_in) + 2
            y2 = oy + in_to_px(item.y2_in) + 2
            self.canvas.create_rectangle(
                x1, y1, x2, y2,
                outline=CLR_ACCENT2, width=2, dash=(4, 2),
                tags="selection",
            )

    # ------------------------------------------------------------------
    # Drag & drop
    # ------------------------------------------------------------------

    def _item_at(self, cx: float, cy: float) -> Optional[PlacedItem]:
        ox, oy = bin_origin()
        x_in = px_to_in(cx - ox)
        y_in = px_to_in(cy - oy)
        # Hit-test in reverse order (topmost drawn = last in list)
        for item in reversed(self._items):
            if item.x_in <= x_in <= item.x2_in and item.y_in <= y_in <= item.y2_in:
                return item
        return None

    def _on_mouse_down(self, event):
        item = self._item_at(event.x, event.y)
        self._selected_item = item
        if item is not None:
            self._drag_state = {
                "item":      item,
                "start_cx":  event.x,
                "start_cy":  event.y,
                "orig_x_in": item.x_in,
                "orig_y_in": item.y_in,
            }
        self._update_selection_highlight()
        self._on_change()

    def _on_mouse_drag(self, event):
        if self._drag_state is None:
            return
        ds = self._drag_state
        dx_in = px_to_in(event.x - ds["start_cx"])
        dy_in = px_to_in(event.y - ds["start_cy"])
        item = ds["item"]
        new_x = ds["orig_x_in"] + dx_in
        new_y = ds["orig_y_in"] + dy_in
        # Clamp within bin
        new_x = max(0.0, min(new_x, BIN_W_IN - item.preset.w_in))
        new_y = max(0.0, min(new_y, BIN_H_IN - item.preset.h_in))
        item.x_in = new_x
        item.y_in = new_y
        self._redraw_items()

    def _on_mouse_up(self, event):
        if self._drag_state is not None:
            item = self._drag_state["item"]
            # Snap to nearest 0.5-inch grid
            item.x_in = round(item.x_in * 2) / 2
            item.y_in = round(item.y_in * 2) / 2
            # Re-clamp after snap
            item.x_in = max(0.0, min(item.x_in, BIN_W_IN - item.preset.w_in))
            item.y_in = max(0.0, min(item.y_in, BIN_H_IN - item.preset.h_in))
            self._drag_state = None
            self._redraw_items()
            self._on_change()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def add_item(self, preset: SuitcasePreset) -> bool:
        """Place item at first available position. Returns False if it doesn't fit."""
        color = SUITCASE_PALETTE[self._color_index % len(SUITCASE_PALETTE)]

        # Check overall bin size
        if preset.w_in > BIN_W_IN or preset.h_in > BIN_H_IN:
            return False

        # Find a free spot (simple row-scan)
        pos = self._find_free_position(preset)
        if pos is None:
            return False

        self._color_index += 1
        item = PlacedItem(preset=preset, x_in=pos[0], y_in=pos[1], color=color)
        self._items.append(item)
        self._selected_item = item
        self._redraw_items()
        self._on_change()
        return True

    def _find_free_position(self, preset: SuitcasePreset) -> Optional[tuple[float, float]]:
        """Scan grid (0.5-inch steps) for a non-overlapping position."""
        step = 0.5
        y = 0.0
        while y + preset.h_in <= BIN_H_IN:
            x = 0.0
            while x + preset.w_in <= BIN_W_IN:
                candidate = PlacedItem(preset=preset, x_in=x, y_in=y, color="")
                if not self._overlaps_any(candidate):
                    return (x, y)
                x += step
            y += step
        return None

    def _overlaps_any(self, candidate: PlacedItem) -> bool:
        for item in self._items:
            if (candidate.x_in < item.x2_in and candidate.x2_in > item.x_in and
                    candidate.y_in < item.y2_in and candidate.y2_in > item.y_in):
                return True
        return False

    def remove_selected(self) -> bool:
        if self._selected_item is None:
            return False
        self._items.remove(self._selected_item)
        self._selected_item = None
        self._redraw_items()
        self._on_change()
        return True

    def reset(self):
        self._items.clear()
        self._selected_item = None
        self._color_index = 0
        self._redraw_items()
        self._on_change()

    @property
    def items(self) -> list[PlacedItem]:
        return list(self._items)

    @property
    def used_volume(self) -> float:
        return sum(i.preset.volume for i in self._items)

    @property
    def selected_item(self) -> Optional[PlacedItem]:
        return self._selected_item


# ---------------------------------------------------------------------------
# Control Bar
# ---------------------------------------------------------------------------

class ControlBar(Frame):
    def __init__(self, master, callbacks: dict, **kwargs):
        super().__init__(master, bg=CLR_BG, **kwargs)
        self._build(callbacks)

    def _build(self, cb: dict):
        def _btn(text, color, command, side=LEFT):
            b = Button(
                self, text=text, bg=color, fg="#ffffff",
                activebackground=color, font=("Segoe UI", 9, "bold"),
                relief="flat", bd=0, padx=14, pady=7,
                cursor="hand2", command=command,
            )
            b.pack(side=side, padx=5, pady=8)
            return b

        _btn("＋  Add Suitcase",  CLR_ACCENT,   cb["add"])
        self._remove_btn = _btn("✕  Remove Item",  CLR_DANGER,   cb["remove"])
        _btn("↺  Reset Bin",     CLR_WARNING,  cb["reset"])
        _btn("⬇  Export Plan",   CLR_ACCENT2,  cb["export"], side=RIGHT)

        self.info_var = StringVar(value="")
        Label(
            self, textvariable=self.info_var,
            bg=CLR_BG, fg=CLR_MUTED, font=("Segoe UI", 8, "italic"),
        ).pack(side=LEFT, padx=10)

    def set_info(self, text: str, color: str = CLR_MUTED):
        self.info_var.set(text)


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def export_packing_plan(items: list[PlacedItem], parent):
    if not items:
        messagebox.showinfo("Export", "No items to export.", parent=parent)
        return

    path = filedialog.asksaveasfilename(
        defaultextension=".json",
        filetypes=[("JSON file", "*.json"), ("Text file", "*.txt"), ("All files", "*.*")],
        initialfile=f"packing_plan_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        title="Export Packing Plan",
        parent=parent,
    )
    if not path:
        return

    used_vol   = sum(i.preset.volume for i in items)
    pct_used   = used_vol / BIN_VOLUME * 100

    plan = {
        "generated":    datetime.now().isoformat(),
        "bin": {
            "width_in":  BIN_W_IN,
            "height_in": BIN_H_IN,
            "depth_in":  BIN_D_IN,
            "volume_cu_in": BIN_VOLUME,
        },
        "summary": {
            "items_count":    len(items),
            "used_volume_cu_in": round(used_vol, 2),
            "pct_capacity_used": round(pct_used, 1),
            "remaining_cu_in":   round(max(BIN_VOLUME - used_vol, 0), 2),
        },
        "items": [i.to_dict() for i in items],
    }

    if path.endswith(".txt"):
        lines = [
            "=" * 50,
            "  CABIN BIN PACKING PLAN",
            f"  Generated: {plan['generated']}",
            "=" * 50,
            f"  Bin:  {BIN_W_IN}\" W × {BIN_H_IN}\" H × {BIN_D_IN}\" D  ({BIN_VOLUME} cu in)",
            f"  Used: {used_vol:.0f} cu in  ({pct_used:.1f}% capacity)",
            f"  Free: {max(BIN_VOLUME - used_vol, 0):.0f} cu in",
            "",
            f"  {'#':<4} {'Name':<22} {'W':>5} {'H':>5} {'D':>5} {'Vol':>7}  {'Position':>16}",
            "  " + "-" * 72,
        ]
        for idx, item in enumerate(items, 1):
            p = item.preset
            lines.append(
                f"  {idx:<4} {p.name:<22} {p.w_in:>4.0f}\" {p.h_in:>4.0f}\" {p.d_in:>4.0f}\""
                f" {p.volume:>6.0f}  x={item.x_in:.1f}\" y={item.y_in:.1f}\""
            )
        lines += ["", "=" * 50]
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    else:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(plan, f, indent=2)

    messagebox.showinfo("Export", f"Packing plan saved to:\n{path}", parent=parent)


# ---------------------------------------------------------------------------
# Main Application Window
# ---------------------------------------------------------------------------

class CabinBinPackerApp(Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry(f"{APP_W}x{APP_H}")
        self.resizable(False, False)
        self.configure(bg=CLR_BG)
        try:
            self.iconbitmap(default="")   # suppress Tk feather icon on some platforms
        except Exception:
            pass
        self._build_ui()
        self._refresh()

    def _build_ui(self):
        # ── Top title bar ──────────────────────────────────────────────
        title_bar = Frame(self, bg=CLR_PANEL, height=44)
        title_bar.pack(fill=X)
        title_bar.pack_propagate(False)

        Label(
            title_bar, text="✈  Cabin Bin Space Packer",
            bg=CLR_PANEL, fg=CLR_TEXT,
            font=("Segoe UI", 13, "bold"), padx=16,
        ).pack(side=LEFT, pady=6)

        Label(
            title_bar,
            text=f"Bin interior: {BIN_W_IN}\" W × {BIN_H_IN}\" H × {BIN_D_IN}\" D  |  {BIN_VOLUME} cu in total",
            bg=CLR_PANEL, fg=CLR_MUTED,
            font=("Segoe UI", 8), padx=12,
        ).pack(side=RIGHT, pady=6)

        # ── Body (sidebar + canvas) ─────────────────────────────────────
        body = Frame(self, bg=CLR_BG)
        body.pack(fill=BOTH, expand=True)

        self.sidebar = SidebarPanel(
            body, on_add_callback=self._add_suitcase,
            width=220,
        )
        self.sidebar.pack(side=LEFT, fill=Y, padx=(0, 1))

        right_col = Frame(body, bg=CLR_BG)
        right_col.pack(side=LEFT, fill=BOTH, expand=True)

        # Bin canvas
        self.bin_canvas = BinCanvas(
            right_col, on_change_callback=self._refresh,
        )
        self.bin_canvas.pack(fill=BOTH, expand=True)

        # Capacity bar
        self.cap_bar = CapacityBar(right_col)
        self.cap_bar.pack(fill=X)

        # Control bar
        self.ctrl_bar = ControlBar(
            right_col,
            callbacks={
                "add":    self._add_suitcase,
                "remove": self._remove_item,
                "reset":  self._reset_bin,
                "export": self._export,
            },
        )
        self.ctrl_bar.pack(fill=X)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _add_suitcase(self):
        preset = self.sidebar.selected_preset
        if preset is None:
            self.ctrl_bar.set_info("⚠  Select a luggage type first.")
            return
        if preset.w_in > BIN_W_IN or preset.h_in > BIN_H_IN:
            messagebox.showwarning(
                "Too Large",
                f'"{preset.name}" ({preset.w_in}×{preset.h_in}") '
                f'exceeds bin dimensions ({BIN_W_IN}×{BIN_H_IN}").',
                parent=self,
            )
            return
        placed = self.bin_canvas.add_item(preset)
        if not placed:
            messagebox.showwarning(
                "No Space",
                f'Not enough room in the bin for "{preset.name}".\n'
                "Try removing or repositioning existing items.",
                parent=self,
            )
        else:
            self.ctrl_bar.set_info(f'Added: {preset.name}')

    def _remove_item(self):
        removed = self.bin_canvas.remove_selected()
        if not removed:
            self.ctrl_bar.set_info("⚠  Click an item on the canvas to select it first.")
        else:
            self.ctrl_bar.set_info("Item removed.")

    def _reset_bin(self):
        if self.bin_canvas.items:
            if not messagebox.askyesno("Reset Bin", "Clear all items from the bin?", parent=self):
                return
        self.bin_canvas.reset()
        self.ctrl_bar.set_info("Bin cleared.")

    def _export(self):
        export_packing_plan(self.bin_canvas.items, parent=self)

    def _refresh(self):
        self.cap_bar.update(self.bin_canvas.used_volume)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app = CabinBinPackerApp()
    app.mainloop()
