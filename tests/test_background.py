"""Pemeriksaan statis latar 3D (tanpa browser)."""
import re

import pytest

from ui.bg3d_build import build_html


@pytest.mark.parametrize("mode", ["home", "admin"])
def test_build_replaces_placeholders(mode):
    h = build_html(mode)
    assert "__MODE__" not in h and "/*__LIB__*/" not in h
    assert f"const MODE='{mode}'" in h
    assert "buildCup" in h and "buildBag" in h and "InstancedMesh" in h


def test_invalid_mode_rejected():
    with pytest.raises(ValueError):
        build_html("x")


def test_three_is_pinned_and_from_allowed_cdn():
    h = build_html("home")
    urls = re.findall(r"https://[^\"')\s]+", h)
    assert any("three@0.160.0" in u for u in urls)
    assert all(u.startswith("https://cdn.jsdelivr.net/npm/three@0.160.0/") for u in urls if "three" in u)


def test_reduced_motion_and_cleanup_present():
    h = build_html("home")
    assert "prefers-reduced-motion" in h and "__gayoBg" in h and "pointer-events:none" in h
