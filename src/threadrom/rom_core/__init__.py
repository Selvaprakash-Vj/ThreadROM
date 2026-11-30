"""Shared target-neutral ROM contracts. No admission or inference authority."""

from .contracts import (
    Candidate,
    ContractShapeError,
    FeatureDefinition,
    QuarantinedDataset,
    TargetRegistry,
    TargetShape,
    TrainingAuthorityMissing,
    make_quarantined_dataset,
    normalize_candidate,
    require_training_release,
)

__all__ = [
    "Candidate", "ContractShapeError", "FeatureDefinition", "QuarantinedDataset",
    "TargetRegistry", "TargetShape", "TrainingAuthorityMissing",
    "make_quarantined_dataset", "normalize_candidate", "require_training_release",
]
