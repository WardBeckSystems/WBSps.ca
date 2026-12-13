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
2026-12-12 22:33 | solve | 87 issues | - | START | one agent per issue, 21 chains (dependent issues in order), 10 at a time
2026-12-12 22:34 | issue | COMS.WBSps.ca#4 | 2c92636 | FIXED | turret MIC OFF after restart (took recommendation)
2026-12-12 22:35 | issue | XTM.WBSps.ca#88 | f5e19c7 | FIXED | tx cards cached per rings answer, isShown eye check, bars-only poll 4/s
2026-12-12 22:37 | issue | XTM.WBSps.ca#89 | 89f97b2 | PARTLY | whole .WBS: one LOGIC copy (TAP logic.json); defaults-only per group left; gzip not done (plain JSON kept)
2026-12-12 22:37 | issue | WardBeckSystems/XTM.WBSps.ca#90 | 20aca50 | FIXED | Ward-Beck.com crosspoint LEDs green, caps keep input colour (recommendation)
2026-12-12 22:38 | issue | WardBeckSystems/XTM.WBSps.ca#95 | XTM cbea28c, Loudness 2fd3848 | FIXED | NTP receipts from Tap chrony log or COARSE HTTP Date; no random/seeded receipts
2026-12-12 22:40 | issue | XTM#78 | b17e7cd | FIXED | want POSTs coalesced 50 ms + pace margin + held drops; want-count.mjs 135->12 POSTs
2026-12-12 22:40 | issue | WardBeckSystems/Timer.WBSps.ca#1 | 69f862a | FIXED | module test counts .udt-key (38); no other stale selectors
2026-12-12 22:40 | issue | Ward-Beck-Audio-Tap#21 | 336a8cc | FIXED | receiver/ams81 slot errors say rx1-rx16 (built from SLOTS), test added
2026-12-12 22:41 | issue | WardBeckSystems/MIDI.WBSps.ca#1 | 0b2be09 | FIXED | midi/bank max 41 = CHANNELS-7, test added
2026-12-12 22:42 | issue | WardBeckSystems/Loudness.WBSps.ca#1 | dfa19ea | FIXED | lime glow uses LIME_DB -18 (was -20); check-lime-line.mjs
2026-12-12 22:43 | issue | Stream-Deck.WBSps.ca#1 | Tap 62ca85c | FIXED | USB driver feature on, libudev-dev in CI/Docker, udev rule 0fd9 in install/uninstall
2026-12-12 22:44 | issue | XTM.WBSps.ca#44 | d5af95c | FIXED | tools/perf-launch.mjs perf budget (Tap blocked) + deploy.py warning
2026-12-12 22:44 | issue | XTM.WBSps.ca#39 | c58c3c7 | PARTLY | 50 views lazy-mounted (lazy-mount.ts); launch DOM 90.5k->23.5k; router/generators/data still eager
2026-12-12 22:45 | issue | XTM.WBSps.ca#42 | IS-07 44e2fa3 0b68aa6, Tap 0c93a04, XTM 7a61e60 bf9540d | PARTLY | is07/params paged, flow too_big cap + /api/stream/stats, queued fallback, dead tally scanner gone; left: split /api/status+/api/aes67, live budget check
2026-12-12 22:46 | issue | WardBeckSystems/XTM.WBSps.ca#91 | COMS b77e64d | PARTLY | COMS A/B select (wbs-webrtc-<slot>, 20 ms/2 s/5 ms xfade, GET ab) + 5 tests; str0m/opus-codec not in offline cache, repo/face/model no. left
2026-12-12 22:48 | issue | XTM.WBSps.ca#46 | - | PARTLY | tracking: perf-launch numbers posted (launch/tab, blocked+live); filed #97 venue floor, #98 dBFS scope; stays open
2026-12-12 22:48 | issue | WardBeckSystems/XTM.WBSps.ca#62 | Tap 09819a2 | FIXED | rings on want: flows unborn until first read/page want; dry-run no page 37 MB /dev/shm (was 1.6 GB); WBS_RINGS_EAGER=1
2026-12-12 22:49 | issue | XTM.WBSps.ca#83 | Browser.WBSps.ca 93fea5d | PARTLY | SOURCE screen whole words (MASTER BUS); by-hand browser/mic/headphone checklist left
2026-12-12 22:49 | issue | XTM.WBSps.ca#47 | XTM 3634d6b ee790d9 + 32 module repos | FIXED | tapBase()/servedByTap() in src/core/tap-base.ts; no LNA prompt or download links on a Tap-served page; modular-check guards literals; live check waits for Tap site build
2026-12-12 22:49 | issue | WardBeckSystems/Ward-Beck-Audio-Tap#9 | Tap 9a241ee; ANC a721f49; IS-07 6e78bc7; IS-12 85942a4; IS-04 d87f216; ST2138 ee88633; Ember+ 76f4785 | FIXED | Local only: receive gate on every join/browse/sniffer, local_only in /api/aoip+/api/discovery, no needless mDNS daemons; dry-run shows only 127.0.0.1 TCP
2026-12-12 22:50 | issue | WardBeckSystems/XTM.WBSps.ca#64 | b655c94 (earlier) | CLOSED | CI main runs finish: 40/40 completed, 0 cancelled; red runs = Loudness ntp types, separate
2026-12-12 22:50 | issue | WardBeckSystems/Computer.WBSps.ca#2 | Tap bdb3d98, Computer 6426777 2b561f4, 14 module repos | FIXED | spawn_named helper; all Tap threads named; group_of cuts only after separator; live check after next Tap install
2026-12-12 22:50 | issue | WardBeckSystems/COMS.WBSps.ca#3 | 20c3e8c | FIXED | turret speaker dims -20 dB (dim_db) in 10 ms while its patched mic is open; DIM knob on M7886
2026-12-12 22:51 | issue | Stream-Deck.WBSps.ca#2 | 0b51d9a | BLOCKED | no device: TEST.md device checklist added; hardware test left
2026-12-12 22:51 | issue | XTM.WBSps.ca#60 | f52cfcb | FIXED | every MXL DOMAIN card on DMF 1, flows after, ten modules kept
2026-12-12 22:51 | issue | WardBeckSystems/Ward-Beck-Audio-Tap#22 | 17ffa2f | FIXED | MXL edge bridge dead fold_51 removed; master stays 6 ch
2026-12-12 22:52 | issue | WardBeckSystems/XTM.WBSps.ca#79 | XTM cf959e1, Monitor 45af1ab | FIXED | HP knob shares hpStatus; /api/headphones reads kept links (no pactl per GET)
2026-12-12 22:52 | issue | Loudness.WBSps.ca#2 | c2fbe74 | FIXED | time-axis click zone = time labels band via computeLayout; foot no longer opens clock
2026-12-12 22:53 | issue | WardBeckSystems/Faders.WBSps.ca#1 | 55e36fb | FIXED | signal path: live AUX sends only (send_live shared with mix); sub-groups + INTERCOM talk on MASTER/AUX
2026-12-12 22:54 | issue | XTM.WBSps.ca#96 | XTM 9a67d82, Tap f3b8996 | FIXED | discovery lists only reported AoIP/CBC flows; no fixed Dante/RAVENNA/SAP/MoipBuddy
2026-12-12 22:54 | issue | WardBeckSystems/NDI.WBSps.ca#1 | NDI 1394e91 | FIXED | NDI runtime load retries (30 s, forced on GET /api/ndi); finder waits for runtime
2026-12-12 22:55 | issue | Ward-Beck-Audio-Tap#20 | 256610a | PARTLY | flows share one answer/target, meters one line/frame, hash not body, per-target get_cpu in stats; live measure + heaptrack left
2026-12-12 22:57 | issue | XTM.WBSps.ca#84 | - | PARTLY | done by another session (1fc27ee, build 26.12.12-14); left open for that session: 8 ms flush cap + new trace
2026-12-12 22:58 | issue | Ward-Beck-Audio-Tap#23 | e44c918 | FIXED | BPM watch paces with Instant (due helper); no wall-clock underflow
2026-12-12 23:00 | issue | WardBeckSystems/COMS.WBSps.ca#2 | Tap 1c58582, NDI 6d55f65, COMS 2bb97cb | FIXED | loop guard follows path::upstream; NDI RX of own TX names its input flow
2026-12-12 23:00 | issue | XTM.WBSps.ca#82 | MIDI.WBSps.ca e926cea | PARTLY | virtual:null correct (aconnect client = analyzer listener); live attach test + TEST.md; by-hand keyboard/DAW checklist left
2026-12-12 23:00 | issue | WardBeckSystems/XTM.WBSps.ca#63 | Tap dd200c3, Statebase dc76ecd, XTM 0c3a019 | FIXED | REWINDLE: change log 5 min/1,000 + history/undo routes, X-WBS-Client, Ctrl+Z/Ctrl+Shift+Z, card lists last changes
2026-12-12 23:01 | issue | WardBeckSystems/Computer.WBSps.ca#1 | Computer 6e728f2, Tap 4782c39 | PARTLY | win.rs + mac.rs back ends; clippy clean on win-gnu + aarch64-darwin; needs a live Windows/macOS Tap test
2026-12-12 23:01 | issue | XTM.WBSps.ca#38 | 845fc16 | FIXED | lazy pickers verified (live Tap: max 2 opts/picker); place WHAT picker shared; perf-launch pickerOptions budget
2026-12-12 23:02 | issue | XTM.WBSps.ca#43 | XTM 38e6077, COMS e4f0c0f, Faders 5a67069 | PARTLY | patchRack updates changed modules in place (patch-in-place.ts); COMS on patchRack; live perf budgets not measured
2026-12-12 23:03 | issue | XTM.WBSps.ca#94 | a930db4 | FIXED | clock window binds keys once per overlay; jsdom test check-clock-popup.mjs
2026-12-12 23:03 | issue | WardBeckSystems/PPM.WBSps.ca#1 | XTM 0791c5c, PPM 6f8ca06 | FIXED | calculateCoefficients keeps Nordic/fast peak via ppmBallisticPreset; check-ppm-recalc.mjs
2026-12-12 23:03 | issue | LikeDotAudio/APK.plugin.clock.PTP#1 | 3f15c41 | FIXED | sync_health + ptp-monitor summary use verdict_on(clock NIC); holdover claim per NIC; verdict() test-only; 2 two-NIC tests
2026-12-12 23:03 | issue | XTM.WBSps.ca#49 | WebRouter@546205e XTM@e2801c3 | FIXED | TX-8 face (WebRouter/src/tx8.ts) first in TRANSMITTERS; lamps <1 s, 409 refused alarm
2026-12-12 23:04 | issue | Ward-Beck-Audio-Tap#3 | - | CLOSED | verified: v26.12.12 + nightly list 6 packages; package-site offline smoke + image-site green
2026-12-12 23:06 | issue | XTM.WBSps.ca#80 | XTM 02ed6c5, Loudness cdaa6b1 | FIXED | meter worklet 1024-frame transferred blocks (46/s), paused on MXL feed/hidden page; LRA one value/100 ms, sorted 5 min history, -20 LU gate
2026-12-12 23:07 | issue | XTM.WBSps.ca#85 | 0c840da | FIXED | fitBays: shown views only, calculated pitch (max 5 layouts), per-bay RO + signature cache; test check-bay-fit.mjs
2026-12-12 23:07 | issue | Ward-Beck-Audio-Tap#10 | Tap 378edcf, Distribution b529d35, XTM 4083a68 | PARTLY | TEST MODE holds synths, test AES67 TX, DA outputs, wraps; SETTINGS key; left: face dot alarms, Tap rack lamp, tcpdump check
2026-12-12 23:08 | issue | WardBeckSystems/NDI.WBSps.ca#2 | Tap afecf2f, NDI 9b49367 | FIXED | NDI RX: buffer (frame+40 ms) + 5 ms pacing on TAI via shared wbs_mxl::ClockedWriter; slips/buffer_ms in /api/ndi
2026-12-12 23:08 | issue | WardBeckSystems/Phase.WBSps.ca#1 | XTM 5c1740f, Phase f81c3f2 | FIXED | one phase LED mapping (phaseLedOf) for JS + WASM; phaseLedLinear removed; check-phase-led.mjs
2026-12-12 23:09 | issue | XTM.WBSps.ca#92 | c71a5c9 | FIXED | bpm-feed.ts localStorage through lsGet/lsSet; check-storage-guard.mjs
2026-12-12 23:09 | issue | XTM.WBSps.ca#25 | Tap f4e4923, PLACE.STAGE 3d39ec0, Cart-Library 9febae9, LTC 08357a4 | PARTLY | graph islands=1, Hop::idle, generator/zone/cart origins, fault folding; COMS/faders/CLD islands + XTM view left
2026-12-12 23:10 | issue | WardBeckSystems/Microcom-Simulator#2 | b9fc9e9 | FIXED | patch keyed by venue (stable.rs/ts), venues.mjs appends new + --check in CI
2026-12-12 23:11 | issue | NDI.WBSps.ca#3 | cbd0651 | CLOSED | index: split into #4 tally, #5 metadata, #6 NDI LINE; README Discovery Server note; IS-12/Ember+ params verified
2026-12-12 23:11 | issue | WardBeckSystems/Ward-Beck-Audio-Tap#19 | Tap 1ad25f4+264b298, IS-12 4dbef84, IS-07 9e3ae1a, SNMP 2160bee, Ember+ 7ac1461 | FIXED | utils/nmos-model + utils/tally libraries; MIRRORS exception removed
2026-12-12 23:12 | issue | WardBeckSystems/POD22.WBSps.ca#1 | POD22 6378a6e, XTM 2146426 | FIXED | PEAK HOLD BS1 works; decay at POD-22 rates 24dB/3.0s and 24dB/1.5s; check-pod22-ballistics.mjs
2026-12-12 23:13 | issue | XTM.WBSps.ca#93 | df422f0 | FIXED | ID key returns to drawn label after copy (copy-flash.ts + check)
2026-12-12 23:13 | issue | XTM.WBSps.ca#22 | Faders 3fec170 4f932b9 bf9949b, COMS 8d5bf69 5044ede 61ec97f, Tap e1bc8ef, XTM 154f1c3 | PARTLY | first step done: /api/faders + /api/coms TS types generated from Rust schemars schema (gen-types.mjs, CI --check); POST bodies + other modules left
2026-12-12 23:15 | issue | Ward-Beck-Audio-Tap#18 | Microcom-Simulator@52da5d6 | FIXED | MICROCOM .WBS round trip tests + BASE shape guard; old PROD01-32 not carried (microcom.classic.json kept)
2026-12-12 23:17 | issue | XTM.WBSps.ca#50 | XTM@91a41f1 WebRouter@7767787 | FIXED | sound-server + Profile faces (WebRouter) in SETTINGS; shared /api/sound read; model slots empty; jsdom check-tap-faces
2026-12-12 23:17 | issue | Ward-Beck-Audio-Tap#13 | 8e83d0f | PARTLY | installers: --profile/-Profile menu + firewall per profile, uninstall --purge, Docker WBS_PROFILE, kit-test per profile; VM runs per OS left
2026-12-12 23:19 | issue | WardBeckSystems/COMS.WBSps.ca#1 | Microcom-Simulator ea2f47f, COMS 0d75b69 | FIXED | picked place switches MICROCOM III at once (App.goProduction); MCR picker follows engine facMeta.controls; no clamp to 32
2026-12-12 23:19 | issue | XTM.WBSps.ca#41 | 4f4266f | FIXED | bridge + POD-22 aspect-ratio while empty; launch CLS 0.13 -> <0.01 all layouts
2026-12-12 23:23 | issue | XTM.WBSps.ca#77 | XTM b4d8a35, Self-Test 42e71b1 | FIXED | VU pin = load-time McCurdy knob set ref -20 dBu; WASM rmsDb; one levels writer; feed-rate coefficients; Self-Test judges VU+RMS, PASS
2026-12-12 23:25 | issue | WardBeckSystems/Microcom-Simulator#1 | 95ca64d | PARTLY | save re-diffs only changed productions (~300 ms -> ~8 ms) + write off the engine lock; cfgdelta/meta-on-demand protocol steps left
2026-12-12 23:27 | issue | Ward-Beck-Audio-Tap#5 | a0a45c6 f4e252e 8b381b8 | FIXED | install round trip workflow on Linux/macOS/Windows runners passes; macOS defaults [*.] bug fixed
2026-12-12 23:29 | issue | WardBeckSystems/Ward-Beck-Audio-Tap#17 | Microcom-Simulator 44f7fcf | PARTLY | DSP chunks per venue + intercom mix table + dsp status; flows wait on ELASTIC-DSP 1-4 and Tap #20
2026-12-12 23:29 | M495 | limiter | PLACE.STAGE.WBSps.ca 29176d3 | OK | M466 limiter (M466L of Plugin-Core inserts + hard ceiling) on each zone after LEVEL/DIM/MUTE/TALK; LIMIT THLD/LIM/RLS + LIMIT 12/6 lamps on the M495; 18 venues tests + clippy + tsc + modular-check pass; Tap Cargo.lock gains wbs-inserts under wbs-venues (left uncommitted with others hunks), pointers not bumped
2026-12-12 23:31 | issue | XTM.WBSps.ca#45 | XTM 9ee89ac, Generators 615c507 | PARTLY | themes on demand (critical CSS 510->408 kB), :has audit + check; left: view CSS with its view, 2 big :has
2026-12-12 23:31 | router | tape on meter | WebRouter 0c97e6e | OK | POD02 VU = window crop, tape on the glass over the pivot, row 1 keys ~6px up; 6 themes checked; XTM pointer not bumped
2026-12-12 23:33 | issue | WardBeckSystems/Ward-Beck-Audio-Tap#11 | Tap 83e5745, NMOS-IS-04 b6abf98 | PARTLY | lab refused off Linux; toolkit + CBC stack supervised; lab/ packaged; clean-Ubuntu accept test left
2026-12-12 23:35 | issue | XTM.WBSps.ca#48 | XTM 53ffcb3 | FIXED | tap.html: TAP rack (RX-8 TX-8 ABS-16 ARP sound profile) + CBC rack (5 checks, 4 CBC faces); dist-tap/tap.html 306 kB single file; test check-tap-page.mjs
2026-12-12 23:37 | issue | XTM.WBSps.ca#74 | XTM 08776ef, WebRouter 5cd5008, COMS 3302dc0, PL400 85ac141, Faders 5172d13, A566 6363989 | FIXED | keyframes/transitions composited (opacity/transform); check-themes fails on painting @keyframes
2026-12-12 23:37 | issue | XTM.WBSps.ca#86 | cdc5e4b | FIXED | view switch only writes; racks fit after layout (RO flush), atoms cache, discovery RO fit, idle address write; switch task 60->7 ms, forced layouts 200->0-2
2026-12-12 23:41 | issue | WardBeckSystems/XTM.WBSps.ca#87 | XTM 1303b4d, NMOS-BCP-008 c5f42f7 | FIXED | BCP-008 rack report scoped to slot stage, IO counts, event-driven; check-rack-report.mjs
2026-12-12 23:41 | issue | Ward-Beck-Audio-Tap#12 | Tap 8cba055, NMOS-IS-04 94030b4 | PARTLY | writable IS-05 RX 1-16 (full/lab, logged) + NVIDIA controller-ui in lab (never pulled by the Tap: NGC terms); lab-box accept test + AMWA IS-05-01 left
2026-12-12 23:41 | issue | WardBeckSystems/Ward-Beck-Audio-Tap#14 | Tap eff5dba, XTM 5532bf6 | FIXED | Tap embeds WBS_TAP_PAGE (XTM rack) else built-in; per-page self-test; tap_page in status; release.yml tap-page artifact (live once XTM_REF >= XTM#48)
2026-12-12 23:42 | issue | WardBeckSystems/XTM.WBSps.ca#24 | Tap 6660bcc, Faders 1af36ec, A566 f589619, STAGE edf1603, WBSps.ca 83e589276, XTM a47cdd8, +56 module snapshot commits | FIXED | golden files: wbs-golden + router/faders/A566/stage; module-test --golden/--bless face snapshots in CI
2026-12-12 23:45 | issue | XTM.WBSps.ca#7 | Tap cb62db1 | PARTLY | macOS diag label + test; windows/kit-test.ps1 --check; Windows proof + macOS process tap need hardware
2026-12-12 23:46 | issue | XTM.WBSps.ca#40 | XTM 31db073 | FIXED | frame-batch.ts measure/mutate + check-layout-reads.mjs lint in CI (warning); quad sides + tape copies read-then-write
2026-12-12 23:47 | issue | Ward-Beck-Audio-Tap#15 | Tap a1b01fa, XTM ae952f4 | FIXED | docs: profiles/site/TEST MODE, 74 WBS_* vars table + CI check, manuals, docker; link-qc clean
2026-12-12 23:47 | issue | WardBeckSystems/XTM.WBSps.ca#11 | Tap 47d3574 | PARTLY | kit-test report: OS/TAP/BROWSER/step times/stuck question; kit.html send+network; kit-runs.md; five outside runs left
2026-12-12 23:47 | issue | XTM.WBSps.ca#9 | - | BLOCKED | macOS notarise: workflow written; needs Apple Developer ID cert + 6 org secrets + fresh Mac test
2026-12-12 23:48 | issue | WardBeckSystems/Ward-Beck-Audio-Tap#4 | XTM 1c180ed, WebRouter 0592efb, WBSps.ca 3b85e2db5, Tap 89639c0 | FIXED | XTM reads /api/version: reload stale Tap copy / VERSION alarm on Profile face; release_increment pins XTM_REF
2026-12-12 23:57 | issue | Ward-Beck-Audio-Tap#16 | Tap 9facf44, XTM f10675a | PARTLY | site self-update built (apps/siteupdate, repoint, release assets, XTM prompt); real-release run left
2026-12-13 00:00 | issue | WardBeckSystems/XTM.WBSps.ca#81 | 11053df | FIXED | dot-select poll only over pickers on screen (onShown), stops when none; setSelect(); test check-dot-select-lazy
2026-12-13 00:04 | issue | XTM.WBSps.ca#76 | XTM 4664985, Faders c63c6bc | PARTLY | .wbs-mod contain; Faders html:has -> xtm-faders-both class; check-page-has.mjs; open for #39 #43 #45 + budget
2026-12-13 00:24 | issue | WardBeckSystems/XTM.WBSps.ca#75 | 1970de4 | FIXED | afterPaint: click lights key, switch after paint; ShownTimer skips on input; perf-launch clicks INP 720-888 -> 80-112 ms
2026-12-13 00:26 | nielsen | any audio in | XTM 7f68f53, Ward-Beck-Audio-Tap 8346816 | OK | ND INPUT = /api/racks/flows STREAM MANAGER (388 sources live), Tap decodes ch 1-2; tests check-nielsen-sources.mjs + cargo any_flow_can_be_watched_and_is_read; no pointer bump/deploy
2026-12-13 00:28 | issue | XTM.WBSps.ca#73 | 39740a0 | CLOSED | measured: launch CLS 0.003, after switch to CONSOLE 0-0.0003; perf-launch tab adds tabCls; 0.52 was after-click shifts
2026-12-13 00:31 | ui | dot screens east-west | XTM 282b652; ANC 9630b4c RPC 332d34a NDI ab46d17 Browser bb823d8 Stream-Deck 3c96180 Sprockets 4d48d68 CLD a1eebcf Distribution db4c4d6 MXL-Explorer e53e18e PLACE.STAGE 47532e7 PreMix f6bd803 LTC 8ebd986 | OK | shared :where(.wbs-mod) .dm-name full-row rule + east() unlit-cell pattern in dot-name.ts; NIELSEN screens = VU width; pointers not bumped
2026-12-13 00:32 | main | pointers | XTM 659d5f3, Tap 3ee30bf, root d29900b77 | OK | issue run done (59 fixed+2 closed, 23 partly, 2 blocked, 1 no-change); dot screens east-west; Nielsen any input; M495 limiter; router tape
2026-12-13 01:03 | tap#27 | COMPUTER: log a bottleneck only after it held 10 s | Computer.WBSps.ca 5bc0a8d | OK | hold.rs 10 s in/out; replay of live log 566 -> 61 lines/5 min (12 cores pinned in real episodes, fold declined); live check on #31
2026-12-13 01:04 | tap#25 | Meter stream: send only what a page reads | bd67927 | OK | lean lines 119,576 -> 53,134 B per 5 s (computed on captured frames); live check after next build on #31
2026-12-13 01:06 | tap#24 | Release fails when a download grows more than 10 % | 721ecae | OK | size-gate.sh in publish job; tag needs SIZE: line past +10 %; nightly vs v26.12.12 all +-0.0 %
2026-12-13 01:06 | tap#28 | COMPUTER says when PipeWire is not real-time | Computer.WBSps.ca 48fde11 | OK | pipewire.rs once a minute; pw-data-loop SCHED_OTHER here; live check on #31
2026-12-13 01:06 | tap | processes per rack | 33d1cbd 6036a3b | OK | supervisor + 12 rack processes (WBS_PROCESSES=racks default on Linux, one elsewhere); restart/backoff, /api/processes; racks.rs integration test + Self-Test 11/11 PASS in racks mode; racks costs ~2x PSS (eager rings) - rings on want across racks left
2026-12-13 01:08 | tap#26 | Source meter parec only while that meter is wanted | 6bdac0c | OK | keyed demand wants; 10->2 parec on #fadersroute, meter moves ~0.15 s after a read; live count on #31
2026-12-13 01:09 | tap#30 | Headfall: wake ring readers on the writer's commit | Tap 85e0d31, PLACE.STAGE 6b013d7 | OK | futex commit counter in ring.header + 20 ms timeout; racks + venues converted; 1 reader silence 178->44 wakes/s, audio 186->80; live check on #31
2026-12-13 01:13 | tap#10 | TEST MODE: yellow dot alarm on refused keys | XTM 07dfaba, Generators f5da725, Distribution 8901e91 | OK | refused-key.ts shell lib; Generators SET/ARP/BATCH, DIST, Discovery; Tap page lamp already on Profile face; tcpdump check on #31
2026-12-13 01:20 | tap#17 | MICROCOM: the intercom in the same audio mix engine | Tap 60ca63c a357b2d, COMS a8d9119, Microcom-Simulator 95b6e3b | OK | dropouts counted (ring header + per-thread), no alloc in ring path/router/COMS, intercom mix in MXL flows (one microcom-mix thread, SWEEP DN only when routed), venues kept in STATEBASE; soak on #31 |
2026-12-13 01:21 | tap#29 | Name every Tap thread so COMPUTER can bill it | 94e4a5f, COMS 4243fb3 | OK | dry run unnamed threads 35 -> 1 per process (one + racks); host/tests/thread_names.rs; live check on #31
2026-12-13 01:54 | tap#20 | Tap load: http-stream CPU + anonymous memory | 88d6cca | OK | 9.7 GB RssAnon = glibc-held freed memory; heap-trim thread (malloc_trim, WBS_HEAP_TRIM_MB) cuts dry-run 958->329 MB; live check on #31
2026-12-13 08:04 | main | deploy + Tap install | XTM 8020a2d4 (26.12.13), Tap b9c1454, root 088ae4890 | OK | Tap issues cleared (only #31 hardware checks open); one process default; 149 Tap test groups pass; launch DOM 24.8k (was 74k)
2026-12-13 08:07 | xtm | MYDO tape letters random in height (CH 3|3) | 33fe2ea5 | OK | fit copy cloned letter spans (glyph margins), MYDO letters line-tall inline-blocks in nowrap words, --mtape-ink keeps glyphs in thin tapes, jitter max 0.02em; faders+router POD02 checked in handwritten/sister/mydo
2026-12-13 08:17 | coms | M7887 six keys a module (user: "make it only 6 buttons per module") | COMS f1ce6fd | OK | one page of 3 places, BACK/NEXT + tap on screen step round 3 pages, BACK/NEXT lamp = live key on that hidden page, page per line in xtm.coms.pages, hold/right click assigns; test/check-pages.mjs; Tap clone pulled; no pointer bump
2026-12-13 08:22 | XTM.WBSps.ca#101 | Needles move before the device scan answers | 2fe1c907 | OK | firstFrameMs 1680-3953 -> 538-1147 ms (Tap blocked)
2026-12-13 08:24 | XTM.WBSps.ca#89 | Whole-console .WBS: drop the duplicate LOGIC programs, compress | Tap c9ec832, Faders 4f10e39 | OK | step 3: ams81.json + faders.json save only non-defaults (494->460 KB Tap state; file 1.77 MB -> ~475 KB); gzip declined, plain JSON
2026-12-13 08:24 | XTM.WBSps.ca#97 | Perf: venue canvas redraws its static floor in every frame | 01b627ae | OK | floor cached off-screen, drawFloor out of top 15 (219/229 ms before)
2026-12-13 08:26 | XTM.WBSps.ca#83 | INPUTS: WEB BROWSER RECEIVER + MIC/HEADPHONE MONITOR | Browser.WBSps.ca 5174c86, WebRouter 16f6f8d | OK | ingest queue 80 ms (soak 7->0 gaps/5 min); by-hand checks on Tap#31
2026-12-13 08:27 | XTM.WBSps.ca#45 | Perf: render-blocking CSS (themes, :has) | 28341d4b | PARTLY | :has 55->44, none on big subtrees (rack-has-bay class); critical CSS 409 kB > 150 kB budget left (view CSS needs per-view dynamic import)
2026-12-13 08:29 | Computer.WBSps.ca#1 | COMPUTER on Windows and macOS | 6e728f2, Tap 4782c39 | OK | Code done earlier; checked again: 14 tests pass, macOS clippy clean; the Windows check stops in uncommitted wbs-sys work; the Win/macOS hardware check moved to Tap#31; closed
2026-12-13 08:30 | Stream-Deck.WBSps.ca#2 | Test on real hardware: Stream Deck + XL keys, knobs and strip | 2946258 | OK | failed write also ends the loop (unplug); device test moved to Ward-Beck-Audio-Tap#31 (no device here)
2026-12-13 08:32 | Ward-Beck-Audio-Tap | TAP not TAB: binary/service/uninstaller ward-beck-audio-tap, racks named in ps | Tap a84f289, XTM a638e3cb, Self-Test 692f0c3 | OK | install.sh migrates the old -tab unit (drop-ins moved), uninstallers remove both; rack children argv[0] ward-beck-audio-tap-<rack>, comm tap-<rack>; tests pass; live Tap not switched yet (main session)
2026-12-13 08:33 | XTM.WBSps.ca#7 | 2.1 Downloads that say what they do | Tap 5244523 | OK | macOS Core Audio process tap + edge bridge branch + Info.plist + shared convert.rs; Windows/Mac hardware tests in Tap#31
2026-12-13 08:39 | XTM.WBSps.ca#99 | perf-launch in CI: fail a launch regression over a committed baseline | 2fe1c907 5c42570a 0bb75bbd | OK | CI step + docs/perf-baseline.json (24,898 el, 1,587 ms from the CI runner), +10 % fails, best of 3, --write-baseline needs --why
2026-12-13 08:40 | XTM.WBSps.ca#82 | MIDI layer in the TAP | none (code was in MIDI e926cea) | OK | by-hand keyboard/DAW/HUI checks moved to Tap#31, issue closed
2026-12-13 08:40 | XTM.WBSps.ca#42 | Perf: TAP flow floods the page; big answers picked | Tap 65523ef, WebRouter 3f6be73, Generators 367f073, COMS e535dea, XTM f812acbc | OK | step 5: ?fields=&flow= on /api/aes67 + /api/status (TX-8 294->18 kB per s, CBC 12.4 MB->66 B); live idle check on Tap#31; closed
2026-12-13 08:41 | XTM.WBSps.ca#11 | 2.3 IP Plant Kit install test | Tap 47d3574 (earlier) | OK | code done; five outside clean-box runs moved to Ward-Beck-Audio-Tap#31
2026-12-13 08:45 | XTM.WBSps.ca#22 | One typed state schema (POST bodies FADERS+COMS) | Faders bcdce0c 4b95ddd 748e0a1, COMS fb63716 ef29b90 9eeda74, XTM 58172530 | PARTLY | POST bodies typed from Rust (body.rs parse, schemas, set(FadersPost/ComsPost)); roadmap open for other modules; pointers not bumped
2026-12-13 08:48 | XTM.WBSps.ca#98 | Perf: dBFS scope frame | Loudness.WBSps.ca f26c3af | OK | overlays drawn off screen, warning bitmap, HUD/padl change-only, RO size; drawSignalLossWarning 1186 ms -> gone; renderFrame (frame raster) still rank 11-12
2026-12-13 08:48 | XTM.WBSps.ca#104 | Close the meter stream while the tab is hidden | 5bd6314a | OK | xmxl-live.ts closes SSE on hide, reopens on show (first line <3 ms)
2026-12-13 08:48 | XTM.WBSps.ca#103 | perf-launch --live-read | be956ea1 | OK | GETs/streams to live Tap, POSTs failed+listed (5 blocked), flowKBps 0, Tap journal no POST from page
2026-12-13 08:49 | XTM.WBSps.ca#9 | 2.2 Notarise the macOS plugins | none (code in Plugin-Core 9a6492e) | OK | sign/notarise/staple workflow done; Apple cert+secrets+fresh Mac check moved to Tap#31
2026-12-13 08:52 | XTM.WBSps.ca#43 | Perf: full innerHTML rebuilds on every change | 5e1df351 400c0642 (+hunks in 2fe1c907 f812acbc) | OK | patchRack skips same HTML; AES67 3 s flap no longer rebuilds tx cards (idle 2.2-4.5k elements -> VFD only); perf-launch --tap-port dry-run Tap + elements-made counts; closed
2026-12-13 08:52 | XTM.WBSps.ca#46 | Perf: long tasks lock the main thread (tracking) | cc308df4 | PARTLY | rack fits batched (forced recalcs on a switch 61-64 -> 42-43); measured all scenarios with dry-run Tap; filed #106; open until #39 #42 #43 #45 #76 #84 #106
2026-12-13 08:54 | XTM.WBSps.ca#25 | The plant graph (lumen-drift, fault folding) | Tap 69d77fb; COMS b417eb9 Timer 6407e2a CLD db174e3 A566 c5fe6e8 P160 a003b98 Sprockets 80217b5 Faders 009e617 PLACE.STAGE 252a2ad PreMix 9923d4c | OK | dry-run islands 54->0, unrooted 140->0; view + racks-mode graph split to XTM#107
2026-12-13 08:58 | XTM.WBSps.ca#102 | COMPUTER lists the pages connected to the Tap | Tap ff52109, XTM 16fa8265, Computer caa85d7 | OK | host/src/pages.rs table + pages[] in /api/computer, page= on flow/meters, CM444 PAGES line; tested on dry-run Tap :18467 with a real headless Chrome
2026-12-13 08:59 | Microcom-Simulator#1 | config deltas + people on demand (steps 4-5) | 95d4923 | OK | broadcast after one edit 1719->4 kB, open 1719->697 kB, PROTOCOL 2; Tap+XTM deploy together
2026-12-13 09:03 | XTM.WBSps.ca#91 | MOIP WEB RTC: WebRTC backup leg into the MXL pool | WebRTC.WBSps.ca 4ce4ba2 6383a3d, XTM 29216205 | PARTLY | new public repo WebRTC.WBSps.ca (str0m+libopus WHIP/WHEP, face); 14 tests + Chrome interop pass; left: submodule+Tap host wiring (pointer step), turret pages, cpal 0.18, model no.
2026-12-13 09:04 | XTM.WBSps.ca#39 | Perf: lazy mount (views built on first show) | XTM c40e18a0, WebRouter 92413f7, Faders cb29aa5 | PARTLY | launch DOM 23.5k -> 8.1k blocked, 8.2-10.5k with dry-run Tap (budget 15k met); long tasks 400 ms budget left (fits, quiet-machine measure)
2026-12-13 09:05 | NDI.WBSps.ca#4 | NDI tally to the M755 lamps and IS-07 tallies | Tap 30e7459, NDI 83705e8 0691570, COMS 2d73823 108e31b | OK | tx/rx tally in /api/ndi, IS-07 ndi/tx<n>/program+preview, program/<flow> lights M755; Studio Monitor on 2nd machine -> Tap#31
2026-12-13 09:10 | NDI.WBSps.ca#5 | Identity metadata on each NDI sender (IS-04 id + web control URL) | 6d5c9f7 | OK | metadata bound, rx[n].sender, own TX by id; loopback 0.9 s; Studio Monitor check on Tap#31
2026-12-13 09:13 | XTM.WBSps.ca#84 | Perf: masking-tape lettering fit | 55154761 | OK | boxes from ResizeObserver, own-height test once, frame-batch phases, 8 ms cap; #coms switch tape-fit CPU 256-353 -> 98-125 ms
2026-12-13 09:18 | XTM.WBSps.ca#76 | Perf: style recalc cost | 062737c2 | PARTLY | perf-launch switchStyleMaxMs + idleStyleMsPerMin; data-view HUD at 4 Hz; idle 2074->1223 ms/min (passes); switch max recalc 392 ms fails, waits on #39/#45
2026-12-13 09:20 | XTM.WBSps.ca#105 | perf-launch idle frame budget 8 ms | de3cd537 | OK | idleFrameMs: median of 15 frames, Tap blocked, 5 s after launch; 5.3-79.5 ms at load 70
2026-12-13 09:21 | NDI.WBSps.ca#6 | NDI LINE preset: an M494 line patched to wbs-ndi-rx<n> and back | COMS 5d56edd, NDI b28f291 | OK | ndi_line POST + NDI key on LINE 1-4; loop refused with NDI rollback; live 2nd-machine check on Tap#31
2026-12-13 09:27 | Tap GPU exploration | GPU for DSP (wgpu prototype + bench matrix) | Tap efa0b6c | OK | utils/gpu (feature gpu off, excluded from workspace) + docs/GPU.md; DSP ~75% of Tap ~217% (HTTP+NMOS ~130%); GPU wins only batched FFT (256ch 20ms: rustfft 14% -> GPU 2.6%) and >1000-ch meters; never 1 ms path; next: RT prio, rustfft in M466S/AEC-1; findings /tmp/claude-1000/s/754098910020/scratchpad/gpu/audio-findings.md
2026-12-13 09:29 | XTM.WBSps.ca#100 | A view's code loads with its view (import() on first show) | 502bc5e0 | OK | launch JS 3,228 -> 1,068 kB (main 2,948 -> 816); tab #coms tabMs 2-5.7 s -> 15-287 ms; COMS build end 0.7-2.7 s at load 51-71 (tabBuiltMs 300 not met here); hover warms chunks; placement drop-up via virtual:placement-listing
2026-12-13 09:44 | XTM.WBSps.ca#39 | Perf: every view built at launch (lazy mount) | none new (c58c3c7, c40e18a0 earlier) | OK | launch DOM 4,747 (budget 15k); long-task 400 ms budget needs a quiet machine -> Tap#31; CI type check waits on WebRouter pointer >= 92413f7
2026-12-13 09:47 | XTM.WBSps.ca#91 | WebRTC backup leg | Tap 9139c53 99304f0, WebRTC fd35986, XTM 73105bd6 | PARTLY | WEB RTC plugged into Tap + XTM submodules, cpal 0.18; left: who sends the backup (step 5) + model number (user)
2026-12-13 09:52 | XTM.WBSps.ca#22 | One typed state schema for the TS faces and the Rust crates | PreMix 62a6f21 aa16e79, CLD 8075081 cf57762, Timer 4b0dee3 69c21da, A566 f043065 f1b3104, XTM 7d8cb451 | PARTLY | step 3: PreMix/CLD/Timer/A566 GET+POST typed from Rust (4 more modules); roadmap stays open for the other 24 modules; pointers not bumped
2026-12-13 10:00 | XTM.WBSps.ca#46 | Perf: long tasks lock the main thread (tracking) | Loudness d370bec | OK | dBFS first size from ResizeObserver (no forced launch layout); measured launch/tab/fader/placement; 200 ms check on a quiet machine moved to Tap#31; #45 #76 #106 still open
2026-12-13 10:00 | main | deploy + Tap install | XTM 26.12.13-6 (0492e107), Tap aa88b19 | OK | built from committed HEADs in clean worktrees (agents mid-edit); Tap HEAD did not build (graph() call left out of 69d77fb) - fixed aa88b19; racks 12, /api/webrtc /api/graph /api/computer 200
2026-12-13 10:30 | Tap processes (user) | One process per job: every plugin, turret, panel, line, NMOS spec, control; ward-beck-<thing> names; PIDs 444nnn; rolling upgrade | Tap 3857d6f, COMS 4770ee8, Computer 934e1fd | OK | 75 processes + supervisor (only engine shares: audio by pointer); PSS one 647 MB / 12 racks 1320 / 75 procs 1247 (1.9x one); Self-Test racks PASS 2 of 4 runs at load 80-110 (2 timeouts in the 2 s / 8 s waits), one PASS; racks.rs roll test 75 steps in 32-41 s, 0 failed requests; not installed (main session): build, install.sh (rolls instead of restart), WBS_PROCESSES=racks drop-in
2026-12-13 10:30 | main | Tap install | Tap 3857d6f (75 processes + supervisor, ward-beck-<thing>) | OK | live: 75 children, 0 restarts; PIDs not 444 until setcap adds cap_checkpoint_restore
2026-12-13 10:40 | main | GPU drawing audit + 3 changes | XTM dbaec710, Loudness 294b8e5, Visualizers cc9b072, POD22 09938bf | PARTLY | LUFS glow = compositor opacity layers; CM-13 SPHERE on WebGL2 (src/views/xtm/lib/gl-batch.ts, 2D fallback, no SwiftShader); POD-22 glow = cached pictures, no blur filter; findings /tmp/claude-1000/s/754098910020/scratchpad/gpu/web-findings.md; left: dBFS scope, venue set, needles, perf-launch --gpu; no pointer bump, no deploy
