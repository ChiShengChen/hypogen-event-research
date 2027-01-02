"""Bind a *new* run once and reject lost journals on resume.

The caller owns the external record and must persist the returned pair before
running any jobs. This module never reconstructs missing local state.
"""
from pathlib import Path
from uuid import uuid4

if __package__:
    from .state import Store, UnresolvedAttempt, exclusive_run
else:
    from state import Store, UnresolvedAttempt, exclusive_run


def prepare(directory, freeze_sha256, remote_absent):
    if remote_absent is not True:
        raise UnresolvedAttempt('remote_anchor_already_exists')
    run_id = uuid4().hex
    with exclusive_run(directory):
        Store(directory).bind(freeze_sha256, run_id)
    return {'freeze_sha256': freeze_sha256, 'run_id': run_id}


def require_existing(directory, anchor):
    root = Path(directory)
    if not (root / 'binding.json').is_file():
        raise UnresolvedAttempt('lost_local_journal_unknown')
    if not isinstance(anchor, dict) or not anchor.get('run_id') or not anchor.get('freeze_sha256'):
        raise UnresolvedAttempt('invalid_run_anchor')
    store = Store(root)
    store.bind(anchor['freeze_sha256'], anchor['run_id'], create=False)
    return store
