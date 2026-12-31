"""Logistic regression for failure probability, trained on SYNTHETIC degradation data.

It shows the technique only. It has not been validated on real machines.
Retrain with: python model.py
"""
import json
import math
import os
import random

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model.json")
CENTRE = (65.0, 4.0, 5.5)
SCALE = (15.0, 3.0, 1.5)


def features(temperature, vibration, pressure):
    return [1.0, *((v - c) / s for v, c, s in zip((temperature, vibration, pressure), CENTRE, SCALE))]


def sigmoid(z):
    return 1 / (1 + math.exp(-max(-30, min(30, z))))


def synthetic(n, seed):
    rng = random.Random(seed)
    for _ in range(n):
        wear = rng.random()
        x = (rng.gauss(62 + 30 * wear, 5), rng.gauss(3 + 7 * wear, 1), rng.gauss(5.3 + 2 * wear, 0.5))
        yield features(*x), int(rng.random() < sigmoid(14 * (wear - 0.7)))


def train(epochs=300, rate=0.5):
    data = list(synthetic(2000, 1))
    weights = [0.0] * 4
    for _ in range(epochs):
        grad = [0.0] * 4
        for x, y in data:
            error = sigmoid(sum(w * v for w, v in zip(weights, x))) - y
            grad = [g + error * v for g, v in zip(grad, x)]
        weights = [w - rate * g / len(data) for w, g in zip(weights, grad)]
    test = list(synthetic(1000, 2))
    correct = sum((sigmoid(sum(w * v for w, v in zip(weights, x))) >= 0.5) == y for x, y in test)
    return {"weights": weights, "synthetic_test_accuracy": correct / len(test)}


def probability(temperature, vibration, pressure):
    with open(PATH) as f:
        weights = json.load(f)["weights"]
    return sigmoid(sum(w * v for w, v in zip(weights, features(temperature, vibration, pressure))))


if __name__ == "__main__":
    result = train()
    with open(PATH, "w") as f:
        json.dump(result, f, indent=1)
    print("synthetic test accuracy:", result["synthetic_test_accuracy"])
