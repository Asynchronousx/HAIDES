'use strict';
// The release's page and the release's feed, as the shell reads them: `product.js`'s reader of the repository's form
// over the table `tools/product.py` is checked against too; `updates.js`'s `releasePage` (the repository's latest
// release when one of the form is named, else the home page by its old rule); `feedAccepted` over the feed file a
// release build writes (a reconstruction, said in its own comment); a system package's install opening that page.
// The real `electron-updater` is never loaded. Each test's first comment line says what it would catch. Expected values
// are written out here.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const fs = require('node:fs');                                               // the shared fixtures
const path = require('node:path');                                           // where they are
const product = require('../../product');                                    // the form's reader, under test
const updates = require('../../updates');                                    // the page and the feed, under test
const words = require('../../words');                                        // the words said
const { slashed } = require('./fakes');                                      // a path as a made-up disk writes it
const { rig } = require('./update_fakes');                                   // the stand-ins

const FIXTURES = path.join(__dirname, '..', '..', '..', 'tests', 'fixtures'); // shared with the Python checks
const FORMS = JSON.parse(fs.readFileSync(path.join(FIXTURES, 'repository_forms.json'), 'utf8'));  // the one table
const HOME = 'https://github.com/Asynchronousx/HAIDES';                       // the repository product.json names
const PAGE = `${HOME}/releases/latest`;                                      // its latest release's page
const OLD_PAGE = 'https://releases.example.org/ade';                         // a home page of the old rule

/** A system package's rig (a deb: outside any AppImage), its product naming `repository`. */
function debRig(over = {}) {
  const r = rig({ env: {}, execPath: '/opt/HAIDES/haides', ...over });       // no AppImage variable at all
  r.o.resourcesPath = '/opt/HAIDES/resources';                               // the deb's
  r.o.fsys.existsSync = (file) => slashed(file) === '/opt/HAIDES/resources/app-update.yml';  // its feed
  return r;                                                                  // for the check
}

test('the shared table: each accepted form gives its owner, its name and the two addresses as written', () => {
  // Catches: the shell's reader drifting from the build's (a form the build accepts and the shell refuses, or the
  // reverse), or an address parsed and written again instead of the text plus its suffix.
  for (const c of FORMS.accepted) {                                          // each accepted form
    assert.deepEqual(product.repositoryAddresses(c.text), { owner: c.owner, name: c.name,
      feed: `${c.text}/releases/latest/download`, page: `${c.text}/releases/latest` }, c.text);
  }
});

test('the shared table: every refused form gives nothing, and so does an empty value', () => {
  // Catches: a loose pattern (no anchor, a multiline flag, a dot segment, a `.git` name) letting another form through.
  for (const c of FORMS.refused) assert.equal(product.repositoryAddresses(c.text), null, c.shows);  // each refused
  for (const empty of ['', '  ', undefined, null, 7]) assert.equal(product.repositoryAddresses(empty), null);
});

test('releasePage: a repository of the form gives its latest release; none gives the home page by the old rule', () => {
  // Catches: a deb or rpm sent to the home page while the repository names where the release is, or the home page
  // rule lost for a product that names no repository.
  assert.equal(updates.releasePage(OLD_PAGE, HOME), PAGE);                   // the repository wins
  assert.equal(updates.releasePage('https://example.invalid/ade', HOME), PAGE);  // whatever the home page is
  assert.equal(updates.releasePage(OLD_PAGE, ''), OLD_PAGE);                 // none named: the home page
  assert.equal(updates.releasePage(OLD_PAGE), OLD_PAGE);                     // not given: the same
  assert.equal(updates.releasePage('https://example.invalid/ade', ''), null);  // a placeholder home page: none
  assert.equal(updates.releasePage('http://releases.example.org/ade', ''), null);  // plain http: none
});

test('releasePage: a repository of another form gives none, even beside a good home page', () => {
  // Catches: a malformed repository opened, or quietly replaced by the home page, so a broken product file passes.
  for (const c of FORMS.refused) assert.equal(updates.releasePage(OLD_PAGE, c.text), null, c.shows);  // never opened
});

test('feedAccepted takes the feed file a release build writes', () => {
  // Catches: the release's own https feed on the repository refused, so no installed copy could ever check.
  const text = fs.readFileSync(path.join(FIXTURES, 'app-update-release.yml'), 'utf8');  // the reconstruction
  assert.ok(text.includes(`\nurl: ${HOME}/releases/latest/download\n`));     // the derived base
  assert.equal(updates.feedAccepted(text), true);                            // accepted
});

test('a system package of a product naming the repository opens its latest release', async () => {
  // Catches: the install's page path reading only `homepage`, so the repository's release is never offered.
  const { o, opened, lib } = debRig({ repository: HOME });                   // a deb, its product's repository
  const u = updates.create(o);                                               // one shell
  await u.check();                                                           // available
  assert.deepEqual(await u.install(), { state: 'page', url: PAGE });         // said to the page
  assert.deepEqual(opened, [PAGE]);                                          // opened once
  assert.deepEqual(lib.calls, [['check', 'common']]);                        // nothing downloaded
});

test('a system package of a product naming a repository of another form opens nothing', async () => {
  // Catches: a malformed repository handed to the desktop's browser.
  const { o, opened } = debRig({ repository: `${HOME}/` });                  // a trailing slash
  const u = updates.create(o);                                               // one shell
  await u.check();                                                           // available
  assert.deepEqual(await u.install(), { state: 'error', error: words.UPDATE_NO_PAGE });  // no page
  assert.deepEqual(opened, []);                                              // never opened
});
