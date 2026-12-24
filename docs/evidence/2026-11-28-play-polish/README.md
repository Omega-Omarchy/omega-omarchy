# Foreground and encounter playtest

- **Browser keyboard play:** launched Chapter 1, threw both consumable bombs
  and the reusable Patch Cable, jumped from a metal deck, recruited the Cache
  Gremlin and Justice Signaler, and reached the Package Bureaucrat's arena.
  Landmark shortcuts brought the raised deck and boss approach into reach.
  [Throw](browser-logic-bomb.jpg) · [Metal deck](browser-metal-landing.jpg) ·
  [Boss encounter](browser-bureaucrat.jpg)
- **Native visual checks:** one relay charge across [16-bit](relay-sixteen-bit.png),
  [High](relay-high.png), and [Ultra](relay-ultra.png). Also reviewed an
  [active relay](relay-active.png), a [crumbling foothold](crumbling-foothold.png),
  and [timber](timber-landing.png) and [metal](metal-landing.png) landings.
  A separate live countdown reached the Bureaucrat's third attack and showed
  both staggered warning markers. [Carbon Copy](paired-stamps.png)
- **Campaign:** `tools/review_campaign_play.py --seed omega-fixture-1` drove
  ordinary game inputs through setup, the prologue, all six chapters and
  Goliath's three phases. It performed five chapter-result save-and-reloads
  and returned to the stage map after credits. [Run record](campaign.json)
- **Packaging:** inspected the Chapter 1 archive and compared both new
  material sets, the playable ground atlases, and gameplay modules with the
  development files. The 73,333,979-byte archive contained matching copies.
- **Regression coverage:** 307 distinct checks passed across the gameplay,
  rendering, choreography, checkpoint, environment, and web suites. The broad
  run used the previous archive inventory assertions and passed 305 checks.
  The complete web suite passed after its two assertions were updated for the
  shared traversal atlases.
