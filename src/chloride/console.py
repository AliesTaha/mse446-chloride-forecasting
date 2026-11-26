"""Small, readable terminal summaries; JSON receipts retain full precision."""


def print_scores(title, metrics):
    """Display concentration-error metrics without changing stored values."""
    labels = {name: name.replace("_", " ") for name in metrics}
    width = max([22, *(len(label) for label in labels.values())])
    print(f"\n{title}")
    print(f"{'Model':<{width}} {'MAE (mg/L)':>12} {'RMSE (mg/L)':>13}")
    for name, values in metrics.items():
        print(f"{labels[name]:<{width}} {values['mae']:>12.3f} {values['rmse']:>13.3f}")
    print(flush=True)
