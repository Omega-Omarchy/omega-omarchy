# On-demand browser campaign

The first game archive fell from 103,736,042 bytes to 28,788,071 bytes, a
72% reduction. That comparison excludes the external WebAssembly runtime and
the small effect requests. Unchanged chapter packs held the same SHA-256 URLs
across browser loader rebuilds.

The browser entered Chapter 1 after fetching only the startup archive. The
Goliath test shortcut then requested its chapter ZIP. With that ZIP temporarily
unavailable, the origin returned 404 and the game showed [Retry download](download-retry.jpg).
Restoring the file and clicking Retry returned HTTP 200 and opened the
[Goliath arena](goliath-after-retry.jpg) without starting over. Opening the
Cow Level, the credits roll, and the cast intro then requested their own
packs in sequence. The cast intro reused the previously mounted roll pack.

The actual Nginx locations ran on a loopback origin. The launcher responded
with `no-cache`, archives with `public, max-age=31536000, immutable`, range
requests with `206`, and missing archives with `404` and `no-store`. An old
pack URL still worked after switching the document root to a different release.

All 61 targeted checks passed. The built website passed its manifest and ZIP
hash verification. A flattened archive for the corruption review also passed
its launcher and file checks. [Deployment procedure](../../../website/deploy/README.md)
