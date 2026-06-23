"""Visualisation of the pursuit (assignment §6/§11: a GUI showing real-time
agent movement, plus screenshots/GIF for the README).

Matplotlib is used when available to render PNG frames and assemble an animated
GIF. When it is not installed the visualiser degrades to an ASCII board that is
printed live and saved to a text file — so the run is always observable.

Legend:  C = cop   T = thief   X = barrier   . = empty   ! = capture cell
"""
from __future__ import annotations

import os
from typing import Any

try:  # optional dependency
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    _HAVE_MPL = True
except Exception:  # noqa: BLE001
    _HAVE_MPL = False


def render_ascii(rows: int, cols: int, cop, thief, barriers) -> str:
    barset = {tuple(b) for b in barriers}
    cop = tuple(cop)
    thief = tuple(thief)
    lines = []
    for r in range(rows):
        row = []
        for c in range(cols):
            cell = (r, c)
            if cell == cop and cell == thief:
                row.append("!")
            elif cell == cop:
                row.append("C")
            elif cell == thief:
                row.append("T")
            elif cell in barset:
                row.append("X")
            else:
                row.append(".")
        lines.append(" ".join(row))
    return "\n".join(lines)


class Recorder:
    """Collects board frames during a series for later rendering."""

    def __init__(self, cfg: dict[str, Any], live: bool = False):
        self.rows, self.cols = cfg["grid_size"]
        self.live = live
        self.frames: list[dict[str, Any]] = []

    def on_turn(self, state, turn_rec: dict[str, Any]) -> None:
        frame = {
            "cop": tuple(state.cop),
            "thief": tuple(state.thief),
            "barriers": [tuple(b) for b in state.barriers],
            "label": f"sub-move {turn_rec['move_index']} • {turn_rec['actor']} "
                     f"{turn_rec['action']}",
            "message": turn_rec.get("message", ""),
        }
        self.frames.append(frame)
        if self.live:
            print("\n" + frame["label"])
            print(render_ascii(self.rows, self.cols, frame["cop"], frame["thief"], frame["barriers"]))
            if frame["message"]:
                print(f"  💬 {turn_rec['actor']}: {frame['message']}")

    # -- outputs --------------------------------------------------------
    def save_ascii(self, path: str, max_frames: int = 60) -> str:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            for frame in self.frames[:max_frames]:
                fh.write(frame["label"] + "\n")
                fh.write(render_ascii(self.rows, self.cols, frame["cop"],
                                      frame["thief"], frame["barriers"]) + "\n")
                if frame["message"]:
                    fh.write(f"  msg: {frame['message']}\n")
                fh.write("\n")
        return path

    def save_gif(self, path: str, fps: int = 2, max_frames: int = 120) -> str | None:
        if not _HAVE_MPL:
            return None
        try:
            from matplotlib.animation import FuncAnimation, PillowWriter
        except Exception:  # noqa: BLE001
            return None
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        frames = self.frames[:max_frames]
        fig, ax = plt.subplots(figsize=(4, 4))

        def draw(i):
            ax.clear()
            f = frames[i]
            ax.set_xlim(-0.5, self.cols - 0.5)
            ax.set_ylim(-0.5, self.rows - 0.5)
            ax.set_xticks(range(self.cols))
            ax.set_yticks(range(self.rows))
            ax.grid(True)
            ax.set_aspect("equal")
            ax.invert_yaxis()
            for (br, bc) in f["barriers"]:
                ax.add_patch(Rectangle((bc - 0.5, br - 0.5), 1, 1, color="black"))
            ax.scatter([f["cop"][1]], [f["cop"][0]], s=400, c="blue", marker="o", label="cop")
            ax.scatter([f["thief"][1]], [f["thief"][0]], s=300, c="red", marker="X", label="thief")
            ax.set_title(f["label"], fontsize=8)
            ax.legend(loc="upper right", fontsize=6)

        anim = FuncAnimation(fig, draw, frames=len(frames), interval=1000 / fps)
        anim.save(path, writer=PillowWriter(fps=fps))
        plt.close(fig)
        return path

    def save_png(self, path: str, index: int = -1) -> str | None:
        if not _HAVE_MPL or not self.frames:
            return None
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        f = self.frames[index]
        fig, ax = plt.subplots(figsize=(4, 4))
        ax.set_xlim(-0.5, self.cols - 0.5)
        ax.set_ylim(-0.5, self.rows - 0.5)
        ax.set_xticks(range(self.cols))
        ax.set_yticks(range(self.rows))
        ax.grid(True)
        ax.set_aspect("equal")
        ax.invert_yaxis()
        for (br, bc) in f["barriers"]:
            ax.add_patch(Rectangle((bc - 0.5, br - 0.5), 1, 1, color="black"))
        ax.scatter([f["cop"][1]], [f["cop"][0]], s=400, c="blue", marker="o", label="cop")
        ax.scatter([f["thief"][1]], [f["thief"][0]], s=300, c="red", marker="X", label="thief")
        ax.set_title(f["label"], fontsize=8)
        ax.legend(loc="upper right", fontsize=6)
        fig.savefig(path, dpi=120)
        plt.close(fig)
        return path
