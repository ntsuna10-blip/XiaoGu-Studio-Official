// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
// XiaoGu Studio — no Electron, installed credentials or project data required.
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync, unlinkSync, rmdirSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import test from 'node:test';
import { configureNativeConnector } from '../src/native-connector.mjs';

test('the private connector is opt-in per desktop profile and pinned to one workspace', () => {
  const data = mkdtempSync(join(tmpdir(), 'xg-native-'));
  const path = join(data, 'native-connector.json');
  const env = { XIAOGU_NATIVE_CONNECTOR: 'inherited', XIAOGU_NATIVE_WORKSPACE: 'old', xiaogu_native_sha256: 'old' };
  const connector = join(data, 'reader.py'), sha256 = 'd'.repeat(64);
  const configure = (extra = {}) => {
    writeFileSync(path, JSON.stringify({ connector, sha256, ...extra }));
    return configureNativeConnector(env, data);
  };
  try {
    assert.equal(configureNativeConnector(env, data), false);
    assert.deepEqual(env, {});
    assert.equal(configure(), true);
    assert.equal(env.XIAOGU_NATIVE_WORKSPACE, join(data, 'workspace'));
    assert.equal(env.XIAOGU_NATIVE_CONNECTOR, connector);
    assert.equal(env.XIAOGU_NATIVE_SHA256, sha256);
    assert.equal(configure({ workspace: join(data, 'chosen') }), true);
    assert.equal(env.XIAOGU_NATIVE_WORKSPACE, join(data, 'chosen'));
    for (const invalid of [{ connector: 'relative.py' }, { connector: '//remote/shared.py' },
      { connector: join(data, 'file.exe') }, { workspace: '..' }, { sha256: 'x' }]) {
      assert.equal(configure(invalid), false);
      assert.deepEqual(env, {});
    }
  } finally {
    unlinkSync(path);
    rmdirSync(data);
  }
});
