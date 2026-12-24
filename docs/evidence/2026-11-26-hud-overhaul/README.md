# Gameplay HUD review

The native `before-*` and `after-*` captures use the same Chapter 1 boss-arena
fixture at 320×180, 640×360, and 960×540. The fixture sets player BS to 62,
item power to 74, and the boss to 19/30 so each field meter is visible. The
`rpg-*` captures show the revised BS, trust, and dogma meters. Browser captures
show Chapter 1 gameplay and a Cache Gremlin encounter in the packaged build.

`hud-render-time.json` records warmed native HUD draw medians from 300
interleaved samples per graphics tier. The comparison covers the HUD draw only.
The test logs include the initial regression run and the rerun after updating
two stale assertions for the Feedback row and the platform deck atlas.
