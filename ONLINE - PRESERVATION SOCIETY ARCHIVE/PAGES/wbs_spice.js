/**
 * Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
 *
 * wbs_spice.js: each wiki device page draws its module live as a SPICE (Simulation Program with Integrated Circuit
 * Emphasis) subcircuit on the typed sheet, so its signal path can be tried.
 *
 * In the spirit of the Balanced Audio engine (spice-view.js, floating-meters.js): the netlist is generated from the
 * drawing's current values, every probe maps to a SPICE node, and the meters read those probes. With RTO-144 data
 * (Engineering/RTO-144/<code>/<code>.rto144.json): the module is a subcircuit symbol with its balanced audio pairs on
 * the edge connector (pin numbers), power rails above and logic below; inside, an ideal model: generator -> R_IN
 * (the RTO line-in impedance) -> [60-x input transformer] -> ideal E gain stage -> [70-x output transformer] -> R_OUT
 * per leg -> the rated load, with a VU (Volume Unit) meter (0 VU = +4 dBu) and a dBu / V readout on each output.
 * Without RTO data: the connection graph (boards, transformers and sub-assemblies it is made of; modules, consoles and
 * jobs it is in).
 *
 * Reads:   the JSON (JavaScript Object Notation) script element of class wbs-spice-data next to each wbs-spice block element on the page
 * Writes:  nothing on the server; draws into the wbs-spice block element
 * Status:  runtime (served on the site as PAGES/wbs_spice.js; make_wiki.py writes it there from this file)
 * Rerun:   not applicable (a browser script); edit here, then make_wiki.py writes PAGES/wbs_spice.js
 * Needs:   a browser
 *
 * Usage (make_wiki.py / make_html.py write these on device pages):
 *     a block element of class wbs-spice, then a script element of type application/json and class wbs-spice-data
 *     holding the device data, then a script element whose source is wbs_spice.js
 *
 * Tutorial:
 *     1. Edit this file, never PAGES/wbs_spice.js; node --check it.
 *     2. Run make_wiki.py and make_html.py, then open a device page with RTO-144 data (and one without).
 *     3. Change the generator level and check the VU meters and dBu readouts follow.
 *
 * Related: tools/pipeline/make_wiki.py, tools/pipeline/make_html.py, tools/pipeline/make_io.py, tools/pipeline/wbs_pinout.py
 */
(() => {
  const SVG_NAMESPACE = 'http://www.w3.org/2000/svg';
  const REFERENCE_VOLTS = 0.7746;                       // 0 dBu = 0.7746 V RMS (Root Mean Square)
  const decibelsUnloadedToVolts = levelDecibels => REFERENCE_VOLTS * Math.pow(10, levelDecibels / 20);
  const voltsToDecibelsUnloaded = volts => 20 * Math.log10(Math.max(volts, 1e-9) / REFERENCE_VOLTS);
  const tier = levelDecibels => levelDecibels <= -30 ? 'mic' : levelDecibels < -2 ? 'consumer' : levelDecibels < 15 ? 'pro' : 'headroom';
  const TIER = { mic: '#b7791f', consumer: '#2b7a8c', pro: '#2e6b34', headroom: '#a8442a' };
  const CLIP = 24;                                      // +24 dBu: where a Ward-Beck ±25 V output stage runs out
  const escapeHtml = value => String(value ?? '').replace(/[&<>"]/g, character => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[character]));
  const svgElement = (tagName, attributes = {}, parent) => {
    const element = document.createElementNS(SVG_NAMESPACE, tagName);
    for (const [attributeName, attributeValue] of Object.entries(attributes)) element.setAttribute(attributeName, attributeValue);
    if (parent) parent.appendChild(element);
    return element;
  };
  const text = (parent, horizontalPosition, verticalPosition, content, attributes = {}) => {
    const textElement = svgElement('text', { x: horizontalPosition, y: verticalPosition, ...attributes }, parent);
    textElement.textContent = content;
    return textElement;
  };
  const css = `
.wbs-spice { margin: 10px 0 18px; font-family: "Courier Prime", "Courier New", monospace }
.wbs-spice svg { width: 100%; height: auto; display: block; background: var(--paper, #fbfaf4) }
.wbs-spice .ctl { display: flex; flex-wrap: wrap; gap: 6px 16px; align-items: center; font-size: 13px; margin: 6px 0 }
.wbs-spice .ctl label { display: inline-flex; gap: 6px; align-items: center }
.wbs-spice .ctl input[type=range] { width: 120px; accent-color: var(--ink, #1f1e1c) }
.wbs-spice .ctl select, .wbs-spice .ctl button { font: inherit; background: transparent; border: 1px solid var(--rule, #cfcabc); padding: 1px 6px; color: inherit }
.wbs-spice .wire { fill: none; stroke-width: 1.6 }
.wbs-spice .flow { fill: none; stroke-width: 2.4; stroke-dasharray: 3 9; animation: wbs-flow var(--t, 1s) linear infinite }
.wbs-spice.off .flow { animation: none; opacity: .15 }
@keyframes wbs-flow { to { stroke-dashoffset: -24 } }
@media (prefers-reduced-motion: reduce) { .wbs-spice .flow { animation: none } }
.wbs-spice .sym { fill: none; stroke: var(--ink, #1f1e1c); stroke-width: 1.4 }
.wbs-spice text { fill: var(--ink, #1f1e1c); font-size: 14px }
.wbs-spice text.faint { fill: var(--faint, #6d6a63); font-size: 12px }
.wbs-spice text.big { font-size: 18px; font-weight: 700 }
.wbs-spice a text { fill: var(--link, #1f3f6b); text-decoration: underline }
.wbs-spice .probe { cursor: help }
.wbs-spice details { margin-top: 6px; font-size: 13px }
.wbs-spice pre { font-size: 12px; line-height: 1.45; overflow-x: auto; border-left: 3px solid var(--rule, #cfcabc); padding: 4px 0 4px 10px }
.wbs-spice table { font-size: 12.5px }
`;
  const style = document.createElement('style'); style.textContent = css; document.head.appendChild(style);

  function vuFace(group, centreHorizontal, top, label) {   // a Ward-Beck style VU meter: -20 … +3, red above 0 VU; returns a needle setter
    const radius = 70, pivotVertical = top + 84;
    svgElement('rect', { x: centreHorizontal - 88, y: top, width: 176, height: 104, rx: 4, class: 'sym', fill: '#f4ecd2' }, group);
    const angleForReading = vuReading => {
      const fraction = Math.min(1.15, Math.max(0, Math.pow(10, vuReading / 20)) / 1.4125);
      return (-50 + 100 * Math.min(1, fraction)) * Math.PI / 180;
    };
    const pointAt = (angle, distance) => [centreHorizontal + Math.sin(angle) * distance, pivotVertical - Math.cos(angle) * distance];
    for (const mark of [-20, -10, -7, -5, -3, -2, -1, 0, 1, 2, 3]) {
      const markAngle = angleForReading(mark);
      const [innerHorizontal, innerVertical] = pointAt(markAngle, radius - 6), [outerHorizontal, outerVertical] = pointAt(markAngle, radius);
      svgElement('line', { x1: innerHorizontal, y1: innerVertical, x2: outerHorizontal, y2: outerVertical,
        stroke: mark > 0 ? '#a8442a' : '#1f1e1c', 'stroke-width': mark === 0 ? 1.6 : 1 }, group);
      if ([-20, -10, -5, 0, 3].includes(mark)) text(group, centreHorizontal + Math.sin(markAngle) * (radius + 7), pivotVertical - Math.cos(markAngle) * (radius + 7) + 3,
        mark > 0 ? '+' + mark : mark, { 'text-anchor': 'middle', class: 'faint', style: mark > 0 ? 'fill:#a8442a' : '' });
    }
    const zeroAngle = angleForReading(0), topAngle = angleForReading(3);
    svgElement('path', { d: `M${centreHorizontal + Math.sin(zeroAngle) * radius},${pivotVertical - Math.cos(zeroAngle) * radius} A${radius},${radius} 0 0 1 ${centreHorizontal + Math.sin(topAngle) * radius},${pivotVertical - Math.cos(topAngle) * radius}`,
      stroke: '#a8442a', 'stroke-width': 3, fill: 'none' }, group);
    text(group, centreHorizontal, top + 98, 'VU', { 'text-anchor': 'middle', class: 'faint' });
    text(group, centreHorizontal, top + 122, label, { 'text-anchor': 'middle' });
    const needle = svgElement('line', { x1: centreHorizontal, y1: pivotVertical, x2: centreHorizontal, y2: pivotVertical - radius + 2, stroke: '#1f1e1c', 'stroke-width': 1.4 }, group);
    const readout = text(group, centreHorizontal, top + 140, '', { 'text-anchor': 'middle', class: 'faint' });
    let shown = -20;
    return (vuReading, levelDecibels, volts, isOn) => {   // VU meter ballistics: 99 % of a step in about 300 milliseconds
      const target = isOn ? vuReading : -40;
      shown += (target - shown) * 0.22;
      const needleDegrees = angleForReading(shown) * 180 / Math.PI;
      needle.setAttribute('transform', `rotate(${needleDegrees.toFixed(2)} ${centreHorizontal} ${pivotVertical})`);
      readout.textContent = isOn
        ? `${levelDecibels >= 0 ? '+' : ''}${levelDecibels.toFixed(1)} dBu · ${volts < 1 ? (volts * 1000).toFixed(0) + ' mV' : volts.toFixed(2) + ' V'}`
        : '—';
      readout.style.fill = levelDecibels > CLIP - 1 ? '#a8442a' : '';
    };
  }

  function drawSubcircuitModel(root, deviceData) {
    // the signal name wins where the sheet's direction disagrees with it (M466 lists its OUT ports as "in")
    const directionOf = audioPort => /(^|[^A-Z])(OUT|SEND)([^A-Z]|$)/i.test(audioPort.signal) && !/OUT-IN|RETURN/i.test(audioPort.signal) ? 'out'
      : /(^|[^A-Z])(IN|RETURN)([^A-Z]|$)/i.test(audioPort.signal) ? 'in' : audioPort.dir;
    deviceData.rto.audio.forEach(audioPort => { audioPort.sheetDirection = audioPort.dir; audioPort.dir = directionOf(audioPort); });
    const sheet = deviceData.rto;
    const inputPorts = sheet.audio.filter(audioPort => audioPort.dir === 'in'), outputPorts = sheet.audio.filter(audioPort => audioPort.dir === 'out');
    const bothWayPorts = sheet.audio.filter(audioPort => audioPort.dir === 'io');
    const inputTransformers = deviceData.parts.filter(part => /^60-/.test(part.item)), outputTransformers = deviceData.parts.filter(part => /^70-/.test(part.item));
    const inputResistance = (sheet.impedance && sheet.impedance.line_in) || 10000, loadResistance = (sheet.impedance && sheet.impedance.out) || 600;
    const generatorResistance = 50, outputResistance = 25;
    const isMicrophoneInput = audioPort => /(^|[^A-Z])MIC([^A-Z]|$)/i.test(audioPort.signal);
    const controls = document.createElement('div'); controls.className = 'ctl';
    controls.innerHTML = `<label>Generator into <select class="s-in">${inputPorts.map((audioPort, inputIndex) => `<option value="${inputIndex}">${escapeHtml(audioPort.port)} ${escapeHtml(audioPort.signal)}</option>`).join('')}</select></label>
      <label>level <input type="range" class="s-lvl" min="-60" max="24" step="1"> <span class="s-lvlv"></span></label>
      <label>freq <select class="s-f"><option>100</option><option selected>1000</option><option>10000</option></select> Hz</label>
      <label>gain <input type="range" class="s-gain" min="-20" max="70" step="1"> <span class="s-gainv"></span></label>
      <button type="button" class="s-run">Stop</button>`;
    root.appendChild(controls);
    const rowCount = Math.max(inputPorts.length, outputPorts.length + bothWayPorts.length, 2), ROW_HEIGHT = 46, meteredPorts = outputPorts.slice(0, 4);
    const busesOut = sheet.bus_out || [];
    const drawingWidth = 820;
    const drawingHeight = 170 + rowCount * ROW_HEIGHT + (meteredPorts.length ? 180 : 50) + Math.ceil(busesOut.length / 3) * 15 + (busesOut.length ? 14 : 0);
    const svg = svgElement('svg', { viewBox: `0 0 ${drawingWidth} ${drawingHeight}`, role: 'img', 'aria-label': `${deviceData.code} ideal SPICE model with RTO-144 connections` }, root);
    const group = svgElement('g', {}, svg);
    // the subcircuit symbol
    const boxLeft = 260, boxTop = 104, boxWidth = 300, boxHeight = rowCount * ROW_HEIGHT + 64;
    svgElement('rect', { x: boxLeft, y: boxTop, width: boxWidth, height: boxHeight, class: 'sym' }, group);
    text(group, 6, 22, `X${deviceData.code}  .subckt ${deviceData.code}`, { class: 'big' });
    text(group, drawingWidth - 6, 22, `${sheet.series || ''} ${sheet.type || ''} · ${sheet.derived ? 'from its documents' : 'RTO-144'}`, { 'text-anchor': 'end', class: 'faint' });
    const realPin = pinValue => sheet.derived ? /^(P\d+-)?\d+$/.test(String(pinValue || '')) : true;   // derived: a pin only where the page gave one
    // power rails above, logic and chassis below
    (sheet.power || []).forEach((rail, railIndex) => {
      const railHorizontal = boxLeft + 40 + railIndex * 150;
      svgElement('line', { x1: railHorizontal, y1: boxTop, x2: railHorizontal, y2: boxTop - 40, class: 'sym' }, group);
      text(group, railHorizontal + 5, boxTop - 32, `${rail.rail} ${rail.volts > 0 ? '+' : ''}${rail.volts} V`, { class: 'faint' });
      text(group, railHorizontal + 5, boxTop - 17, realPin(rail.supply) ? `pin ${rail.supply}${rail.max_a ? ` · ${rail.max_a} A` : ''}` : 'named in its documents', { class: 'faint' });
    });
    (sheet.logic || []).concat(sheet.chassis ? [{ signal: 'CHASSIS', pin: sheet.chassis }] : []).forEach((logicLine, lineIndex) => {
      const lineHorizontal = boxLeft + 40 + lineIndex * 150;
      svgElement('line', { x1: lineHorizontal, y1: boxTop + boxHeight, x2: lineHorizontal, y2: boxTop + boxHeight + 22, class: 'sym' }, group);
      text(group, lineHorizontal + 5, boxTop + boxHeight + 18, (logicLine.pin ? `${logicLine.signal} · pin ${logicLine.pin}` : logicLine.signal).slice(0, 26), { class: 'faint' });
    });
    // inside: the ideal chain
    const chainVertical = boxTop + boxHeight / 2, chainPositions = [];
    let labelCount = 0;   // labels alternate above and below the chain so they never run together
    const addChainNode = (horizontalPosition, label) => {
      chainPositions.push(horizontalPosition);
      text(group, horizontalPosition, (labelCount++ % 2) ? chainVertical - 26 : chainVertical + 30, label, { 'text-anchor': 'middle', class: 'faint' });
    };
    let chainCursor = boxLeft + 34;
    svgElement('rect', { x: chainCursor, y: chainVertical - 7, width: 26, height: 14, class: 'sym' }, group);
    addChainNode(chainCursor + 13, `R_IN ${inputResistance >= 1000 ? inputResistance / 1000 + 'k' : inputResistance} Ω`); chainCursor += 56;
    if (inputTransformers.length) {
      drawTransformer(group, chainCursor, chainVertical); addChainNode(chainCursor + 14, inputTransformers[0].item); chainCursor += 56;
    }
    svgElement('path', { d: `M${chainCursor},${chainVertical - 18} L${chainCursor},${chainVertical + 18} L${chainCursor + 36},${chainVertical} Z`, class: 'sym' }, group);
    addChainNode(chainCursor + 16, 'E gain'); chainCursor += 62;
    if (outputTransformers.length) {
      drawTransformer(group, chainCursor, chainVertical); addChainNode(chainCursor + 14, outputTransformers[0].item); chainCursor += 56;
    }
    svgElement('rect', { x: chainCursor, y: chainVertical - 7, width: 26, height: 14, class: 'sym' }, group);
    addChainNode(chainCursor + 13, `R_OUT ${outputResistance} Ω ×2`);
    for (let chainIndex = 1; chainIndex < chainPositions.length; chainIndex++) {
      svgElement('line', { x1: chainPositions[chainIndex - 1] + 14, y1: chainVertical, x2: chainPositions[chainIndex] - 16, y2: chainVertical, class: 'sym' }, group);
    }
    // ports: inputs on the left, outputs and both-way ports on the right
    const pinVertical = portIndex => boxTop + 40 + portIndex * ROW_HEIGHT;
    const flows = [], meters = [];
    const drawPort = (audioPort, portIndex, side) => {
      const portVertical = pinVertical(portIndex);
      const edgeHorizontal = side === 'L' ? boxLeft : boxLeft + boxWidth, outerHorizontal = side === 'L' ? 60 : drawingWidth - 60;
      svgElement('line', { x1: edgeHorizontal, y1: portVertical - 3, x2: outerHorizontal, y2: portVertical - 3, class: 'wire', stroke: '#1f1e1c' }, group);
      svgElement('line', { x1: edgeHorizontal, y1: portVertical + 3, x2: outerHorizontal, y2: portVertical + 3, class: 'wire', stroke: '#1f1e1c', 'stroke-dasharray': '1 2' }, group);
      // the dots run with the signal: into the inputs, out of the outputs
      const [flowStart, flowEnd] = side === 'L' ? [outerHorizontal, edgeHorizontal] : [edgeHorizontal, outerHorizontal];
      const flowLine = svgElement('line', { x1: flowStart, y1: portVertical, x2: flowEnd, y2: portVertical, class: 'flow', stroke: 'transparent' }, group);
      const textAnchor = side === 'L' ? 'start' : 'end';
      const textHorizontal = side === 'L' ? 6 : drawingWidth - 6;
      text(group, textHorizontal, portVertical - 9,
        `${audioPort.port} ${audioPort.signal}`.slice(0, 28) + (audioPort.sheetDirection && audioPort.sheetDirection !== audioPort.dir ? ' *' : ''), { 'text-anchor': textAnchor });
      text(group, textHorizontal, portVertical + 20,
        realPin(audioPort.pos) ? (sheet.derived ? `pin ${audioPort.pos}` : `+ pin ${audioPort.pos}  − pin ${audioPort.neg}`) : `named on page ${audioPort.src_page || '?'}`,
        { 'text-anchor': textAnchor, class: 'faint' });
      const tooltip = svgElement('title', {}, flowLine); tooltip.textContent = `V(${audioPort.port}+, ${audioPort.port}−)`;
      return flowLine;
    };
    inputPorts.forEach((audioPort, portIndex) => flows.push({ audioPort, flowLine: drawPort(audioPort, portIndex, 'L'), kind: 'in' }));
    outputPorts.concat(bothWayPorts).forEach((audioPort, portIndex) => flows.push({ audioPort, flowLine: drawPort(audioPort, portIndex, 'R'), kind: audioPort.dir }));
    // summing buses it drives, in columns under the drawing
    const busVertical = boxTop + boxHeight + 40;
    if (busesOut.length) text(group, 20, busVertical, 'Buses out:', { class: 'faint' });
    busesOut.forEach((bus, busIndex) => text(group, 110 + (busIndex % 3) * 235, busVertical + Math.floor(busIndex / 3) * 15, `${bus.bus} → ${bus.pos} / ${bus.neg}`, { class: 'faint' }));
    // meters below the drawing, one per output (up to four)
    meteredPorts.forEach((audioPort, meterIndex) => meters.push({ audioPort, set: vuFace(group, 110 + meterIndex * 200, drawingHeight - 158, `${audioPort.port} ${audioPort.signal}`.slice(0, 22)) }));
    if (!meteredPorts.length) text(group, 20, drawingHeight - 22, 'No audio output on the edge connector to meter.', { class: 'faint' });
    if (sheet.audio.some(audioPort => audioPort.sheetDirection !== audioPort.dir)) {
      text(group, drawingWidth - 6, drawingHeight - 6, '* direction taken from the signal name; the RTO sheet says otherwise', { 'text-anchor': 'end', class: 'faint' });
    }
    // SPICE netlist and probe table, written from the current values
    const netlistDetails = document.createElement('details');
    netlistDetails.innerHTML = '<summary>SPICE netlist (ideal model) and test points</summary><pre class="s-net"></pre><div class="s-pts"></div>';
    root.appendChild(netlistDetails);
    const find = selector => root.querySelector(selector);
    let running = true;
    const presetForInput = () => {
      const chosenInput = inputPorts[+find('.s-in').value] || inputPorts[0];
      find('.s-lvl').value = chosenInput && isMicrophoneInput(chosenInput) ? -50 : 4;
      find('.s-gain').value = chosenInput && isMicrophoneInput(chosenInput) ? 54 : 0;
    };
    find('.s-in').addEventListener('change', presetForInput);
    find('.s-run').addEventListener('click', () => { running = !running; find('.s-run').textContent = running ? 'Stop' : 'Run'; root.classList.toggle('off', !running); });
    presetForInput();
    function solve() {
      const levelDecibels = +find('.s-lvl').value, gain = +find('.s-gain').value, frequency = +find('.s-f').value;
      const sourcePort = inputPorts[+find('.s-in').value] || inputPorts[0];
      const generatorVolts = decibelsUnloadedToVolts(levelDecibels), inputVolts = generatorVolts * inputResistance / (inputResistance + generatorResistance);
      const internalVolts = inputVolts * Math.pow(10, gain / 20);
      const clipVolts = decibelsUnloadedToVolts(CLIP), driveVolts = Math.min(internalVolts, clipVolts), outputVolts = driveVolts * loadResistance / (loadResistance + 2 * outputResistance);
      find('.s-lvlv').textContent = `${levelDecibels >= 0 ? '+' : ''}${levelDecibels} dBu`; find('.s-gainv').textContent = `${gain >= 0 ? '+' : ''}${gain} dB`;
      return { levelDecibels, gain, frequency, sourcePort, generatorVolts, inputVolts, internalVolts, driveVolts, outputVolts, clipping: internalVolts > clipVolts };
    }
    function netlist(solution) {
      const sourcePort = solution.sourcePort || { port: 'A1', pos: '1', neg: '2' };
      const lines = [`* ${deviceData.code}${deviceData.title ? ' — ' + deviceData.title : ''}: ideal model from its RTO-144 connections`,
        `.subckt ${deviceData.code} ${sheet.audio.map(audioPort => `P${audioPort.pos} P${audioPort.neg}`).join(' ')}${(sheet.power || []).map(rail => ` P${rail.supply}`).join('')} P${(sheet.power || [])[0]?.ground || 0}`,
        `RIN   P${sourcePort.pos} P${sourcePort.neg} ${inputResistance}        ; ${sourcePort.port} ${sourcePort.signal}: input impedance`,
        `EREC  n1 0 P${sourcePort.pos} P${sourcePort.neg} 1   ; ideal differential receiver`];
      if (inputTransformers.length) lines.push(`* ${inputTransformers[0].item} ${inputTransformers[0].title || 'input transformer'}: ideal 1:1 (Ward-Beck's own winding)`);
      lines.push(`EGAIN n2 0 n1 0 ${Math.pow(10, solution.gain / 20).toPrecision(4)}   ; ${solution.gain} dB, clips at +${CLIP} dBu (±25 V rails)`);
      if (outputTransformers.length) lines.push(`* ${outputTransformers[0].item} ${outputTransformers[0].title || 'output transformer'}: ideal 1:1`);
      outputPorts.forEach(outputPort => lines.push(`EO${outputPort.port}P o${outputPort.port}p 0 n2 0 0.5`, `EO${outputPort.port}N o${outputPort.port}n 0 n2 0 -0.5`,
        `RO${outputPort.port}P o${outputPort.port}p P${outputPort.pos} ${outputResistance}   ; ${outputPort.port} ${outputPort.signal}`, `RO${outputPort.port}N o${outputPort.port}n P${outputPort.neg} ${outputResistance}`));
      (sheet.power || []).forEach(rail => lines.push(`* ${rail.rail}: ${rail.volts} V on pin ${rail.supply}, ground pin ${rail.ground}, ${rail.max_a} A max`));
      lines.push('.ends', '', `VGEN  g 0 SIN(0 ${(solution.generatorVolts * Math.SQRT2).toPrecision(4)} ${solution.frequency})   ; ${solution.levelDecibels} dBu generator`,
        `RG    g gp ${generatorResistance}`, `X1    gp 0 … ${deviceData.code}`, ...outputPorts.map(outputPort => `RL${outputPort.port}  P${outputPort.pos} P${outputPort.neg} ${loadResistance}   ; rated load`),
        `.tran ${(1e6 / solution.frequency / 50).toPrecision(3)}u ${(5e3 / solution.frequency).toPrecision(3)}m`, '.end');
      return lines.join('\n');
    }
    let lastKey = '';
    function frame() {
      const solution = solve(), isOn = running;
      flows.forEach(({ audioPort, flowLine, kind }) => {
        const portVolts = kind === 'in' ? (audioPort === solution.sourcePort ? solution.inputVolts : 0) : kind === 'out' ? solution.outputVolts : 0;
        const portLevel = voltsToDecibelsUnloaded(portVolts), live = isOn && portVolts > 0;
        flowLine.setAttribute('stroke', live ? (solution.clipping && kind === 'out' ? TIER.headroom : TIER[tier(portLevel)]) : 'transparent');
        flowLine.style.setProperty('--t', `${(1.6 - Math.log10(solution.frequency) * 0.35).toFixed(2)}s`);
      });
      meters.forEach(meter => { const outputLevel = voltsToDecibelsUnloaded(solution.outputVolts); meter.set(outputLevel - 4, outputLevel, solution.outputVolts, isOn); });
      const key = JSON.stringify([solution.levelDecibels, solution.gain, solution.frequency, solution.sourcePort && solution.sourcePort.port]);
      if (key !== lastKey) {
        lastKey = key;
        find('.s-net').textContent = netlist(solution);
        const testPoints = [['V(gp)', 'generator, after R_G', solution.generatorVolts * inputResistance / (inputResistance + generatorResistance)],
          ['V(n1)', 'after the receiver', solution.inputVolts],
          ['V(n2)', 'after the gain stage' + (solution.clipping ? ' (clipping)' : ''), solution.driveVolts],
          ...outputPorts.map(outputPort => [`V(P${outputPort.pos},P${outputPort.neg})`, `${outputPort.port} ${outputPort.signal} into ${loadResistance} Ω`, solution.outputVolts])];
        find('.s-pts').innerHTML = '<table><tr><th>Test point</th><th>What it is</th><th>Reading</th></tr>' +
          testPoints.map(([pointName, description, pointVolts]) => `<tr><td>${escapeHtml(pointName)}</td><td>${escapeHtml(description)}</td><td>${voltsToDecibelsUnloaded(pointVolts) >= 0 ? '+' : ''}${voltsToDecibelsUnloaded(pointVolts).toFixed(1)} dBu · ${pointVolts.toFixed(3)} V</td></tr>`).join('') + '</table>';
      }
      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  function drawTransformer(group, left, centreVertical) {   // two coils and a core: one of Ward-Beck's own transformers
    for (const coilOffset of [0, 20]) {
      for (let turnIndex = 0; turnIndex < 3; turnIndex++) {
        svgElement('path', { d: `M${left + coilOffset},${centreVertical - 12 + turnIndex * 8} a4,4 0 0 ${coilOffset ? 0 : 1} 0,8`, class: 'sym' }, group);
      }
    }
    svgElement('line', { x1: left + 9, y1: centreVertical - 13, x2: left + 9, y2: centreVertical + 13, class: 'sym' }, group);
    svgElement('line', { x1: left + 12, y1: centreVertical - 13, x2: left + 12, y2: centreVertical + 13, class: 'sym' }, group);
  }

  function drawGraph(root, deviceData) {   // the module among what it is made of and what it is part of
    const madeOf = deviceData.parts.slice(0, 10), partOf = deviceData.parents.slice(0, 10);
    const rowCount = Math.max(madeOf.length, partOf.length, 1), drawingWidth = 820, drawingHeight = 60 + rowCount * 34;
    const svg = svgElement('svg', { viewBox: `0 0 ${drawingWidth} ${drawingHeight}`, role: 'img', 'aria-label': `${deviceData.code} connections` }, root);
    const group = svgElement('g', {}, svg), centreHorizontal = drawingWidth / 2, centreVertical = drawingHeight / 2;
    svgElement('rect', { x: centreHorizontal - 70, y: centreVertical - 22, width: 140, height: 44, class: 'sym' }, group);
    text(group, centreHorizontal, centreVertical + 4, deviceData.code, { 'text-anchor': 'middle', class: 'big' });
    text(group, 10, 16, 'made of', { class: 'faint' }); text(group, drawingWidth - 10, 16, 'part of', { 'text-anchor': 'end', class: 'faint' });
    const side = (list, isLeft) => list.forEach((entry, entryIndex) => {
      const entryVertical = 40 + entryIndex * 34 + (rowCount - list.length) * 17, entryHorizontal = isLeft ? 280 : drawingWidth - 280;
      const middleHorizontal = (entryHorizontal + centreHorizontal) / 2;
      svgElement('path', { d: `M${entryHorizontal} ${entryVertical} C${middleHorizontal} ${entryVertical} ${middleHorizontal} ${centreVertical} ${isLeft ? centreHorizontal - 70 : centreHorizontal + 70} ${centreVertical}`,
        class: 'wire', stroke: '#6d6a63' }, group);
      const link = svgElement('a', { href: entry.href }, group);
      const labelHorizontal = isLeft ? entryHorizontal - 6 : entryHorizontal + 6, labelAnchor = isLeft ? 'end' : 'start';
      text(link, labelHorizontal, entryVertical + 4, entry.label.slice(0, 26), { 'text-anchor': labelAnchor });
      if (entry.note) text(group, labelHorizontal, entryVertical + 15, entry.note.slice(0, 30), { 'text-anchor': labelAnchor, class: 'faint' });
    });
    side(madeOf, true); side(partOf, false);
    if (!madeOf.length && !partOf.length) text(group, centreHorizontal, centreVertical + 38, 'no connections traced yet', { 'text-anchor': 'middle', class: 'faint' });
  }

  document.querySelectorAll('.wbs-spice').forEach(root => {
    const data = root.nextElementSibling && root.nextElementSibling.matches('script.wbs-spice-data')
      ? JSON.parse(root.nextElementSibling.textContent) : null;
    if (!data) return;
    if (data.rto && data.rto.audio && data.rto.audio.length) drawSubcircuitModel(root, data);
    if (data.parts.length || data.parents.length || !(data.rto && data.rto.audio && data.rto.audio.length)) drawGraph(root, data);
  });
})();
