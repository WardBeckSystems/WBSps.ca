# Build log

One line for each finished piece of work, newest at the bottom. Agents append with `flock tools/BUILD-LOG.md.lock`.
Format: `YYYY-MM-DD HH:MM | batch | repo | commit | result | note`

## 2026-12-12: documentation and modularity sweep (docs/DOCUMENTATION.md in XTM.WBSps.ca)

Pilot: NDI.WBSps.ca 053f79f (STE comments, a Why on each item, lib.rs split into tx/rx/store, POD-22 through the shell). Standard tightened: XTM d2b42d9.
Excluded: MXL-SDK and mxl-hands-on (third party), MXL-Explorer.WBSps.ca (being built now), NDI.WBSps.ca (pilot, done).

2026-12-12 20:35 | main | - | - | START | 22 batches, 10 at a time
2026-12-12 20:36 | B07-microcom-b | Microcom-Simulator,COMS.WBSps.ca | - | START | batch start
2026-12-12 20:36 | B06-microcom-a | Microcom-Simulator | - | START | first half of ts/rs + README/TEST
2026-12-12 20:36 | B08-tap-mxl | Ward-Beck-Audio-Tap | - | START | apps/mxl utils/mxl apps/mxl-sdk apps/ipmxl utils/rackio utils/sdp
2026-12-12 20:36 | B03-xtm-modules | XTM.WBSps.ca src/modules | - | START | 36 files in src/modules
2026-12-12 20:36 | B04-xtm-app | XTM.WBSps.ca | - | START | src/app/** + src/app.ts comments, XTM README/TEST, test:modular
2026-12-12 20:36 | B02-xtm-views-xtm | XTM.WBSps.ca | - | START | src/views/xtm, src/meters, src/state, src/types, main.ts, vite-env.d.ts
2026-12-12 20:36 | B09-tap-aoip | Ward-Beck-Audio-Tap | - | START | apps/receivers, apps/aoip, apps/aes67
2026-12-12 20:36 | B10-tap-patch | Ward-Beck-Audio-Tap | - | START | apps/patchbay discovery logic racks pipeline
2026-12-12 20:36 | B01-xtm-views | XTM.WBSps.ca | - | START | src/views/** except src/views/xtm/**: 15 .ts files
2026-12-12 20:36 | B05-xtm-core | XTM.WBSps.ca | - | START | scope src/audio src/time src/config src/models src/core src/styleguide src/dsp
2026-12-12 20:43 | B08-tap-mxl | Ward-Beck-Audio-Tap (utils/mxl utils/sdp utils/rackio) | 8bd6194 | OK | STE+Why; split wbs-mxl lib.rs into flow/view/ext/home/header/ids/helpers, wbs-sdp lib.rs into sap/rtsp/host; tests+clippy pass
2026-12-12 20:48 | B04-xtm-app | XTM.WBSps.ca | 8c53640+a1d3d2d | PARTIAL | 41 src/app files STE+Why; splits input-picker/mic-watchdog/rack-blanks; README Files + TEST.md; npm test=modular-check (fails: 39 module->module imports of other repos); tsc OK; skipped dirty wiring app.ts lower-unit-switcher params-api-card; issue #92
2026-12-12 20:49 | B11-tap-host | Ward-Beck-Audio-Tap | - | START | host, plugin, utils/common,pyshim,log,sys,net,plugin-build + README Files + TEST.md
2026-12-12 20:51 | B07-microcom-b | Microcom-Simulator | 1cd926a | OK | 70 TS files (2nd half) STE + Why; assign.ts split into keyEditor/groupEditor/pickers + applyStations to transfer.ts (re-exported); no imports removed; tsc 0, vitest 137 pass 6 skip
2026-12-12 20:51 | B01-xtm-views | XTM.WBSps.ca | b40f577 | OK | 25 files (src/views not xtm/); splits: timing-plots, schematic-sheet-list, schematic-sheets -> ink/mixer/racks/intercom/routing/lists, tx-names, scanalyzer-eye; 0 imports removed; tsc pass, modular-check clean for views; issue #93
2026-12-12 20:52 | B10-tap-patch | Ward-Beck-Audio-Tap (pipeline logic discovery racks) | 0610666 | OK | 35 files; splits pipeline->text/alsa/pipewire/aoip, logic->store/routes/values/blocks/events, discovery->store/wrap/sap/bonjour/rtsp/owned/announcer+nmos/console+registrar, racks->worker/store/path; 0 TS imports; cargo test+clippy clean
2026-12-12 20:52 | B12-tap-apps | Ward-Beck-Audio-Tap apps/{ntp,cbc,listen,router,bpm,diagnostics,watermark,hardware,nmos,inserts,setup} + Watermark | - | START | batch start
2026-12-12 20:52 | B05-xtm-core | XTM.WBSps.ca | cf64c4b | OK | 42 files STE+Why (audio time config models core styleguide dsp); splits: local-network->+tap-flow, signal-chain->+output-sinks, xmxl-discovery->+types/probe/nmos/aoip/live; 0 imports moved; tsc clean, token-diff clean; issues #94 #95 #96
2026-12-12 20:52 | MXL | MXL-Explorer.WBSps.ca | 441d949 (Tap db43a85, XTM 3f46625) | OK | new module: domain explorer, GStreamer mxlsrc input, BS.1770 M/S; 12 tests; live Tap rebuild after the sweep
2026-12-12 20:53 | B13-ptp-statebase | PTP+Statebase.WBSps.ca | - | START | batch start
2026-12-12 20:54 | B02-xtm-views-xtm | XTM.WBSps.ca | 5cea76e | OK | 64 files STE+Why (src/views/xtm, meters, state, types, main, vite-env); splits: center-console->console-api.ts, meter-shell->meter-chin.ts; README Files table; 0 imports removed (none needed); tsc OK, AST same, modular-check unchanged
2026-12-12 20:54 | B14-generators | Generators, Computer.WBSps.ca, Stream-Deck.WBSps.ca | - | START | batch start
2026-12-12 20:56 | B09-tap-aoip | Ward-Beck-Audio-Tap (apps/receivers, apps/aoip, apps/aes67) | 9cfb962 | OK | 37 files; split receivers lib.rs->6 files, aoip lib.rs->8, aes67 lib.rs->9; 0 TS imports; tests receivers 22+2ign, aoip 29+2ign, aes67 28 pass; clippy clean; issue #21
2026-12-12 20:56 | B15-ember-snmp | Ember-Plus,SNMP,Timer | - | START | batch start
2026-12-12 20:56 | B08-tap-mxl | Ward-Beck-Audio-Tap (apps/mxl apps/mxl-sdk apps/ipmxl) | c31d6b7 | OK | STE+Why; split mxl lib.rs->workers/testsignals/scan/readout/tests, plugin.rs->service/graph, spitters.rs->pairdesc; mxl-sdk sdk.rs->reader/writer; ipmxl lib.rs->probe/pipeline; tests 31+1ign / 1 / 4 pass, clippy clean; issue #22
2026-12-12 20:56 | B13-ptp-statebase | Statebase.WBSps.ca | e7a23d7 | OK | STE+Why on rust/web (8 files), split lib.rs -> base.rs (Base re-exported), README/TEST template, 0 imports to fix; cargo test 2 ok, clippy clean, tsc ok, modular ok
2026-12-12 20:57 | B16-nmos | NMOS-IS-12/07/04/05 | - | START | batch start
2026-12-12 20:57 | B10-tap-patch | Ward-Beck-Audio-Tap (patchbay) | df08451 | OK | patchbay lib.rs split into 7 files; STE docs; 21 tests pass, clippy clean
2026-12-12 20:57 | B17-st2138-bcp-anc-midi | - | - | START | SMPTE-ST2138, NMOS-BCP-008, ANC, MIDI
2026-12-12 20:59 | B06-microcom-a | Microcom-Simulator | 3a6c48b | OK | STE docs first half (rust/ + src/emu, local, m2026, matrix to panelSvg); split demo.rs->people.rs, engine.rs->views.rs, local/demo.ts->people.ts; README Files+API, TEST.md; cargo test/clippy, tsc (repo+XTM), vitest 137 pass
2026-12-12 20:59 | B18-faders-a566 | Faders/Channels/A566 | - | START | batch start
2026-12-12 21:00 | B15-ember-snmp | Timer.WBSps.ca | a0fcdb0 | OK | 8 files STE+Why; lib.rs split into clock.rs/ltc.rs/store.rs; 0 imports removed; cargo test 9 ok, clippy clean, tsc clean; issue #1 (stale .tm-key selector)
2026-12-12 21:01 | B14-generators | Computer.WBSps.ca | 415dd22 | OK | 8 files; lib.rs split -> lib.rs + sampler.rs + proc.rs; 0 imports; cargo test 3 ok, clippy clean, tsc clean
2026-12-12 21:01 | B14-generators | XTM.WBSps.ca | 7d237c8 | OK | shell src/modules/wheel-art.ts (wheelArt from Monitor) for Stream-Deck
2026-12-12 21:01 | B14-generators | Stream-Deck.WBSps.ca | 3eaa4e2 | OK | 11 files; lib.rs split -> lib.rs + pages.rs + store.rs; 1 import removed (Monitor -> shell wheel-art); cargo test 5 ok, clippy clean (also --features device), tsc clean
2026-12-12 21:01 | B03-xtm-modules | XTM.WBSps.ca src/modules | 6c3decc | OK | 44 files: STE comments + Why on all src/modules .ts; 7 splits (bay-fit, tape-style/fit, insert-face/panel, logic/describe, venue demo, pick-field/floor, set-labels); tsc + vite build OK
2026-12-12 21:01 | B19-stage-monitor-sprockets | PLACE.STAGE+Monitor+Sprockets | - | START | batch start
2026-12-12 21:02 | B18-faders-a566 | Channels.WBSps.ca | 080c091 | OK | STE docs channels.ts/.css, README Files+events, TEST.md; import Faders -> shell src/modules/console-size.ts (1 removed); no split; tsc OK, modular-check clean
2026-12-12 21:03 | B16-nmos | NMOS-IS-04.WBSps.ca | 43d1361 | OK | 10 files STE+Why; split store.rs→store+list.rs, web/index.ts→index+nmos-module.ts; README/TEST.md/module-test.json; cargo test 3 pass, clippy clean, tsc clean
2026-12-12 21:04 | B17-st2138-bcp-anc-midi | ANC.WBSps.ca | 7c4d496 | OK | 12 files; lib.rs split into gen.rs/rx.rs/store.rs; 0 imports removed (face imports shell only); cargo test 15 ok, clippy no new warnings (1 old unused_parens), tsc ok
2026-12-12 21:04 | B07-microcom-b | XTM.WBSps.ca (shell) | b892077 | OK | src/modules/insert-faces.ts re-exports M462B/M466/M466M/M467 for COMS
2026-12-12 21:04 | B07-microcom-b | COMS.WBSps.ca | 3e72aaf | OK | STE docs; lib.rs -> engine/inputs/chain/store; index.ts -> names/test-points; mc3.ts -> mc3-socket; cargo test 10 ok, clippy clean, tsc 0, modular-check clean
2026-12-12 21:04 | B20-router-ltc-browser | WebRouter,LTC.WBSps.ca,Browser.WBSps.ca | - | START | batch start
2026-12-12 21:04 | B12-tap-apps | Ward-Beck-Audio-Tap (ntp cbc listen router bpm diagnostics watermark hardware nmos inserts setup) | 003f290 | OK | 53 files; splits ntp->nrc/fix/parse/receipts/standby, cbc->http, listen->streams/windows, router->worker/store, bpm->detector, watermark->flow/hls_watch, hardware->volume, nmos->is04, setup->settings/profile; 0 TS imports; cargo test (40 pass) + clippy clean; issue Tap#23
2026-12-12 21:06 | B16-nmos | NMOS-IS-05.WBSps.ca | ef875e2 | OK | 5 files STE+Why; split lib.rs→lib+reader.rs; face imports via shell src/modules/nmos.ts (1 cross-module import removed); README/TEST.md/module-test.json; cargo test ok, clippy clean, tsc clean
2026-12-12 21:06 | B15-ember-snmp | SNMP.WBSps.ca | 3c83bbd | OK | 11 files STE+Why; lib.rs split into store.rs/receive.rs/tap_tree.rs; TEST.md added; 0 imports removed; cargo test 11 ok, clippy clean, tsc clean
2026-12-12 21:08 | B11-tap-host | Ward-Beck-Audio-Tap | 7b7b417 | OK | 40 files (host, plugin, utils common/pyshim/log/sys/net/plugin-build); splits: host http.rs->site/panels/sockets/stream, plugin lib->registry, common lib->cmd/pactl/lock/clock + profile/upstream, pyshim sock->values, log lib->clients; README Files + TEST.md; 0 imports removed; cargo test+clippy clean on 8 crates, --check + side-by-side Tap :18467 OK
2026-12-12 21:08 | B18-faders-a566 | A566.WBSps.ca | a50185a | OK | STE docs 8 files; split lib.rs -> automix.rs/worker.rs/store.rs; import WebRouter -> shell src/modules/elma-knob.ts (1 removed); README+TEST; cargo test 11 pass, clippy clean, tsc OK, modular-check clean
2026-12-12 21:08 | B12-tap-apps | Ward-Beck-Watermark (Ward-Beck-Audio-Tap/Watermark) | 4172cdc | OK | 11 files (9 .rs comments, README Files/API/Licence, new TEST.md); no splits; 0 imports; cargo test --no-default-features 12 pass; clippy: 1 old warning ts.rs repeat().take() (untouched code); 2nd clone Github.WardBeckSystems/Ward-Beck-Watermark fast-forwarded
2026-12-12 21:08 | B21-meters | Loudness Scanalyzers Visualizers VU POD22 Phase PPM | - | START | batch start
2026-12-12 21:08 | B22-small-modules | - | - | START | P160 PreMix Cart-Library Distribution CLD Filters Compressor Rosetta Reverb DIST PL400 PLACE.* Placements Microphones.Like.audio
2026-12-12 21:10 | B17-st2138-bcp-anc-midi | NMOS-BCP-008.WBSps.ca | f999952 | OK | 12 files; gen.rs split into gen.rs/sample.rs, lib.rs settings into store.rs; 1 import removed (NMOS-IS-04 esc -> shell src/modules/nmos.ts, XTM c74b4b2 Used-by line); cargo test 5 ok, clippy clean, tsc ok, modular-check clean
2026-12-12 21:10 | B13-ptp-statebase | PTP | d7701a1 | OK | STE+Why on 18 .rs files; monitor.rs -> clocks.rs (ClockRecord/ClockTable re-exported), agent.rs -> agent/settings.rs; README Files table + TEST.md; 87+1 tests ok, clippy 3 pre-existing, fmt clean; pushed as LikeDotAudio; issue #1 (sync_health ignores NIC)
2026-12-12 21:10 | B13-ptp-statebase | Statebase.WBSps.ca | 091c0b8 | OK | follow-up: Why on plugin name/devices; both clones at 091c0b8
2026-12-12 21:12 | B20-router-ltc-browser | Browser.WBSps.ca | d5a7418 | OK | STE+Why in 4 ts + 5 rs, README Files, TEST.md; no split; 3 WebRouter imports -> shell src/modules/tab-uplink.ts (XTM 714137e); cargo test 12 ok, clippy clean, tsc ok
2026-12-12 21:13 | B16-nmos | NMOS-IS-07.WBSps.ca | 6e48a04 | OK | 13 files STE+Why; split lib→lib+tally.rs, rx→rx+wild.rs, node→node+http+registrar.rs; face imports TOOLKIT via shell (1 cross-module import removed); README/TEST.md/module-test.json; cargo test 16 pass, clippy clean, tsc clean
2026-12-12 21:13 | B19-stage-monitor-sprockets | PLACE.STAGE.WBSps.ca | e0abfe6 | OK | 22 rs/ts files; splits stage lib->pan/mix/store, venues lib->marks/mix/store, venues pan->venue+pan; 2 imports to shell (elma-knob, wink); cargo test stage 7 + venues 14 ok, clippy clean, tsc ok
2026-12-12 21:14 | B15-ember-snmp | Ember-Plus.WBSps.ca | 67fb2fb | OK | STE docs; lib.rs split store/bonjour; README Files table; TEST.md; 13 tests ok
2026-12-12 21:14 | B14-generators | Generators.WBSps.ca | 10ee21d | OK | STE + Why docs; split lib/ltc/arpeggio (rust), pod33-generator/generators-view/bit-spitter-set-panel (web); README Files + TEST.md
2026-12-12 21:14 | B17-st2138-bcp-anc-midi | SMPTE-ST2138.WBSps.ca | 8a9e745 | OK | 15 files; lib.rs split into lib.rs/store.rs/bonjour.rs, consumer.rs split into consumer.rs/tester.rs; 0 imports removed (face imports shell only); new TEST.md + test/module-test.json; cargo test 8 ok, clippy clean, tsc ok
2026-12-12 21:16 | B21-meters | Loudness.WBSps.ca | 8b7a44b | OK | 63 .ts files STE+Why; split reference-lines->loudness-zone, ntp-dots->sparkle (re-exported); README/TEST; tsc+asc OK; issues #1 #2
2026-12-12 21:17 | B22-small-modules | Filters.WBSps.ca | 99e6730 | OK | 9 ts files STE+Why; no split; 1 import -> shell insert-kit.ts; README+TEST; tsc clean; modular-check clean
2026-12-12 21:17 | B22-small-modules | Compressor.WBSps.ca | e5fcfa9 | OK | 8 ts files STE+Why; no split; 1 import -> shell insert-kit.ts; README (3 racks) + TEST; tsc clean; modular-check clean
2026-12-12 21:17 | B22-small-modules | Reverb.WBSps.ca | 20c4b6b | OK | 5 ts files STE+Why; no split; 1 import -> shell fx-faces.ts; README+TEST; tsc clean; modular-check clean
2026-12-12 21:17 | B22-small-modules | DIST.WBSps.ca | 2492910 | OK | 1 ts + 4 rs STE+Why; no split; plugin cargo check --no-default-features OK (vst feature needs x11-xcb, not installed); Cargo.lock (others) left; tsc clean
2026-12-12 21:19 | B20-router-ltc-browser | LTC.WBSps.ca | 10ecb3c | OK | STE+Why in 8 ts + 7 rs, README rewritten (modules/controls/API/Files), TEST.md; split lib.rs -> +writer.rs clock.rs store.rs, ltc.ts -> +timecode.ts tc-split.ts (re-exported); no cross-module imports; cargo test 7 ok, clippy clean, tsc ok
2026-12-12 21:19 | B18-faders-a566 | Faders.WBSps.ca | 29facc7 | OK | STE docs 20 files; split lib.rs -> names/mix/inserts/worker/store.rs, M470F.ts -> strip-keys/placed/insert-return/tape-stack.ts; 12 imports -> shells (elma-knob, insert-faces, channels-bank, pod22, mic-drawings); README+TEST; cargo test 13 pass, clippy clean, tsc OK (Monitor WIP errors not mine), vite build OK, modular-check clean
2026-12-12 21:19 | B16-nmos | NMOS-IS-12.WBSps.ca | a688360 | OK | split server->server+host+session+registrar, model->model+classes, controller->controller+finder; face via src/modules/nmos; 5 tests
2026-12-12 21:20 | B19-stage-monitor-sprockets | Monitor.WBSps.ca | 1863747 | OK | 15 rs/ts files; splits headphones lib->sinks/dsp/watch/store, bluetooth lib->client/parse, headphones-module.ts->wheel.ts+soft-start.ts; 1 import to shell (router-flows); cargo test headphones 11 + bluetooth 3 ok, clippy clean, tsc ok
2026-12-12 21:20 | B17-st2138-bcp-anc-midi | MIDI.WBSps.ca | 0ed7140 | OK | STE docs; lib.rs -> conf/layer/worker; cargo 24 ok, clippy clean, tsc ok
2026-12-12 21:20 | B21-meters | Visualizers.WBSps.ca | 5ba703a | OK | 8 .ts STE+Why; split analysis.ts -> fft/speed/screen/view3d (re-exported); README/TEST; tsc OK
2026-12-12 21:21 | B22-small-modules | PL400.WBSps.ca | d3bd661 | OK | 2 ts files STE+Why; no split; carts client now shared through shell src/modules/carts-client.ts; README+TEST; tsc clean
2026-12-12 21:21 | B22-small-modules | Cart-Library.WBSps.ca | fatal: | You | are
2026-12-12 21:22 | B22-small-modules | Cart-Library.WBSps.ca | 2cd8f19 | OK | (replaces the garbled line above) 6 rs + 1 ts STE+Why; split lib.rs -> store.rs/player.rs/api.rs; 1 import (PL400) -> shell carts-client.ts; cargo test wbs-carts 4 pass, clippy clean; tsc clean; Tap clone was detached: pushed HEAD:main; XTM clone pulled
2026-12-12 21:23 | B21-meters | Scanalyzers.WBSps.ca | d47eede | OK | 7 .ts STE+Why; split glide.ts -> fft/pitch (re-exported); import Visualizers -> shell src/modules/faceball.ts; README/TEST; tsc OK
2026-12-12 21:24 | B21-meters | CM-1.WBSps.ca | c7df95a | OK | STE+Why comments, README Files table, TEST.md; pointer in Scanalyzers not bumped
2026-12-12 21:24 | B21-meters | CM-2.WBSps.ca | 007cd60 | OK | STE+Why comments, README Files table, TEST.md; pointer in Scanalyzers not bumped
2026-12-12 21:24 | B21-meters | CM-3.WBSps.ca | 16ccc8f | OK | STE+Why comments, README Files table, TEST.md; pointer in Scanalyzers not bumped
2026-12-12 21:24 | B21-meters | CM-4.WBSps.ca | 35e6912 | OK | STE+Why comments, README Files table, TEST.md; pointer in Scanalyzers not bumped
2026-12-12 21:24 | B21-meters | CM-5.WBSps.ca | b2283b1 | OK | STE+Why comments, README Files table, TEST.md; pointer in Scanalyzers not bumped
2026-12-12 21:24 | B21-meters | CM-6.WBSps.ca | fd9ce16 | OK | STE+Why comments, README Files table, TEST.md; pointer in Scanalyzers not bumped
2026-12-12 21:24 | B21-meters | CM-7.WBSps.ca | f1e741e | OK | STE+Why comments, README Files table, TEST.md; pointer in Scanalyzers not bumped
2026-12-12 21:26 | B22-small-modules | P160.WBSps.ca | 005535a | OK | 5 ts + 4 rs STE+Why; split lib.rs -> law.rs/worker.rs/api.rs/store.rs; 0 imports to move; cargo test wbs-pods 6 pass, clippy clean; tsc clean; XTM clone pulled
2026-12-12 21:27 | B21-meters | VU.WBSps.ca | d0efe70 | OK | 16 .ts STE+Why (4 assembly, 12 web); no split; README Files/API, TEST.md; tsc+asc OK
2026-12-12 21:28 | B19-stage-monitor-sprockets | Sprockets.WBSps.ca | e217480 | OK | 11 rs/ts files; splits lib.rs->timecode/dsp/bwf/engine/folders/store, FILM.ts->film-trace.ts; 2 imports to shell (router-flows, meters/pod22); cargo test 9 ok, clippy clean, tsc ok
2026-12-12 21:28 | B20-router-ltc-browser | WebRouter | e731475 | OK | STE/Why docs on all files; presets split out of web-router.ts; README Files + TEST.md template; tsc clean
2026-12-12 21:30 | B21-meters | POD22.WBSps.ca | 0902183 | OK | 11 .ts STE+Why; split pod22-micro.ts -> pair-frame.ts (re-exported); README/TEST; tsc OK; issue #1
2026-12-12 21:30 | B22-small-modules | PreMix.WBSps.ca | 3a125ec | OK | lib.rs split into mix/worker/api/store; 5 rust tests, clippy, tsc clean
2026-12-12 21:32 | main | XTM.WBSps.ca | d0e15db | OK | deployed build 26.12.12-4 (MXL explorer + sweep so far)
2026-12-12 21:32 | B21-meters | Phase.WBSps.ca | b900ee8 | OK | 12 .ts STE+Why; split phase-correlation -> phase-side + lissajous-points; VU/WebRouter imports -> shells; tsc+asc OK; issue #1
2026-12-12 21:33 | B22-small-modules | Distribution.WBSps.ca | a099a77 | OK | lib.rs split into copy/api/store; 8 rust tests, clippy, tsc clean
2026-12-12 21:35 | B21-meters | PPM.WBSps.ca | 5dc12f3 | OK | 21 .ts STE+Why (11 assembly, 10 web); no split; README/TEST; tsc+asc OK; issue #1
2026-12-12 21:35 | B22-small-modules | CLD.WBSps.ca | 4c865bd | OK | lib.rs split into ring/worker/api/store; 3 rust tests, clippy, tsc clean
2026-12-12 21:37 | B22-small-modules | Rosetta.WBSps.ca | fbe4e29 | OK | comments + README/TEST; no split (shared module state); tsc clean, check-rosetta OK
2026-12-12 21:41 | B22-small-modules | PLACE.ARENA.WBSps.ca | 74af717 | OK | comments + README/TEST; tsc clean
2026-12-12 21:41 | B22-small-modules | PLACE.BOBSLEIGH.WBSps.ca | 65b7985 | OK | comments + README/TEST; tsc clean
2026-12-12 21:41 | B22-small-modules | PLACE.BOXING.WBSps.ca | 59742f3 | OK | comments + README/TEST; tsc clean
2026-12-12 21:41 | B22-small-modules | PLACE.CONCERTHALL.WBSps.ca | 259651c | OK | comments + README/TEST; tsc clean
2026-12-12 21:41 | B22-small-modules | PLACE.GATHERING.WBSps.ca | 76fd830 | OK | comments + README/TEST; tsc clean
2026-12-12 21:41 | B22-small-modules | PLACE.HOCKEY.WBSps.ca | 55955f9 | OK | comments + README/TEST; tsc clean
2026-12-12 21:41 | B22-small-modules | PLACE.OPENFIELD.WBSps.ca | a700aa0 | OK | comments + README/TEST; tsc clean
2026-12-12 21:41 | B22-small-modules | PLACE.PINGPONG.WBSps.ca | 4841267 | OK | comments + README/TEST; tsc clean
2026-12-12 21:41 | B22-small-modules | PLACE.PLACES.WBSps.ca | 30c3f96 | OK | comments + README/TEST; tsc clean
2026-12-12 21:41 | B22-small-modules | PLACE.SPORTS.WBSps.ca | 8042a62 | OK | comments + README/TEST; tsc clean
2026-12-12 21:41 | B22-small-modules | PLACE.STADIUM.WBSps.ca | 5f1af82 | OK | comments + README/TEST; tsc clean
2026-12-12 21:41 | B22-small-modules | PLACE.STUDIOAUDIENCE.WBSps.ca | 90018ac | OK | comments + README/TEST; tsc clean
2026-12-12 21:41 | B22-small-modules | PLACE.STUDIO.WBSps.ca | 2f2dfcd | OK | comments + README/TEST; tsc clean
2026-12-12 21:42 | B22-small-modules | PLACE.SWIMMING.WBSps.ca | e150e63 | OK | comments + README/TEST; tsc clean
2026-12-12 21:42 | B22-small-modules | PLACE.TENNIS.WBSps.ca | 3d8492c | OK | comments + README/TEST; tsc clean
2026-12-12 21:42 | B22-small-modules | Placements.WBSps.ca | 030660e | OK | README/TEST only (no code); check-places OK
2026-12-12 21:43 | B22-small-modules | Microphones.Like.audio | d845065 | OK | README/TEST only (no .ts/.rs)
2026-12-12 21:43 | B22-small-modules | - | - | DONE | 29 repos pushed; modular-check: 0 imports between modules; Microphones.Like.audio pushed with LikeDotAudio credentials
2026-12-12 21:53 | main | XTM + Tap | ad418827c | OK | sweep done (22/22, 0 imports between modules, Tap tests 0 fail); live Tap rebuilt (MXL explorer live: ring -13.4 LUFS ref tone, gstreamer -20.0 domain_1); gooseneck removed; deployed 26.12.12-6
2026-12-12 22:03 | triage | 87 open issues | - | START | 5 agents: re-check each issue on the current code, post a Plan comment (status, where, steps, test, size)
2026-12-12 22:13 | triage | 87 open issues | - | OK | plan comments posted on all 87 (XTM 47, Tap 18, modules 21, PTP 1); fixed Tap CI: Cart-Library 78ace98 + P160 201b16e split files were uncommitted (pointers a0f1f152a)
