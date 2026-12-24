# Omega Omarchy 0.5.1 · Linux playtest

Run `./omega-omarchy` from this directory. No installation, repository
checkout, compiler, network connection, or system Python is required. This
portable directory writes saves and configuration only under the normal user
data locations documented below; removing the bundle does not remove them.

Useful commands:

```text
./omega-omarchy
./omega-omarchy version
./omega-omarchy dump-identity --seed omega-fixture-1
```

Start the regular campaign with Return at the installer welcome screen.
Use Left and Right to browse seasonal hunts and C to start one. Press R
to load a save. Pause and press X on the Fidelity row to save, or open
the passport with R on the route map and press C there.

Player saves live in `$XDG_DATA_HOME/omega-omarchy/` or
`~/.local/share/omega-omarchy/`. The regular campaign uses `save.json`.
Each seasonal hunt has a separate file named after its seed. Back up this
directory before replacing any saves you want to keep.

All six chapters are open for testing. Expect rough edges. Press F where
you get stuck to prepare a report. You decide whether to share it.

Omega Omarchy is an unofficial parody/fan project. It is not affiliated with,
authorized by, sponsored by, or endorsed by Omarchy or its maintainers. The
code license does not grant rights in third-party names, marks, logos, or any
real person's name, likeness, voice, or persona.

Controls and accessibility guidance are included in `docs/`. Build provenance,
dependency versions, and the source commit are in `BUILD-INFO.json` and
`DEPENDENCIES.json`. License scopes and third-party notices are included beside
this file.

Support and source:
https://github.com/Omega-Omarchy/omega-omarchy
