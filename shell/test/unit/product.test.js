'use strict';
// `shell/product.js`: the product's file read and checked. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const path = require('node:path');                                           // the file's place
const { FIELDS, productFile, readProduct } = require('../../product');       // under test
const { slashed } = require('./fakes');                                      // a path in one writing on every system

const WHOLE = { name: 'Made', slug: 'made', appId: 'a.b', homepage: 'h', maintainer: 'm', repository: '', copyright: '' };
const from = (data) => ({ packaged: false, read: () => JSON.stringify(data) });  // a file of the check's own

test('from source the file is the repository root\'s; packaged, the resources\'', () => {
  // Catches: a packaged app that reads a file beside its code instead of its resources (or the other way round).
  assert.equal(productFile({ packaged: false }), path.resolve(__dirname, '..', '..', '..', 'product.json'));
  assert.equal(slashed(productFile({ packaged: true, resourcesPath: '/opt/x/resources' })), '/opt/x/resources/product.json');
});

test('the repository\'s own file reads: a name and the slug the backend uses', () => {
  // Catches: a shell whose folders drift from the backend's (`ade/adapters/env.py`: APP_NAME = "haides").
  const product = readProduct({ packaged: false });                          // the real file
  assert.equal(product.slug, 'haides');                                         // the backend's APP_NAME today
  assert.ok(product.name.length > 0);                                        // a title for the window
  assert.deepEqual(Object.keys(product), FIELDS);                            // the seven, nothing else
});

test('a field missing is refused by its name', () => {
  // Catches: a reader that guesses a missing value.
  for (const field of FIELDS) {                                              // each one
    const data = { ...WHOLE };                                               // whole
    delete data[field];                                                      // but one
    assert.throws(() => readProduct(from(data)), new RegExp(`the field ${field} is missing`), field);
  }
});

test('an empty name and a slug that is not one plain segment are refused; other empty fields pass', () => {
  // Catches: a window with no title, or folders named `..` or with a slash.
  assert.throws(() => readProduct(from({ ...WHOLE, name: ' ' })), /the name is not chosen yet/);
  for (const slug of ['', '..', '.', 'a/b', 'A']) {                          // not a plain lower-case segment
    assert.throws(() => readProduct(from({ ...WHOLE, slug })), /the slug is not one plain path segment/, slug);
  }
  assert.deepEqual(readProduct(from(WHOLE)), WHOLE);                         // empty repository and copyright pass
});
