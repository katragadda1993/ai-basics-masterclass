#!/usr/bin/env python3
"""Session 024: toy pairwise reward modeling and Direct Preference Optimization.

This CPU-friendly lab uses synthetic response features and prompt-wise splits.
It demonstrates Bradley-Terry reward modeling and the DPO log-ratio objective.
It is NOT a language model, a human-preference dataset, or a production alignment recipe.
"""
from __future__ import annotations

import argparse
import itertools
import math
import random
import tempfile
from pathlib import Path

import torch
import torch.nn.functional as F

SEED = 24024
N_PROMPTS = 80
N_RESPONSES = 4
FEATURE_DIM = 4
BETA = 0.2
STEPS = 500
LR = 0.03


def set_seed(seed: int = SEED) -> None:
    random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def make_preferences(device: torch.device):
    """Generate noisy pairwise choices; split by prompt to prevent leakage."""
    generator = torch.Generator(device="cpu").manual_seed(SEED)
    features = torch.randn(
        N_PROMPTS, N_RESPONSES, FEATURE_DIM, generator=generator
    ).to(device)
    latent_quality = torch.tensor(
        [1.4, 1.0, 0.5, -1.7], dtype=torch.float32, device=device
    )
    rows = []
    for prompt_id in range(N_PROMPTS):
        for left, right in itertools.combinations(range(N_RESPONSES), 2):
            utility_delta = (
                features[prompt_id, left] - features[prompt_id, right]
            ) @ latent_quality
            p_left_wins = torch.sigmoid(utility_delta)
            left_wins = bool(torch.rand((), generator=generator) < p_left_wins.cpu())
            chosen, rejected = (
                (left, right) if left_wins else (right, left)
            )
            rows.append((prompt_id, chosen, rejected))

    # Split by prompt, never by individual pair from the same prompt.
    train = [row for row in rows if row[0] < 56]
    validation = [row for row in rows if 56 <= row[0] < 68]
    test = [row for row in rows if row[0] >= 68]
    return features, train, validation, test


def pair_logps(
    policy_scores: torch.Tensor,
    reference_scores: torch.Tensor,
    features: torch.Tensor,
    rows: list[tuple[int, int, int]],
):
    """Return chosen/rejected policy and reference log-probabilities."""
    chosen_policy, rejected_policy = [], []
    chosen_ref, rejected_ref = [], []
    for prompt_id, chosen_id, rejected_id in rows:
        policy_logp = F.log_softmax(features[prompt_id] @ policy_scores, dim=0)
        ref_logp = F.log_softmax(features[prompt_id] @ reference_scores, dim=0)
        chosen_policy.append(policy_logp[chosen_id])
        rejected_policy.append(policy_logp[rejected_id])
        chosen_ref.append(ref_logp[chosen_id])
        rejected_ref.append(ref_logp[rejected_id])
    return tuple(torch.stack(x) for x in (
        chosen_policy, rejected_policy, chosen_ref, rejected_ref
    ))


def dpo_loss(
    policy_scores: torch.Tensor,
    reference_scores: torch.Tensor,
    features: torch.Tensor,
    rows: list[tuple[int, int, int]],
    beta: float = BETA,
):
    chosen_pi, rejected_pi, chosen_ref, rejected_ref = pair_logps(
        policy_scores, reference_scores, features, rows
    )
    chosen_logratio = chosen_pi - chosen_ref
    rejected_logratio = rejected_pi - rejected_ref
    logits = beta * (chosen_logratio - rejected_logratio)
    return -F.logsigmoid(logits).mean()


def preference_accuracy(
    scores: torch.Tensor,
    features: torch.Tensor,
    rows: list[tuple[int, int, int]],
) -> float:
    margins = torch.stack([
        (features[prompt_id] @ scores)[chosen_id]
        - (features[prompt_id] @ scores)[rejected_id]
        for prompt_id, chosen_id, rejected_id in rows
    ])
    return float((margins > 0).float().mean().detach())


def reward_model_loss(
    reward_weights: torch.Tensor,
    features: torch.Tensor,
    rows: list[tuple[int, int, int]],
):
    margins = torch.stack([
        (features[prompt_id, chosen_id] - features[prompt_id, rejected_id])
        @ reward_weights
        for prompt_id, chosen_id, rejected_id in rows
    ])
    return -F.logsigmoid(margins).mean()


def mean_policy_kl(
    policy_scores: torch.Tensor,
    reference_scores: torch.Tensor,
    features: torch.Tensor,
    prompt_ids: range,
) -> float:
    values = []
    for prompt_id in prompt_ids:
        logp = F.log_softmax(features[prompt_id] @ policy_scores, dim=0)
        logref = F.log_softmax(features[prompt_id] @ reference_scores, dim=0)
        prob = logp.exp()
        values.append((prob * (logp - logref)).sum())
    return float(torch.stack(values).mean().detach())


def preference_disagreement_rate(features: torch.Tensor) -> float:
    """Estimate two annotators' disagreement on the same synthetic pair."""
    latent = torch.tensor([1.4, 1.0, 0.5, -1.7], device=features.device)
    gen = torch.Generator(device="cpu").manual_seed(SEED + 1)
    disagreements = []
    for prompt_id in range(20):
        for left, right in itertools.combinations(range(N_RESPONSES), 2):
            delta = (features[prompt_id, left] - features[prompt_id, right]) @ latent
            p = torch.sigmoid(delta).cpu()
            a = bool(torch.rand((), generator=gen) < p)
            b = bool(torch.rand((), generator=gen) < p)
            disagreements.append(a != b)
    return sum(disagreements) / len(disagreements)


def train(device: torch.device):
    set_seed()
    features, train_rows, val_rows, test_rows = make_preferences(device)

    # Frozen SFT-like reference policy; policy starts exactly at reference.
    reference_scores = torch.tensor(
        [0.1, -0.1, 0.0, 0.1], dtype=torch.float32, device=device
    )
    policy_scores = torch.nn.Parameter(reference_scores.clone())
    optimizer = torch.optim.Adam([policy_scores], lr=LR)

    initial_test_accuracy = preference_accuracy(
        policy_scores.detach(), features, test_rows
    )
    initial_train_loss = float(
        dpo_loss(policy_scores, reference_scores, features, train_rows).detach()
    )

    for _ in range(STEPS):
        optimizer.zero_grad(set_to_none=True)
        loss = dpo_loss(policy_scores, reference_scores, features, train_rows)
        loss.backward()
        torch.nn.utils.clip_grad_norm_([policy_scores], max_norm=1.0)
        optimizer.step()

    final_train_loss = float(
        dpo_loss(policy_scores, reference_scores, features, train_rows).detach()
    )
    validation_loss = float(
        dpo_loss(policy_scores, reference_scores, features, val_rows).detach()
    )
    test_loss = float(
        dpo_loss(policy_scores, reference_scores, features, test_rows).detach()
    )
    test_accuracy = preference_accuracy(
        policy_scores.detach(), features, test_rows
    )
    kl = mean_policy_kl(
        policy_scores.detach(), reference_scores, features, range(68, 80)
    )

    # Explicit Bradley-Terry reward model on the same training comparisons.
    reward_weights = torch.nn.Parameter(torch.zeros(FEATURE_DIM, device=device))
    reward_optimizer = torch.optim.Adam([reward_weights], lr=LR)
    initial_rm_loss = float(
        reward_model_loss(reward_weights, features, train_rows).detach()
    )
    for _ in range(STEPS):
        reward_optimizer.zero_grad(set_to_none=True)
        loss = reward_model_loss(reward_weights, features, train_rows)
        loss.backward()
        torch.nn.utils.clip_grad_norm_([reward_weights], max_norm=1.0)
        reward_optimizer.step()
    final_rm_loss = float(
        reward_model_loss(reward_weights, features, train_rows).detach()
    )
    reward_test_accuracy = preference_accuracy(
        reward_weights.detach(), features, test_rows
    )

    chosen_pi, rejected_pi, chosen_ref, rejected_ref = pair_logps(
        policy_scores.detach(), reference_scores, features, test_rows
    )
    chosen_rewards = BETA * (chosen_pi - chosen_ref)
    rejected_rewards = BETA * (rejected_pi - rejected_ref)
    reward_margin = float((chosen_rewards - rejected_rewards).mean())

    disagreement = preference_disagreement_rate(features)

    # Checkpoint round-trip: policy and reference revisions must both be retained.
    policy_before = policy_scores.detach().clone()
    with tempfile.TemporaryDirectory() as temp_dir:
        checkpoint_path = Path(temp_dir) / "toy_dpo.pt"
        torch.save({
            "policy_scores": policy_scores.detach().cpu(),
            "reference_scores": reference_scores.detach().cpu(),
            "beta": BETA,
            "seed": SEED,
            "step": STEPS,
        }, checkpoint_path)
        checkpoint = torch.load(
            checkpoint_path, map_location=device, weights_only=True
        )
        restored = checkpoint["policy_scores"].to(device)
        restore_error = float((restored - policy_before).abs().max())

    assert final_train_loss < initial_train_loss
    assert test_accuracy >= 0.70
    assert reward_test_accuracy >= 0.70
    assert math.isfinite(validation_loss) and math.isfinite(test_loss)
    assert kl >= 0.0 and math.isfinite(kl)
    assert restore_error == 0.0
    assert len(train_rows) == 336 and len(val_rows) == 72 and len(test_rows) == 72

    return {
        "device": str(device),
        "torch_version": torch.__version__,
        "train_pairs": len(train_rows),
        "validation_pairs": len(val_rows),
        "test_pairs": len(test_rows),
        "initial_test_accuracy": initial_test_accuracy,
        "dpo_train_loss_before": initial_train_loss,
        "dpo_train_loss_after": final_train_loss,
        "dpo_validation_loss": validation_loss,
        "dpo_test_loss": test_loss,
        "dpo_test_accuracy": test_accuracy,
        "reward_model_loss_before": initial_rm_loss,
        "reward_model_loss_after": final_rm_loss,
        "reward_model_test_accuracy": reward_test_accuracy,
        "mean_policy_kl_test": kl,
        "mean_preference_reward_margin": reward_margin,
        "synthetic_annotator_disagreement": disagreement,
        "checkpoint_restore_max_error": restore_error,
        "policy_weights": policy_scores.detach().cpu().tolist(),
        "reward_weights": reward_weights.detach().cpu().tolist(),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    args = parser.parse_args()
    if args.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA requested but unavailable")
    device = torch.device(
        "cuda" if args.device == "cuda" or
        (args.device == "auto" and torch.cuda.is_available()) else "cpu"
    )
    results = train(device)
    for key, value in results.items():
        print(f"{key}={value}")
    print("ALL ASSERTIONS PASSED")


if __name__ == "__main__":
    main()
