import json
import pytest
from state import Store,UnresolvedAttempt,exclusive_run

def test_marker_survives_interruption_and_is_never_retried(tmp_path):
 s=Store(tmp_path);s.bind('a'*64);assert s.begin('C01_old','generation')
 assert json.loads((tmp_path/'C01_old.attempt.json').read_text())['status']=='attempted'
 assert s.inspect('C01_old')[0]=='unknown'
 with pytest.raises(UnresolvedAttempt):s.begin('C01_old','generation')

def test_result_atomic_no_overwrite_and_finished_is_skipped(tmp_path):
 s=Store(tmp_path);s.bind('a'*64);assert s.begin('C01_new','generation');s.finish('C01_new',{'status':'complete','usage':{'output_tokens':4}})
 assert s.inspect('C01_new')[0]=='finished';assert s.begin('C01_new','generation') is False
 with pytest.raises(FileExistsError):s.finish('C01_new',{'status':'other'})
 assert s.inspect('C01_new')[1]['status']=='complete'

def test_corrupt_or_orphan_state_is_unresolved(tmp_path):
 s=Store(tmp_path);s.bind('a'*64);(tmp_path/'C01_native.result.json').write_text('{}')
 with pytest.raises(UnresolvedAttempt):s.inspect('C01_native')
 (tmp_path/'C02_old.attempt.json').write_text('{')
 assert s.inspect('C02_old')[0]=='unknown'
 with pytest.raises(UnresolvedAttempt):s.begin('C02_old','generation')

def test_reject_unsafe_keys(tmp_path):
 s=Store(tmp_path);s.bind('a'*64)
 with pytest.raises(ValueError):s.begin('../escape','judge')

def test_single_runner_lock_is_exclusive(tmp_path):
 with exclusive_run(tmp_path):
  with pytest.raises(RuntimeError,match='busy'):
   with exclusive_run(tmp_path):pass


def test_freeze_digest_and_phase_are_bound(tmp_path):
 s=Store(tmp_path);s.bind('a'*64);s.begin('C01_old','generation');s.finish('C01_old',{'status':'complete'})
 with pytest.raises(UnresolvedAttempt,match='phase'):s.begin('C01_old','judge')
 other=Store(tmp_path)
 with pytest.raises(UnresolvedAttempt,match='binding_mismatch'):other.bind('b'*64)


def test_deleted_binding_does_not_rebind_old_results(tmp_path):
 s=Store(tmp_path);s.bind('a'*64);s.begin('V01_old','generation');s.finish('V01_old',{'status':'complete'})
 (tmp_path/'binding.json').unlink()
 with pytest.raises(UnresolvedAttempt,match='orphaned_existing_state'):Store(tmp_path).bind('b'*64)

def test_tampered_result_binding_is_rejected(tmp_path):
 s=Store(tmp_path);s.bind('a'*64);s.begin('V01_old','generation');s.finish('V01_old',{'status':'complete'})
 p=tmp_path/'V01_old.result.json';x=json.loads(p.read_text());x['attempt_freeze_sha256']='b'*64;p.write_text(json.dumps(x))
 with pytest.raises(UnresolvedAttempt,match='identity'):s.inspect('V01_old')

def test_existing_journal_required_after_remote_anchor(tmp_path):
 s=Store(tmp_path)
 with pytest.raises(UnresolvedAttempt,match='missing_existing_binding_unknown'):
  s.bind('a'*64,'1'*32,create=False)
 s.bind('a'*64,'1'*32)
 with pytest.raises(UnresolvedAttempt,match='binding_mismatch'):
  Store(tmp_path).bind('a'*64,'2'*32,create=False)
 assert Store(tmp_path).bind('a'*64,'1'*32,create=False) is None

def test_remote_anchor_cannot_restore_lost_journal(tmp_path):
 from anchor import prepare,require_existing
 root=tmp_path/'journal';anchor=prepare(root,'a'*64,True)
 require_existing(root,anchor).begin('V01_old','generation')
 import shutil
 shutil.rmtree(root)
 with pytest.raises(UnresolvedAttempt,match='lost_local_journal_unknown'):
  require_existing(root,anchor)
 with pytest.raises(UnresolvedAttempt,match='remote_anchor_already_exists'):
  prepare(root,'a'*64,False)

def test_same_freeze_different_run_rejects_copied_records(tmp_path):
 import shutil
 a=Store(tmp_path/'a');a.bind('a'*64,'1'*32);a.begin('V01_old','generation');a.finish('V01_old',{'status':'complete'})
 b=Store(tmp_path/'b');b.bind('a'*64,'2'*32)
 for suffix in ('.attempt.json','.result.json'):shutil.copy(tmp_path/'a'/('V01_old'+suffix),tmp_path/'b'/('V01_old'+suffix))
 with pytest.raises(UnresolvedAttempt,match='identity'):b.inspect('V01_old')
