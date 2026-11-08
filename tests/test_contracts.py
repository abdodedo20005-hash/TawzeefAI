import pytest

from app import contracts
from app.contracts import FileValidationError, MaskedCV, ParsedCV, PolicyAnswer, ScoreResult


def test_models_validate():
    ParsedCV(name="X", skills=["SQL"], raw_text="...")
    MaskedCV(skills=["SQL"])
    ScoreResult(total=71.5, breakdown={"must_have": 30.0})
    PolicyAnswer(answer="Contact HR", found=False)


def test_score_must_be_0_to_100():
    with pytest.raises(ValueError):
        ScoreResult(total=120, breakdown={})


def test_file_validation_codes_match_the_invalid_dataset():
    import json
    from pathlib import Path
    expected = json.loads((Path(__file__).resolve().parent.parent / "data/cvs/invalid/expected_errors.json").read_text())
    codes = {v.split(" ")[0] for v in expected.values()}
    assert codes <= FileValidationError.CODES
    with pytest.raises(AssertionError):
        FileValidationError("made_up_code", "x")


@pytest.mark.parametrize("fn,args", [(contracts.validate_file, ("a.pdf", b"")), (contracts.parse_cv, ("x",)),
                                     (contracts.mask_pii, (ParsedCV(),)), (contracts.score_candidate, (MaskedCV(), {})),
                                     (contracts.answer_policy, ("q",))])
def test_stubs_are_not_implemented_yet(fn, args):
    """When an owner implements a function in their package, they replace this stub's call site, not the contract."""
    with pytest.raises(NotImplementedError):
        fn(*args)
