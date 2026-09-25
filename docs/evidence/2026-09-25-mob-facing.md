# Mob facing and readable signs

All eleven authored mobs now turn with patrol or companion travel. Shooters face
the actual emitted shot while their firing pose is active, without reversing
their patrol. Recruited companions face their assist target for the existing
twelve-tick assist pose, then resume their following direction. RPG opponents
face left and companions face right, while still animating only on their turn.

The source orientation is explicit: Detractabot, Cow and Llama face right; the
other accepted sheets face left. Non-text mobs use the existing bounded actor
transform cache. RPG fits also cache orientation. Repeated turns require no
new image transformations once the views are cached.

Justice Signaler and Detractabot use 48 additional compiled reverse frames across
four poses, two allegiances and three detail tiers. Only the sign faces are
reprojected onto the mirrored physical planes, retaining readable texture
orientation and the sign frames' reflected tilt. Justice's authored ink is
preserved. Detractabot retains the official wordmark and its SUCKS / 4 LIFE
slogans. Alpha, body colors and registration match the exact native mirror.
Source sheets and all 264 previously compiled native frames are unchanged.
Lettering retains each tier's existing pixel budget; there is no runtime text
rendering, perspective projection or larger sprite sheet to decode.

Validation:

- 192 tests passed across mob animation, gameplay upgrades, rendering performance
  and rendering layout. After unifying fit-cache key shapes, all 128 affected mob
  and performance tests passed again.
- Actual patrol reversal, shot direction and companion follow/assist behavior
  are exercised. RPG idle/action surfaces are compared with expected directed
  sprites; repeated world turns reuse cache entries and do not mutate actors.
- A clean temporary compilation reproduced all 312 frame PNGs byte-for-byte.
  Reverse sign frames add 301,498 bytes; all animation frames total 1,913,407 bytes.
- Browser inspection covered both directions, hostile and converted sign
  carriers, and all three detail tiers. No gallery console warnings/errors or
  missing images were observed. Gallery controls now offer Left, Right and
  automatic turning; its layout remains stable while changing image variants.
- Rebuilt the local development draft player with the updated runtime and assets.
  No generator or traversal changes; no production deployment in this pass.
