import pytest
from anchor import prepare, require_existing, UnresolvedAttempt


def test_resume_checks_both_parts(tmp_path):
    saved = prepare(tmp_path, '1' * 64, True)
    assert require_existing(tmp_path, saved).inspect('A_old') == ('new', None)
    for wrong in ({'run_id': '2'*32}, {'freeze_sha256': '3'*64}):
        with pytest.raises(UnresolvedAttempt, match='binding_mismatch'):
            require_existing(tmp_path, {**saved, **wrong})
    with pytest.raises(UnresolvedAttempt):
        prepare(tmp_path, '1'*64, True)


def test_unknown_external_state_is_not_permission_to_create(tmp_path):
    root = tmp_path/'missing'
    with pytest.raises(UnresolvedAttempt):
        prepare(root, '1'*64, None)
    assert not root.exists()
