// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
// XiaoGu Studio — opt-in per-install desktop integration, outside the workspace.
import { lstatSync, readFileSync } from 'node:fs';
import { join, isAbsolute, resolve } from 'node:path';

function local(path) {
  return typeof path === 'string' && isAbsolute(path) && !/^[\\/]{2}/.test(path)
    && (process.platform !== 'win32' || /^[a-z]:[\\/]/i.test(path));
}

export function configureNativeConnector(env, userData) {
  // A second launch, isolated smoke profile or imported project must not
  // inherit another installation's private executable or workspace.
  for (const key of Object.keys(env)) {
    if (/^XIAOGU_NATIVE_(CONNECTOR|SHA256|WORKSPACE)$/i.test(key)) delete env[key];
  }
  const path = join(userData, 'native-connector.json');
  try {
    const stat = lstatSync(path);
    if (!stat.isFile() || stat.size > 8192) return false;
    const { connector, sha256, workspace = join(userData, 'workspace') } = JSON.parse(readFileSync(path, 'utf8'));
    if (!local(connector) || !connector.endsWith('.py') || !local(workspace)
      || typeof sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(sha256)) return false;
    // The backend rechecks the digest and the actual repository on use.
    // Desktop startup never executes or reads the connector.
    env.XIAOGU_NATIVE_CONNECTOR = resolve(connector);
    env.XIAOGU_NATIVE_SHA256 = sha256;
    env.XIAOGU_NATIVE_WORKSPACE = resolve(workspace);
    return true;
  } catch {
    return false;
  }
}
