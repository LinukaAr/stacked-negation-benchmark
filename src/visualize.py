"""Regenerate both summaries and all four figures from the published JSONLs."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

from .constraints import MODELS
from .evaluate import RESULTS, summarize, write_summary

COLORS = {"qwen2.5:3b": "#0072B2", "llama3.2:3b": "#C05000", "gemma3:4b": "#007E65"}
LABELS = {"case": "Lowercase", "digits": "No digits", "length": "Word limit",
          "lines": "Single line", "bang": "No !"}
INK = "#192D42"


def canvas(title, subtitle, height=4.7):
    fig, ax = plt.subplots(figsize=(8.6, height))
    fig.subplots_adjust(left=0.13, right=0.96, bottom=0.18, top=0.75)
    fig.text(0.055, 0.93, title, fontsize=19, weight="bold", color=INK, va="top")
    fig.text(0.056, 0.83, subtitle, fontsize=10, color="#405568", va="top")
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["bottom", "left"]].set_color("#A9B6C0")
    ax.tick_params(length=0, pad=7, colors=INK)
    ax.set_axisbelow(True)
    return fig, ax


def percent_axis(ax, axis):
    getattr(ax, f"set_{axis}lim")(0, 100)
    getattr(ax, f"set_{axis}ticks")(range(0, 101, 20))
    getattr(ax, f"{axis}axis").set_major_formatter(PercentFormatter(100, decimals=0))
    ax.grid(axis=axis, color="#DEE5EA", linewidth=0.8)


def stacking(report):
    models = report["models"]
    subtitle = "Ten replies per model at each level."
    if len(models) > 1:
        subtitle += " Markers are offset horizontally to show ties."
    fig, ax = canvas("Constraint stacking vs compliance",
                     subtitle, 5.2)
    fig.subplots_adjust(bottom=0.24)
    for i, model in enumerate(models):
        name = MODELS[model]
        offset = 0.08 * (i - (len(models) - 1) / 2)
        marker, style = [("o", "-"), ("s", "--"), ("^", "-.")][i]
        rows = report["models"][model]["by_level"]
        ax.plot([r["level"] + offset for r in rows], [r["hsr_percent"] for r in rows],
                marker=marker, linestyle=style, markersize=7, linewidth=2,
                color=COLORS[model], label=name, markeredgecolor="white", markeredgewidth=0.7)
    percent_axis(ax, "y")
    ax.set(xticks=range(1, 6), xlim=(0.75, 5.25), xlabel="Number of negative constraints",
           ylabel="Hard Satisfaction Rate")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=3, frameon=False)
    return fig


def performance(report):
    fig, ax = canvas("Overall model performance", "Hard Satisfaction Rate across all 50 replies per model.")
    fig.subplots_adjust(left=0.22)
    models = report["models"]
    values = [result["overall"]["hsr_percent"] for result in models.values()]
    bars = ax.barh([MODELS[m] for m in models], values, color=[COLORS[m] for m in models], height=0.53)
    ax.bar_label(bars, labels=[f"{v:g}%" for v in values], padding=7, weight="bold", color=INK)
    ax.invert_yaxis()
    percent_axis(ax, "x")
    ax.set_xlabel("Hard Satisfaction Rate")
    return fig


def heatmap(report):
    fig, ax = canvas("Constraint failures by model",
                     "Share of replies failing a rule among those where that rule was active.", 4.6)
    fig.subplots_adjust(left=0.21, right=0.97, bottom=0.24, top=0.73)
    models = report["models"]
    cells = [[result["constraint_failures"][rule]["percent"] for rule in LABELS] for result in models.values()]
    image = ax.imshow(cells, cmap="Blues", vmin=0, vmax=100, aspect="auto")
    for y, row in enumerate(cells):
        for x, value in enumerate(row):
            ax.text(x, y, f"{value:.1f}%", ha="center", va="center", weight="bold",
                    color="white" if value >= 55 else INK)
    ax.set(xticks=range(len(LABELS)), xticklabels=LABELS.values(),
           yticks=range(len(models)), yticklabels=[MODELS[m] for m in models])
    ax.spines[:].set_visible(False)
    for label, model in zip(ax.get_yticklabels(), models):
        label.set_color(COLORS[model])
    bar = fig.colorbar(image, ax=ax, orientation="horizontal", fraction=0.075, pad=0.29, aspect=36)
    bar.outline.set_visible(False)
    bar.set_ticks([0, 25, 50, 75, 100], labels=["0%", "25%", "50%", "75%", "100%"])
    return fig


def by_constraint(report):
    fig, ax = canvas("Individual constraint failures",
                     "Each label gives the failed and applicable counts across the evaluated replies.")
    fig.subplots_adjust(left=0.19)
    rules = sorted(LABELS, key=lambda k: -report["constraint_failures"][k]["percent"])
    counts = [report["constraint_failures"][k] for k in rules]
    bars = ax.barh([LABELS[k] for k in rules], [r["percent"] for r in counts],
                   color="#44647B", height=0.54)
    ax.bar_label(bars, labels=[f"{r['percent']:.1f}%   ({r['failed']}/{r['applicable']})" for r in counts],
                 padding=7, color=INK)
    ax.invert_yaxis()
    percent_axis(ax, "x")
    ax.set_xlabel("Failure rate among applicable replies")
    return fig


FIGURES = {"stacking": stacking, "overall": performance, "heatmap": heatmap, "constraint_failures": by_constraint}


def write_figures(report, directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, draw in FIGURES.items():
        fig = draw(report)
        fig.savefig(directory / (name + ".png"), dpi=300, facecolor="white")
        plt.close(fig)


def main():
    report = summarize()
    write_summary(report)
    write_figures(report, RESULTS / "figures")


if __name__ == "__main__":
    main()
