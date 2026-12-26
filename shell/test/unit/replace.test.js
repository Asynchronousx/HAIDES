'use strict';
// `shell/replace.js`: the AppImage's replace, the shell's own (a copy beside the file with its
// checksum computed again, the mode, one rename). Real files in a folder of the check's own; a failing rename by an
// injected file system. Each test's first comment line says what it would catch. Expected values are written out here.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const crypto = require('node:crypto');                                       // the feed's checksum, made here
const fs = require('node:fs');                                               // the check's own files
const os = require('node:os');                                               // a temporary folder
const path = require('node:path');                                           // joined
const replace = require('../../replace');                                    // under test
const { keptMode } = require('./fakes');                                     // a mode as this system keeps it

const NEW = Buffer.from('the new version\n'.repeat(5000));                   // N+1's bytes, 80 kB
const OLD = Buffer.from('the old version\n');                                // N's bytes
const sha512 = (bytes) => crypto.createHash('sha512').update(bytes).digest('base64');  // as latest-linux.yml says it
const roots = [];                                                            // every folder made, removed at the end
test.after(() => { for (const root of roots) fs.rmSync(root, { recursive: true, force: true }); });  // nothing left

/** A folder of the check's own with the running file (N) and a downloaded one (N+1) in a cache folder beside it. */
function folders() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'replace-'));          // the check's own
  roots.push(root);                                                          // removed at the end
  const apps = path.join(root, 'apps');                                      // the AppImage's folder
  const cache = path.join(root, 'cache');                                    // the updater's folder
  fs.mkdirSync(apps);                                                        // made
  fs.mkdirSync(cache);                                                       // made
  const target = path.join(apps, 'ade-0.1.0-x86_64.AppImage');               // the file N runs from
  const source = path.join(cache, 'ade-0.1.1-x86_64.AppImage');              // the verified download
  fs.writeFileSync(target, OLD, { mode: 0o755 });                            // N
  fs.writeFileSync(source, NEW, { mode: 0o644 });                            // N+1
  return { root, apps, target, source };                                     // for the check
}

test('an equal checksum: the file N ran from holds N+1, mode 0755, its name kept, no other file left', async () => {
  // Catches: a replace that moves the download in under a new name, leaves its temporary file, or a file not runnable.
  const { apps, target, source } = folders();                                // set up
  await replace.replaceVerified({ source, target, sha512: sha512(NEW) });    // replaced
  assert.deepEqual(fs.readFileSync(target), NEW);                            // N+1's bytes
  assert.equal(fs.statSync(target).mode & 0o777, keptMode(0o755));           // runnable
  assert.deepEqual(fs.readdirSync(apps), ['ade-0.1.0-x86_64.AppImage']);    // the old name, alone
});

test('a different checksum: nothing renamed, the old file whole, the temporary file gone', async () => {
  // Catches: a file swapped in the cache after the library's check (a process of the same account) installed anyway.
  const { apps, target, source } = folders();                                // set up
  const error = await replace.replaceVerified({ source, target, sha512: sha512(OLD) }).catch((e) => e);  // refused
  assert.ok(error instanceof replace.ReplaceError, String(error));           // its own kind
  assert.equal(error.stage, 'checksum');                                     // where
  assert.deepEqual(fs.readFileSync(target), OLD);                            // N whole
  assert.deepEqual(fs.readdirSync(apps), ['ade-0.1.0-x86_64.AppImage']);    // nothing beside it
});

test('a rename that fails leaves the old file whole and no temporary file', async () => {
  // Catches: a failure after the copy that leaves a 150 MB file beside the AppImage, or a half-replaced file.
  const { apps, target, source } = folders();                                // set up
  const fsys = { ...fs, promises: { ...fs.promises, rename: async () => { throw new Error('EXDEV: made up'); } } };
  const error = await replace.replaceVerified({ source, target, sha512: sha512(NEW), fsys }).catch((e) => e);
  assert.equal(error.stage, 'rename');                                       // where it failed
  assert.deepEqual(fs.readFileSync(target), OLD);                            // N whole
  assert.deepEqual(fs.readdirSync(apps), ['ade-0.1.0-x86_64.AppImage']);    // nothing beside it
});

test('a download that is gone: refused at the copy, nothing made beside the file', async () => {
  // Catches: an empty temporary file renamed over the AppImage when the cache was emptied meanwhile.
  const { apps, target, root } = folders();                                  // set up
  const source = path.join(root, 'cache', 'gone.AppImage');                  // never written
  const error = await replace.replaceVerified({ source, target, sha512: sha512(NEW) }).catch((e) => e);
  assert.equal(error.stage, 'copy');                                         // where
  assert.deepEqual(fs.readFileSync(target), OLD);                            // N whole
  assert.deepEqual(fs.readdirSync(apps), ['ade-0.1.0-x86_64.AppImage']);    // nothing beside it
});

test('the temporary file is made in the AppImage\'s own folder, never elsewhere', async () => {
  // Catches: a copy made in /tmp or the cache and moved across file systems (not one step: a cut leaves no AppImage).
  const { apps, target, source } = folders();                                // set up
  const made = [];                                                           // every file opened for writing
  const fsys = { ...fs, createWriteStream: (file, o) => { made.push(path.dirname(file)); return fs.createWriteStream(file, o); } };
  await replace.replaceVerified({ source, target, sha512: sha512(NEW), fsys });  // replaced
  assert.deepEqual(made, [apps]);                                            // beside the file, once
});
