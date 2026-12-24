# Campaign passport and Appeals Court

Local development build on top of `1e3e8db`, December 12, 2026. The game
still displays 0.1.2. The release number is open. See the
[controls](../../controls.md#campaign-passport-and-appeals-court),
[simulation results](review.json) and [archive checksums](web.json).

![Campaign passport after six rematches](passport.png)

## What changed

The route map offers a full replay and a short field rematch after a win.
Replaying now starts a fresh debate, including the remote penguin in the
finale. Each completed run contributes medals to the passport. A player can
collect all four across visits, but S+ requires 5,500 points and three medals
in one run. A reflected volley pays for each projectile and counts as one
timed parry. The [Walled Garden result](grade.jpg) shows an earned S+.

Each rematch runs the normal field simulation in an isolated court. The
Bureaucrat's opening stamp rewards a two-tile sidestep. The gold kick window
waits until the last stamp has landed. A 2–2 tie goes to Final Argument.
Records prefer fewer strikes, then fewer simulation ticks. Use the passport
save action after playing to keep them. No automatic overwrite occurs.

![Bureaucrat counterkick window after the staggered stamps](counterkick.png)

## What passed

- Six native campaigns across three seeds, with and without deliberate
  parries. All reached the ending, returned to the route map and reloaded
  the passport. The 30 earlier chapter-result reloads also passed.
  Both strategies earned S+ in the Walled Garden on omega-fixture-1.
- From the resulting save, each of the six opponents beat an idle player
  and lost to a controller that read their attacks. The same decisions,
  strikes and elapsed ticks repeated at 16-bit, High and Ultra. Five matches
  finished 3–0. The Distro Commander took a strike off the player. Campaign
  progress stayed unchanged except for the new records. All six records
  survived a save and reload.
- 1,220 Python tests passed across runs. The 1,189 ordinary tests ran in
  parallel groups. A separate asset rebuild produced byte-identical files.
  Thirty asset checks passed there. The test that requires the repository's
  exact source path failed with the temporary asset root and passed against
  the checkout. After the browser layout change, the web tests passed again.
  The website's eight Python checks and 33 JavaScript checks also passed.
- The SDL virtual controller exercised movement, remapped confirm, opening
  the passport, opening an appeal, pausing and exiting.
- Rebuilt and verified 11 archives including a 29,262,654-byte bootstrap,
  82,917,605 bytes across the archives. Checked lengths, SHA-256 and ZIP
  integrity. All 57 packaged Python modules with source counterparts matched.
- In the browser, opened and closed the agent tools, selected the Queen,
  completed setup and entered the first route from the passport. The
  importer no longer overlaps the instructions or leaves a scrollbar during
  play. F6 staged the boss approach. Recruited the Justice Signaler, beat the
  Bureaucrat, earned B at 3,275 rank points, and saved from the passport.
  Started an appeal, paused, resumed, took a strike and exited. The grade
  and route unlocks remained intact. No browser console errors appeared.
  Pygbag still warned about the browser's 1.03125 display scale.

## Reproduce the controller checks

Run from the repository with the project's Python environment. Supply a
disposable output directory. Repeat with fork-in-the-road and penguin-parade,
and omit `--parry` for the standard campaign strategy. Use separate output
directories for each run.

```sh
export PYTHONPATH=src SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
python tools/review_campaign_play.py --seed omega-fixture-1 --parry --render-review --out "$OUTPUT/campaign"
for tier in sixteen-bit high ultra
do
  python tools/review_appeals.py --save "$OUTPUT/campaign/campaign-save.json" --out "$OUTPUT/$tier" --detail "$tier"
done
python tools/review_virtual_controller.py
```

![16-bit verdict](verdict.png)

## Next playtest

The native drivers see simulation state, react more precisely than most people
and skip optional construction. The browser visit covered Chapter 1 using the
arena shortcut. It did not test six chapters of uninterrupted browser play.
Before choosing a release number, watch first-time players discover the jobs,
try the first sidestep and counterkick on a physical pad, and finish a browser
campaign across all asset downloads. Check the timing on a foreground browser
at ordinary display scales. These runs establish no frame-rate improvement.
