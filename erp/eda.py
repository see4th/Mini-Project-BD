import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns


def inspect_numeric(values):
    q1, q3 = np.quantile(values, [0.25, 0.75])
    spread = 1.5 * (q3 - q1)
    return values[(values < q1 - spread) | (values > q3 + spread)]


def histogram(values):
    fig, ax = plt.subplots(figsize=(7, 2.8), layout="constrained")
    sns.histplot(values, bins=24, color="#168675", ax=ax)
    sns.despine(ax=ax)
    plt.close(fig)
    return fig
