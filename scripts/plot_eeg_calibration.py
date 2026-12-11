"""Plot aggregate calibration coordinates from stdin with Matplotlib."""
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    data = json.load(sys.stdin)
    strata = [s for s in data["strata"] if "models" in s]
    fig, axes = plt.subplots(2, 4, figsize=(14, 7), sharex=True, sharey=True, layout="constrained")
    colors = {"age": "#7a3d12", "eeg_logistic": "#0072B2", "age_eeg_logistic": "#009E73",
              "eeg_forest": "#CC79A7", "age_eeg_forest": "#D55E00", "eeg_svm_sigmoid": "#545454"}
    for ax, s in zip(axes.flat, strata):
        ax.plot([0, 1], [0, 1], "--", color="0.65", linewidth=1)
        for name, color in colors.items():
            points = [(pred, obs) for _, n, pred, obs in s["models"][name]["curve"] if n >= 5]
            if points:
                ax.plot(*zip(*points), marker="o", markersize=4, color=color,
                        label=name.replace("_", " "), linewidth=1.2)
        ax.set_title(f"{s['condition']}\n{s['device']} · {s['rate']} Hz", fontsize=9)
        ax.set(xlim=(0, 1), ylim=(0, 1), xticks=(0, .5, 1), yticks=(0, .5, 1))
        ax.grid(alpha=.25)
    for ax in list(axes.flat)[len(strata):]:
        ax.set_axis_off()
    handles, labels = {}, []
    for ax in axes.flat:
        for handle, label in zip(*ax.get_legend_handles_labels()):
            handles.setdefault(label, handle)
    labels = list(handles)
    fig.legend([handles[k] for k in labels], labels, loc="outside lower center", ncol=3)
    fig.supxlabel("Mean predicted probability within bin")
    fig.supylabel("Observed positive assessment fraction")
    fig.suptitle("BALLADEER reliability curves · held-out participants · bins with n ≥ 5")
    fig.savefig(Path(sys.argv[1]), dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
