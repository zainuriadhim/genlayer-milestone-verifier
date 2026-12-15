"""Unit tests for the deterministic helpers in milestone_verifier.py.

The GenVM `genlayer` module only exists inside the GenLayer runtime, so
these tests install a tiny stub before importing the contract file. That
lets the verdict parsing / equivalence logic be tested with plain Python:

    python -m pytest tests/ -q
"""

import importlib.util
import pathlib
import sys
import types


def _install_genlayer_stub():
    mod = types.ModuleType("genlayer")

    class _Public:
        @staticmethod
        def view(fn):
            return fn

        @staticmethod
        def write(fn):
            return fn

    class _Vm:
        class UserError(Exception):
            pass

        class Result:
            pass

        class Return(Result):
            def __init__(self, calldata):
                self.calldata = calldata

    class _Gl:
        Contract = object
        public = _Public
        vm = _Vm
        message = types.SimpleNamespace(sender_address="0x0000000000000000000000000000000000000001")

    mod.gl = _Gl
    mod.Address = str
    mod.u256 = int
    mod.TreeMap = dict
    mod.DynArray = list
    mod.__all__ = ["gl", "Address", "u256", "TreeMap", "DynArray"]
    sys.modules["genlayer"] = mod


_install_genlayer_stub()
_CONTRACT = pathlib.Path(__file__).resolve().parents[1] / "contracts" / "milestone_verifier.py"
_spec = importlib.util.spec_from_file_location("milestone_verifier", _CONTRACT)
mv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mv)


def test_parse_verdict_accepts_json_string():
    out = mv._parse_verdict('{"verdict": "approved", "score": 92, "reason": "ok", "missing": []}')
    assert out["verdict"] == "approved"
    assert out["score"] == 92


def test_parse_verdict_normalizes_synonyms_and_clamps_score():
    out = mv._parse_verdict({"verdict": "Passed", "score": 140, "reason": "done"})
    assert out["verdict"] == "approved"
    assert out["score"] == 100
    out = mv._parse_verdict({"verdict": "insufficient evidence", "score": -5})
    assert out["verdict"] == "needs_more_evidence"
    assert out["score"] == 0


def test_parse_verdict_rejects_garbage():
    for bad in ("no json here", {"verdict": "maybe"}, 42):
        try:
            mv._parse_verdict(bad)
        except ValueError as exc:
            assert str(exc).startswith("[LLM_ERROR]")
        else:
            raise AssertionError("expected ValueError for %r" % (bad,))


def test_equivalence_requires_same_verdict_and_close_score():
    leader = {"verdict": "approved", "score": 90}
    assert mv._verdicts_equivalent(leader, {"verdict": "approved", "score": 78})
    assert not mv._verdicts_equivalent(leader, {"verdict": "approved", "score": 70})
    assert not mv._verdicts_equivalent(leader, {"verdict": "rejected", "score": 90})


def test_evidence_url_must_be_public_https():
    assert mv._is_https_url("https://github.com/example/repo/releases/v1")
    assert not mv._is_https_url("http://example.com/page")
    assert not mv._is_https_url("https://exa mple.com")
    assert not mv._is_https_url("")
