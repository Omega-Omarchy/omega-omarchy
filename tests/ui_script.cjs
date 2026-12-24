const assert = require('node:assert/strict');
const fs = require('node:fs');

// These two repository fixtures each use one bare script block with both
// delimiters on their own lines. Fail if the template contract changes.
module.exports = function uiScript(path) {
  const lines = fs.readFileSync(path, 'utf8').split(/\r?\n/);
  const tags = lines.map(line => line.trim().toLowerCase());
  assert.deepEqual(tags.filter(tag => tag.startsWith('<script') || tag.startsWith('</script')),
    ['<script>', '</script>'], path + ' must contain one inline script');
  return lines.slice(tags.indexOf('<script>') + 1, tags.indexOf('</script>')).join('\n');
};
