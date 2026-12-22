"""Two pictures for the README: what a name search finds, and the week compared with the obvious one."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, SOFT, BLUE, GOLD, GREY = "#1b2140", "#5d6480", "#1f3fa8", "#e08a00", "#c3c8d6"


def draw(folder: Path, summary: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    found = summary["name_search"]
    fig, ax = plt.subplots(figsize=(8, 1.9))
    left = 0
    for count, colour, label, ink in (
        (found["credit_societies"], GREY, "credit societies", INK),
        (found["places"] - found["credit_societies"], GOLD, "other", INK),
    ):
        ax.barh([0], [count], left=left, color=colour, height=0.5, edgecolor="white", linewidth=2)
        ax.text(left + count / 2, 0, f"{count}\n{label}", ha="center", va="center", color=ink)
        left += count
    ax.set_title(f"The {found['places']} places in Delhi with “thrift” in their name", loc="left", color=INK)
    ax.axis("off")
    fig.savefig(folder / "name_search.png", dpi=130, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    weeks = [
        ("Famous markets, days ignored", "famous", GREY),
        ("Same markets, right days", "famous_right_days", GREY),
        ("Planned week", "plan", BLUE),
    ]
    fig, ax = plt.subplots(figsize=(8, 2.6))
    for i, (_, key, colour) in enumerate(weeks):
        value = summary[key]["signups"]
        ax.barh(i, value, color=colour, height=0.6)
        ax.text(value + 0.12, i, f"{value:.1f}", va="center", color=INK)
    ax.set_yticks(range(len(weeks)), [w[0] for w in weeks])
    ax.invert_yaxis()
    ax.set_xticks([])
    ax.spines[["top", "right", "bottom"]].set_visible(False)
    ax.tick_params(length=0, labelcolor=INK)
    ax.set_title("Expected sign-ups in one week, under the assumed chances", loc="left", color=INK)
    fig.savefig(folder / "weeks.png", dpi=130, bbox_inches="tight", facecolor="white")
    plt.close(fig)
