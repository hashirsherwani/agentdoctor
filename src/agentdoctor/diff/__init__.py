"""Patch parsing and feature extraction."""

from agentdoctor.diff.features import DiffFeatures, extract_features
from agentdoctor.diff.parser import parse_git_diff, parse_patch_text, read_patch_file

__all__ = [
    "DiffFeatures",
    "extract_features",
    "parse_git_diff",
    "parse_patch_text",
    "read_patch_file",
]
