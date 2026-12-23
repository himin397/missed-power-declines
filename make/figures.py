"""Draw the figures from the tables in results/. Every series is told apart by marker, line style or fill as well as by grey level, so the figures read without colour.
Usage: python -I make/figures.py
"""
import csv
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(HERE, "make"))
import grid

RES, FIG = os.path.join(HERE, "results"), os.path.join(HERE, "figures")
FARMS = {"Hill": ("Hill of Towie", "o", "-", "#111111"), "Pen": ("Penmanshiel", "s", "--", "#555555"), "Kel": ("Kelmarsh", "^", "-.", "#777777"), "Ama": ("Princess Amalia (offshore)", "D", ":", "#222222")}
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#e4e4e4", "grid.linewidth": .8, "axes.axisbelow": True, "svg.fonttype": "none", "figure.dpi": 150})


def save(fig, name):
    fig.savefig(os.path.join(FIG, name + ".png"), bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(name)


def rows(name):
    with open(os.path.join(RES, name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def sizes(S):
    """Share of windows with an alarm when a decline is injected at the start of the window (windows that had an alarm anyway are included)"""
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for s, (name, mark, line, grey) in FARMS.items():
        v = S["detection_from_window_start"][s]
        x = [0, 1, 2, 3, 5]
        ax.plot(x, [100 * v["alarms"][f"{k}%"] / v["judged"] for k in x], marker=mark, ls=line, color=grey, ms=6, lw=1.6, mfc="white" if s in ("Pen", "Ama") else grey, label=f"{name} (n = {v['judged']})")
    ax.axhline(80, color="#999999", lw=1)
    ax.text(.05, 81.5, "80 %", color="#666666", fontsize=9)
    ax.set(xlabel="Injected decline of below-rated power (%)", ylabel="Windows with an alarm (%)", ylim=(-2, 103), xticks=[0, 1, 2, 3, 5])
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    save(fig, "fig1_detection_by_size")


def onset():
    """Share of the watched time from which a 3 % decline of 365 days is found, by the quarter in which it starts. Every onset day counts with the length of time it stands for, as in the text"""
    best = {(r["farm"], r["turbine"], r["onset_day"]): (int(r["found_if_lasting_365_days"]), float(r["years_represented"])) for r in rows("onset_found.csv") if abs(float(r["decline"]) - .03) < 1e-9}
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 4.6), sharey=True)
    for ax, (s, (name, mark, line, grey)) in zip(axes.flat, FARMS.items()):
        farm, by = name.replace(" (offshore)", ""), {}
        for (f, _, d), one in best.items():
            if f == farm:
                m = int(d[:4]) * 12 + int(d[5:7]) - 1
                by.setdefault(m // 3, []).append(one)
        x = sorted(by)
        ax.bar([k / 4 for k in x], [100 * sum(h * w for h, w in by[k]) / sum(w for _, w in by[k]) for k in x], width=.21, color="#8a8a8a", edgecolor="#222222", lw=.8)
        ax.set_title(name, fontsize=10, loc="left")
        ax.set_ylim(0, 100)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True, nbins=6))
    for ax in axes[:, 0]:
        ax.set_ylabel("Found (%)")
    for ax in axes[1]:
        ax.set_xlabel("Quarter in which the decline starts")
    fig.tight_layout()
    save(fig, "fig2_found_by_onset")


def limits(S):
    """95 % upper limits: all farms, the onshore farms, and each farm"""
    v = S["sizes"]["3%"]["limits"]
    items = [("Three onshore farms", v["onshore"], "main"), ("Four farms, weighted average", v["all"], "main")] + [(FARMS[s][0], v[s], "farm") for s in FARMS]
    fig, ax = plt.subplots(figsize=(6.8, 3.4))
    for k, (name, q, kind) in enumerate(items):
        y, lim = len(items) - k, q["limit"]
        ax.plot([0, lim], [y, y], color="#333333" if kind == "main" else "#888888", lw=3.2 if kind == "main" else 1.6, ls="-" if kind != "out" else (0, (4, 2)), solid_capstyle="butt")
        ax.plot([lim], [y], marker="|", ms=14, mew=2.4, color="#111111")
        ax.plot([q["point_value"]], [y], marker="o", ms=5.5, color="#111111", mfc="white")
        ax.text(lim, y + .18, f" {lim:.2f}" if lim >= .1 else f" {lim:.3f}", fontsize=9, va="bottom")
    ax.set_yticks([len(items) - k for k in range(len(items))], [i[0] for i in items])
    ax.set_xlim(0, None)
    ax.set_ylim(.4, len(items) + .9)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Injected 3 % declines of 365 days per turbine and year\n(bar end = model-based one-sided 95 % upper limit, open circle = alarms / sensitive years)")
    save(fig, "fig3_upper_limits")


def length_and_size():
    """95 % upper limits by length (x) and size (line) of the injected decline"""
    N = grid.nested()["limits"]
    days, names = list(grid.LENGTHS.values()), ["91 days", "182 days", "365 days", "end of\nrecord"]
    marks = {"2%": ("o", "-", "#111111", "white"), "3%": ("s", "-", "#111111", "#111111"), "5%": ("^", "--", "#555555", "white"), "10%": ("D", ":", "#555555", "#555555")}
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 4.0), sharey=True)
    for ax, (g, title) in zip(axes, (("onshore", "Three onshore farms"), ("all", "Four farms, weighted average"))):
        for d, (mark, line, grey, fill) in marks.items():
            ax.plot(range(4), [N[d][k][g]["limit"] for k in days], marker=mark, ls=line, color=grey, mfc=fill, ms=6.5, lw=1.6, label=f"{d[:-1]} % decline")
        ax.set_yscale("log")
        ax.set_ylim(.04, 1.2)
        ax.set_yticks([.05, .1, .2, .5, 1], ["0.05", "0.1", "0.2", "0.5", "1"])
        ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
        ax.set_xticks(range(4), names)
        ax.set_title(title, fontsize=10, loc="left")
        ax.set_xlabel("Length of the injected decline")
    axes[0].set_ylabel("Model-based one-sided 95 % upper limit\n(per turbine and year, log scale)")
    axes[1].legend(frameon=False, fontsize=9, loc="upper right")
    fig.tight_layout()
    save(fig, "fig4_limits_by_length_and_size")


def main():
    os.makedirs(FIG, exist_ok=True)
    S = json.load(open(os.path.join(RES, "summary.json"), encoding="utf-8"))
    sizes(S)
    onset()
    limits(S)
    length_and_size()


if __name__ == "__main__":
    main()
