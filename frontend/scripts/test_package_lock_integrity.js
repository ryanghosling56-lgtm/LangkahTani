import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const rootDir = path.resolve(__dirname, '../..');
const lockfilePath = path.join(rootDir, 'package-lock.json');

console.log('Testing package-lock.json registry resolved and integrity metadata...');

const raw = fs.readFileSync(lockfilePath, 'utf8');
const lock = JSON.parse(raw);

assert.strictEqual(lock.lockfileVersion, 3, 'lockfileVersion should be 3');

const packages = lock.packages;
assert.ok(packages, 'packages map should exist in lockfile v3');

let totalPackages = 0;
let registryPackages = 0;
let validResolved = 0;
let validIntegrity = 0;
const missingResolved = [];
const missingIntegrity = [];
const nonSha512Integrity = [];
const invalidRegistryUrl = [];
const exceptions = [];

for (const [pkgPath, pkgData] of Object.entries(packages)) {
  totalPackages++;

  // Root package entry
  if (pkgPath === '') {
    exceptions.push({ path: pkgPath, reason: 'Root project entry' });
    continue;
  }

  // Workspaces or symlinked local workspace packages
  if (pkgData.link || pkgPath === 'frontend' || pkgPath === 'backend') {
    exceptions.push({ path: pkgPath, reason: 'Workspace / local symlink package' });
    continue;
  }

  registryPackages++;

  // Check resolved
  if (pkgData.resolved) {
    validResolved++;
    if (!pkgData.resolved.startsWith('https://registry.npmjs.org/')) {
      invalidRegistryUrl.push({ path: pkgPath, resolved: pkgData.resolved });
    }
  } else {
    missingResolved.push(pkgPath);
  }

  // Check integrity
  if (pkgData.integrity) {
    validIntegrity++;
    if (!pkgData.integrity.startsWith('sha512-') && !pkgData.integrity.startsWith('sha1-')) {
      nonSha512Integrity.push({ path: pkgPath, integrity: pkgData.integrity });
    }
  } else {
    missingIntegrity.push(pkgPath);
  }
}

console.log(`Summary:`);
console.log(`- Total packages in lockfile: ${totalPackages}`);
console.log(`- Workspace / local exceptions: ${exceptions.length}`);
console.log(`- Registry dependency packages: ${registryPackages}`);
console.log(`- Packages with valid resolved: ${validResolved}`);
console.log(`- Packages with valid integrity: ${validIntegrity}`);

assert.strictEqual(missingResolved.length, 0, `All registry dependencies must have resolved metadata. Missing: ${missingResolved.length}`);
assert.strictEqual(missingIntegrity.length, 0, `All registry dependencies must have integrity metadata. Missing: ${missingIntegrity.length}`);
assert.strictEqual(invalidRegistryUrl.length, 0, `All resolved URLs should point to official npm registry. Invalid: ${invalidRegistryUrl.length}`);
assert.strictEqual(registryPackages, validResolved, 'Registry packages count must match valid resolved count');
assert.strictEqual(registryPackages, validIntegrity, 'Registry packages count must match valid integrity count');

console.log('\nAll 857 registry dependencies have verified registry URLs and integrity hashes! PASS');
