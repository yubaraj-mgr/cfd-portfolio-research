"""
MAGIC-COLLISION GUARD (2026-07-14).

THE BUG THIS FREEZES OUT
------------------------
`src/execution/live_config.py` defined a module-INDEPENDENT constant:

    MAGIC = 990001          # "our namespace"

but 990001 is not a free namespace id — it is a REAL module's magic. Magics are
DERIVED from insertion order (`MODULE_MAGIC = {m: MAGIC_BASE + i + 1 ...}`), so
990001 == AUDJPY_Long. The retired single-strategy engine (now archive/engine.py)
stamped EVERY order with it. Consequences, all silent:

  * the rogue-position alarm never fires (990001 IS inside OUR_MAGICS),
  * tools/desk_auditor.py books the stray P&L to AUDJPY_Long, which blinds the
    CUT-leak detector (a cut module's trades look like a live module's),
  * LivePortfolioEngine force-closes the stray under AUDJPY_Long's 48h max_hold.

tests/test_magic_pinning.py could not catch this: it only compares MODULE_MAGIC
against ITSELF. Nothing compared MODULE_MAGIC against the constants the order path
actually stamps on orders. That blind spot is what this file closes.

THE RULE
--------
Every magic an order carries MUST come from `MODULE_MAGIC[module]` (or be echoed
back off an existing broker position, e.g. a close/modify request reusing
`position.magic`). No constant defined outside module_meta.py may ever equal a
real module's magic.
"""
import ast
import pathlib

import pytest

from src.strategy.module_meta import MAGIC_MODULE, MODULE_MAGIC, MODULES, OUR_MAGICS

REPO = pathlib.Path(__file__).resolve().parents[1]

# THE ORDER PATH: every file that can reach client.send() / order_send(). tools/ is
# excluded on purpose — those are read-only reporters (tools/live_status.py holds an
# OUR_LO/OUR_HI display band, which is a classification bound, not an order magic).
# archive/ is excluded because it is dead code by construction (asserted below).
ORDER_PATH_FILES = sorted((REPO / "src").rglob("*.py")) + [REPO / "run_portfolio_live.py"]

# A close/modify request legitimately echoes an existing position's own magic back to
# the broker (src/execution/mt5_client.py). That is a read of broker state, not a new
# module-independent constant, so `<something>.magic` is allowed as an order magic.
_ECHO_ATTR = "magic"


def _parse(path):
    src = path.read_text(encoding="utf-8", errors="replace")
    return src, ast.parse(src, filename=str(path))


def _rel(path):
    return path.relative_to(REPO).as_posix()


def test_order_path_files_exist():
    """Guard the guard: if src/ is restructured, this test must not silently pass on 0 files."""
    assert len(ORDER_PATH_FILES) > 5
    assert (REPO / "run_portfolio_live.py").is_file()


def test_magics_are_unique_and_module_derived():
    """Sanity: the magic namespace is a bijection module <-> magic."""
    assert len(set(MODULE_MAGIC.values())) == len(MODULES), "duplicate magic in MODULE_MAGIC"
    assert set(MODULE_MAGIC.values()) == OUR_MAGICS == set(MAGIC_MODULE)


def test_live_config_has_no_module_independent_magic():
    """
    The exact regression: live_config.MAGIC = 990001 (== AUDJPY_Long).

    live_config is a pure-constants module (no imports), so importing it here is safe
    and never touches MetaTrader5.
    """
    from src.execution import live_config as LC

    # The constant is DELETED. If anyone re-adds it, it must not be a real module's magic.
    if hasattr(LC, "MAGIC"):
        assert LC.MAGIC not in MODULE_MAGIC.values(), (
            f"live_config.MAGIC = {LC.MAGIC} COLLIDES with module "
            f"'{MAGIC_MODULE.get(LC.MAGIC)}'. Orders stamped with it are silently "
            f"mis-attributed to that module: the rogue-position alarm stays quiet, the "
            f"desk auditor mis-books the P&L, and the portfolio engine force-closes the "
            f"stray under that module's max_hold. Take the magic from MODULE_MAGIC[module]."
        )

    # Broader: NO module-level constant in live_config may land in the magic namespace,
    # whatever it is called.
    for name, val in vars(LC).items():
        if name.startswith("__") or not isinstance(val, int) or isinstance(val, bool):
            continue
        assert val not in OUR_MAGICS, (
            f"live_config.{name} = {val} is inside the module-magic namespace "
            f"(= {MAGIC_MODULE.get(val)}). Magics belong to module_meta.MODULE_MAGIC only."
        )


def test_no_literal_in_the_order_path_equals_a_module_magic():
    """
    No int literal ANYWHERE in the order path may equal a real module's magic --
    that is how 990001 got hardcoded in the first place. (module_meta's MAGIC_BASE
    = 990000 is not itself a module magic, so it needs no exemption.)
    """
    offenders = []
    for path in ORDER_PATH_FILES:
        src, tree = _parse(path)
        for node in ast.walk(tree):
            if (isinstance(node, ast.Constant)
                    and isinstance(node.value, int)
                    and not isinstance(node.value, bool)
                    and node.value in MODULE_MAGIC.values()):
                offenders.append(
                    f"{_rel(path)}:{node.lineno} hardcodes {node.value} "
                    f"(= module '{MAGIC_MODULE[node.value]}')"
                )
    assert not offenders, (
        "Hardcoded module magic in the order path -- magics are DERIVED "
        "(MAGIC_BASE + index + 1) and shift when MODULE_META changes. Use "
        "MODULE_MAGIC[module]:\n  " + "\n  ".join(offenders)
    )


def test_every_order_magic_comes_from_module_magic():
    """
    AST-check every MT5 request dict in the order path: the value of its "magic" key
    must be MODULE_MAGIC[...] (directly or via a local assigned from it), or an echo of
    an existing position's own .magic. A bare constant or a foreign module attribute
    (the old `LC.MAGIC`) fails.
    """
    offenders = []
    for path in ORDER_PATH_FILES:
        src, tree = _parse(path)

        # locals provably assigned from MODULE_MAGIC[...] in this file
        safe_names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Subscript):
                base = node.value.value
                if isinstance(base, ast.Name) and base.id == "MODULE_MAGIC":
                    for tgt in node.targets:
                        if isinstance(tgt, ast.Name):
                            safe_names.add(tgt.id)

        for node in ast.walk(tree):
            if not isinstance(node, ast.Dict):
                continue
            for key, val in zip(node.keys, node.values):
                if not (isinstance(key, ast.Constant) and key.value == "magic"):
                    continue
                seg = ast.get_source_segment(src, val) or ast.dump(val)

                ok = (
                    # MODULE_MAGIC[<module>]
                    (isinstance(val, ast.Subscript)
                     and isinstance(val.value, ast.Name)
                     and val.value.id == "MODULE_MAGIC")
                    # a local assigned from MODULE_MAGIC[...]
                    or (isinstance(val, ast.Name) and val.id in safe_names)
                    # echo of a broker position's own magic (close / modify)
                    or (isinstance(val, ast.Attribute) and val.attr == _ECHO_ATTR)
                )
                if not ok:
                    offenders.append(f"{_rel(path)}:{key.lineno} magic={seg!r}")

    assert not offenders, (
        "Order magic not derived from MODULE_MAGIC (this is exactly how "
        "live_config.MAGIC=990001 got stamped onto AUDJPY_Long's magic):\n  "
        + "\n  ".join(offenders)
    )


def test_retired_single_strategy_live_path_is_gone_and_unimported():
    """
    run_live.py + src/execution/engine.py are RETIRED to archive/ (2026-07-14): the
    engine stamped LC.MAGIC on every order, and run_live.py defaulted --strategy to a
    CUT module with no single-instance mutex (it co-ran with the live engine). If any
    live code or test imports them again, the collision is back.
    """
    assert not (REPO / "src" / "execution" / "engine.py").exists(), \
        "src/execution/engine.py is back in the live path -- it stamps a colliding magic."
    assert not (REPO / "run_live.py").exists(), \
        "run_live.py is back at the repo root -- it defaults to a CUT module and has no mutex."
    # preserved, not deleted
    assert (REPO / "archive" / "engine.py").is_file()
    assert (REPO / "archive" / "run_live.py").is_file()

    banned = ("src.execution.engine", "from src.execution import engine", "LiveEngine")
    offenders = []
    for path in REPO.rglob("*.py"):
        parts = path.relative_to(REPO).parts
        if parts[0] in ("archive", ".git", "VPS_Migration_Package") or path.name == "test_magic_collision.py":
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for token in banned:
            if token in text:
                offenders.append(f"{_rel(path)} references {token!r}")
    assert not offenders, "The retired LiveEngine is referenced again:\n  " + "\n  ".join(offenders)


@pytest.mark.parametrize("magic", sorted(OUR_MAGICS))
def test_every_our_magic_maps_back_to_a_real_module(magic):
    """No magic inside OUR_MAGICS may be orphaned -- an orphan is an unattributable position."""
    assert MAGIC_MODULE[magic] in MODULES
