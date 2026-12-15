"""Negative controls using actual Git objects, never a working-tree fallback."""
import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

CRITERIA = 'docs/pilots/BP-20261115-tensorai-bp-field-extraction/criteria_v1.md'
FREEZE = str(Path(CRITERIA).with_name('criteria_freeze.json'))


@pytest.fixture
def checker():
    path = Path(__file__).resolve().parents[1] / 'docs/m22925/check_verdict_row.py'
    spec = importlib.util.spec_from_file_location('criteria_checker', path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize('case', ['valid', 'missing_criteria', 'missing_freeze', 'bad_json', 'bad_shape', 'wrong_path', 'wrong_digest', 'unreachable'])
def test_pinned_criteria(tmp_path, monkeypatch, case, checker):
    monkeypatch.setattr(checker, 'ROOT', tmp_path)
    def run(*args):
        return subprocess.check_output(['git', '-C', str(tmp_path), *args], text=True).strip()
    run('init', '-q', '-b', 'main')
    run('config', 'user.name', 'Test')
    run('config', 'user.email', 'test@example.invalid')
    (tmp_path / 'seed').write_text('seed')
    run('add', '.')
    run('commit', '-qm', 'seed')
    seed = run('rev-parse', 'HEAD')
    criteria = tmp_path / CRITERIA
    freeze = tmp_path / FREEZE
    criteria.parent.mkdir(parents=True)
    raw = b'frozen thresholds\n'
    digest = hashlib.sha256(raw).hexdigest()
    if case != 'missing_criteria':
        criteria.write_bytes(raw)
    payload = {'criteria_ref': CRITERIA, 'criteria_sha256': digest}
    if case == 'wrong_path':
        payload['criteria_ref'] = 'other.md'
    if case == 'wrong_digest':
        payload['criteria_sha256'] = '0' * 64
    if case != 'missing_freeze':
        freeze.write_text('{' if case == 'bad_json' else '[]' if case == 'bad_shape' else json.dumps(payload))
    run('add', '.')
    run('commit', '-qm', 'reviewed')
    commit = run('rev-parse', 'HEAD')
    run('update-ref', 'refs/remotes/origin/main', seed if case == 'unreachable' else commit)
    # A correct current worktree copy must not heal missing/tampered historical bytes.
    criteria.write_bytes(raw)
    freeze.write_text(json.dumps({'criteria_ref': CRITERIA, 'criteria_sha256': digest}))
    result = checker.check_criteria({'acceptance_evidence': {'reviewed_commit': commit, 'criteria_sha256': digest}})
    assert result['state'] == ('passed' if case == 'valid' else 'failed'), result
    assert result['reviewed_commit'] == commit
    if case == 'valid':
        assert result['recomputed'] == digest
    if case in ('missing_criteria', 'missing_freeze', 'bad_json', 'bad_shape', 'wrong_path', 'unreachable'):
        assert result['note']
