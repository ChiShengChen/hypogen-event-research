"""Durable, single-run attempt journaling: unknown never means not attempted."""
from __future__ import annotations
from contextlib import contextmanager
from datetime import datetime,timezone
import fcntl,json,os,re,tempfile
from pathlib import Path

KEY=re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,127}\Z')
class UnresolvedAttempt(RuntimeError):pass


def _dirsync(path):
 fd=os.open(path,os.O_RDONLY|getattr(os,'O_DIRECTORY',0))
 try:os.fsync(fd)
 finally:os.close(fd)

def _encode(value):return (json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8')

@contextmanager
def exclusive_run(directory):
 root=Path(directory);root.mkdir(parents=True,exist_ok=True)
 fd=os.open(root/'.run.lock',os.O_CREAT|os.O_RDWR,0o600)
 try:
  try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:raise RuntimeError('run_directory_is_busy')
  yield
 finally:
  fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)

class Store:
 def __init__(self,directory):
  self.root=Path(directory);self.root.mkdir(parents=True,exist_ok=True);self._binding=None
 def bind(self,freeze_sha256,run_id=None,*,create=True):
  if not isinstance(freeze_sha256,str) or not re.fullmatch(r'[0-9a-f]{64}',freeze_sha256):raise ValueError('invalid_freeze_digest')
  if run_id is not None and (not isinstance(run_id,str) or not re.fullmatch(r'[0-9a-f]{32}',run_id)):raise ValueError('invalid_run_id')
  path=self.root/'binding.json';payload={'freeze_sha256':freeze_sha256,'run_id':run_id}
  if not create and not path.exists():raise UnresolvedAttempt('missing_existing_binding_unknown')
  if not path.exists() and any(self.root.glob('*.attempt.json')):raise UnresolvedAttempt('orphaned_existing_state')
  if not path.exists() and any(self.root.glob('*.result.json')):raise UnresolvedAttempt('orphaned_existing_state')
  try:fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
  except FileExistsError:
   try:existing=json.loads(path.read_text())
   except (OSError,ValueError):raise UnresolvedAttempt('corrupt_freeze_binding')
   if existing!=payload:raise UnresolvedAttempt('freeze_binding_mismatch')
  else:
   with os.fdopen(fd,'wb') as f:f.write(_encode(payload));f.flush();os.fsync(f.fileno())
   _dirsync(self.root)
  self._binding=freeze_sha256;self._run_id=run_id
 def _require_binding(self):
  if self._binding is None:raise UnresolvedAttempt('freeze_binding_required')
 def _path(self,key,ext):
  if not isinstance(key,str) or not KEY.fullmatch(key):raise ValueError('unsafe_attempt_key')
  return self.root/(key+ext)
 def inspect(self,key):
  self._require_binding()
  marker=self._path(key,'.attempt.json');result=self._path(key,'.result.json')
  if result.exists():
   if not marker.exists():raise UnresolvedAttempt('result_without_attempt_marker')
   try:
    meta=json.loads(marker.read_text());value=json.loads(result.read_text())
   except (OSError,ValueError):raise UnresolvedAttempt('corrupt_attempt_or_result')
   if meta.get('key')!=key or value.get('attempt_key')!=key or meta.get('freeze_sha256')!=self._binding or value.get('attempt_freeze_sha256')!=self._binding or meta.get('run_id')!=self._run_id or value.get('attempt_run_id')!=self._run_id or meta.get('phase')!=value.get('attempt_phase') or meta.get('phase') not in ('generation','judge'):raise UnresolvedAttempt('attempt_identity_mismatch')
   return 'finished',value
  if marker.exists():return 'unknown',None
  return 'new',None
 def begin(self,key,phase):
  if phase not in ('generation','judge'):raise ValueError('invalid_attempt_phase')
  status,value=self.inspect(key)
  if status=='finished':
   if value.get('attempt_phase')!=phase:raise UnresolvedAttempt('attempt_phase_mismatch')
   return False
  if status=='unknown':raise UnresolvedAttempt('previous_attempt_outcome_unknown')
  marker=self._path(key,'.attempt.json')
  try:fd=os.open(marker,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
  except FileExistsError:raise UnresolvedAttempt('attempt_already_marked')
  try:
   with os.fdopen(fd,'wb') as f:
    f.write(_encode({'key':key,'phase':phase,'status':'attempted','freeze_sha256':self._binding,'run_id':self._run_id,'started_at':datetime.now(timezone.utc).isoformat(timespec='seconds')}));f.flush();os.fsync(f.fileno())
  finally:_dirsync(self.root)
  return True
 def finish(self,key,value):
  marker=self._path(key,'.attempt.json');target=self._path(key,'.result.json')
  if not marker.exists():raise UnresolvedAttempt('missing_attempt_marker')
  if not isinstance(value,dict):raise ValueError('result_must_be_object')
  try:meta=json.loads(marker.read_text())
  except (OSError,ValueError):raise UnresolvedAttempt('corrupt_attempt_marker')
  if meta.get('key')!=key or meta.get('freeze_sha256')!=self._binding or meta.get('run_id')!=self._run_id or meta.get('phase') not in ('generation','judge'):raise UnresolvedAttempt('invalid_attempt_marker')
  if 'attempt_key' in value or 'attempt_phase' in value or 'attempt_freeze_sha256' in value or 'attempt_run_id' in value:raise ValueError('reserved_result_field')
  value={**value,'attempt_key':key,'attempt_phase':meta['phase'],'attempt_freeze_sha256':self._binding,'attempt_run_id':self._run_id}
  fd,temp=tempfile.mkstemp(prefix='.result-',suffix='.tmp',dir=self.root)
  try:
   with os.fdopen(fd,'wb') as f:f.write(_encode(value));f.flush();os.fsync(f.fileno())
   # Atomic no-overwrite publication; never replace a prior result.
   os.link(temp,target);_dirsync(self.root)
  finally:
   try:os.unlink(temp)
   except FileNotFoundError:pass
