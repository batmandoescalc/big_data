"""Measure signed FM error on twenty independently seeded sets of user IDs."""
import random
from statistics import mean

from streaming import FlajoletMartin


def trial(seed):
    """Keep the hashes fixed and change the keys, since order cannot affect FM."""
    users = random.Random(seed).sample(range(10**9), 1000)
    sketch = FlajoletMartin(128)
    for user in users:
        sketch.add(f"user-{user}")
    return 100 * (sketch.estimate() / len(users) - 1)


if __name__ == "__main__":
    errors = [trial(seed) for seed in range(20)]
    print(f"Mean signed error {mean(errors):+.2f}%, range {min(errors):+.2f}% to {max(errors):+.2f}%")
