import './style.css';
import './icons.js';
import { createScene, loadBuiltIn } from './scene.js';
import { loadImport, modelStore } from './importer.js';
import { clamp, mix, smooth, latchTravel, steps, hingedSteps, flushSteps, finalStep } from './sequence.js';
import { connectSection } from './section.js';

const el = (id) => document.getElementById(id);
const ui = Object.fromEntries([...document.querySelectorAll('[id]')].map((node) => [node.id, node]));
const controls = document.querySelector('.controls');
const stage = document.querySelector('.stage');
const state = {
  mode: 'exploded', amount: 0, timeline: finalStep, speed: 1, selected: '', isolated: '',
  hardware: true, guides: true, manual: new Map(), doorPosition: 0, doorReady: false,
  latches: [0, 0], latchLift: [0, 0], hingeReady: false, swing: [0, 0], paddle: [0, 0],
};
const reductions = matchMedia('(prefers-reduced-motion: reduce)');
const localModels = new Map();
const imported = new Map();
let current = null;
let activeId = 'pp42';
const builtIns = new Map([
  ['pp42', {name: 'PP42 · Tambour', folder: 'r20'}],
  ['pp42-hinged', {name: 'PP42 · Hinged sides', folder: 'hinged-r23'}],
  ['pp42-flush', {name: 'PP42 · Flush latches', folder: 'flush-r24'}],
]);
const loadedBuiltIns = new Map();
let runtime;
let animation = null;
let doorAnimation = null;
let latchAnimation = null;
let openingAfterUnlock = false;
const swingAnimation = [null, null];
const pendingSwing = new Set();
let pendingFiles = [];
let changeId = 0;
let fitKey = 0;

try {
  runtime = createScene(ui.viewport, ui['part-markers'], selectPart);
} catch {
  ui['load-state'].textContent = 'WebGL is unavailable. Open RenderRoom in a browser with hardware acceleration.';
  controls.inert = true;
  ui.upload.disabled = true;
}
const resetSection = connectSection(ui, plane => runtime?.setSection(plane));

function message(text) {
  ui['load-state'].textContent = text;
  ui['load-state'].hidden = !text;
}

function setPlayback(button, label, running) {
  button.querySelector('span').textContent = running ? 'Pause' : label;
  button.setAttribute('aria-label', running ? 'Pause animation' : label);
}

function updateScene() {
  if (!current) return;
  const assembled = state.mode === 'sequence' ? state.timeline >= finalStep - .001
    : state.mode === 'manual' ? state.manual.size === 0 : state.amount < .001;
  state.doorReady = Boolean(current.door) && assembled && (!state.isolated || state.isolated === 'P08_Segmented_Door');
  state.hingeReady = Boolean(current.hinges) && assembled && !state.isolated;
  if (!state.doorReady && !state.hingeReady) {
    doorAnimation = latchAnimation = null;
    openingAfterUnlock = false;
    state.latches = [0, 0];
    state.latchLift = [0, 0];
  }
  if (!state.hingeReady) {
    swingAnimation.fill(null);
    pendingSwing.clear();
    state.swing.fill(0);
    state.paddle.fill(0);
  }
  runtime.apply(state);
}

function quickDoorTarget() {
  return !openingAfterUnlock && (doorAnimation?.to ?? state.doorPosition) < .5 ? 1 : 0;
}

function canSlideLatches(index) {
  if (current?.hinges) {
    return state.hingeReady && !animation && !latchAnimation &&
      (index == null ? [0, 1] : [index]).every(side =>
        !state.swing[side] && !swingAnimation[side] && !pendingSwing.has(side));
  }
  return state.doorReady && !state.isolated && state.doorPosition < .00001 && !animation && !doorAnimation && !openingAfterUnlock;
}

function latchDestinations() {
  return latchAnimation?.to ?? state.latches;
}

function sequencePosition() {
  if (state.mode === 'sequence') return state.timeline;
  if (state.mode === 'manual') return state.manual.size ? 0 : finalStep;
  return finalStep * (1 - state.amount);
}

function quickSequenceTarget() {
  const destination = animation?.field === 'timeline' ? animation.to : sequencePosition();
  return destination >= finalStep - .001 ? 0 : finalStep;
}

function updateUI() {
  if (!current) return;
  const sequence = state.mode === 'sequence';
  const flush = Boolean(current.hinges?.flush);
  const buildSteps = flush ? flushSteps : current.hinges ? hingedSteps : steps;
  const manual = state.mode === 'manual';
  const name = state.selected;
  const part = current.parts.find((item) => item.id === name);
  const partNumber = current.builtIn ? part?.key : '';
  ui.mode.value = state.mode;
  ui['timeline-section'].hidden = manual;
  ui['manual-section'].hidden = !manual;
  ui['stage-detail'].hidden = !sequence;
  ui.back.hidden = ui.next.hidden = !sequence;
  ui['timeline-label'].textContent = sequence ? 'Build progress' : 'Separation';
  ui.timeline.max = sequence ? finalStep : 100;
  ui.timeline.step = sequence ? .01 : 1;
  ui.timeline.value = sequence ? state.timeline : Math.round(state.amount * 100);
  const stepIndex = Math.ceil(clamp(state.timeline, 0, finalStep) - 1e-5);
  ui['timeline-value'].value = sequence ? `${stepIndex} / ${finalStep}` : `${Math.round(state.amount * 100)}%`;
  if (sequence) {
    ui['step-name'].textContent = buildSteps[stepIndex][0];
    ui['step-description'].textContent = buildSteps[stepIndex][1];
  }
  const status = part ? [partNumber, part.label].filter(Boolean).join(' · ') : sequence ? buildSteps[stepIndex][0] :
    manual ? `${state.manual.size} moved` : state.amount < .005 ? 'Assembled' : 'Exploded view';
  const note = ui['viewport-note'];
  if (note.lastElementChild.textContent !== status) note.lastElementChild.textContent = status;
  state.playback = Boolean(animation);
  note.hidden = state.playback;
  const playback = ui['playback-status'];
  playback.hidden = !state.playback;
  if (animation) {
    const removing = sequence ? animation.to < animation.from : animation.to > animation.from;
    const activeStep = clamp(removing ? Math.ceil(state.timeline) : Math.floor(state.timeline) + 1, 1, finalStep);
    const activity = sequence
      ? (removing ? buildSteps[activeStep][2] : buildSteps[activeStep][0])
      : (removing ? 'Separating the assembly' : 'Assembling the parts');
    if (playback.textContent !== activity) playback.textContent = activity;
  }
  setPlayback(ui.assemble, 'Assemble', animation?.button === 'assemble');
  setPlayback(ui.disassemble, 'Disassemble', animation?.button === 'disassemble');
  ui.back.disabled = state.timeline <= 0;
  ui.next.disabled = state.timeline >= finalStep;
  ui.isolate.disabled = !part;
  ui.isolate.querySelector('span').textContent = state.isolated ? 'Exit isolate' : 'Isolate';
  ui['show-all'].disabled = !part && !state.isolated;
  ui['manual-toggle'].disabled = !part;
  ui['manual-toggle'].textContent = !part ? 'Move selected part' : state.manual.has(part.id) ? 'Install selected part' : 'Move selected part out';
  ui['part-info'].hidden = !part;
  if (part) {
    ui['part-number'].hidden = !partNumber;
    ui['part-number'].textContent = partNumber ?? '';
    ui['part-spec'].textContent = part.spec || part.label;
    ui['part-source'].hidden = !part.source;
    if (part.source) ui['part-source'].href = part.source;
  }
  ui.part.value = name;
  ui['door-controls'].hidden = !current.door;
  ui['hinged-controls'].hidden = !current.hinges;
  const opening = Math.round(100 * state.doorPosition);
  ui['door-position'].value = opening;
  ui['door-value'].value = opening === 0 ? 'Closed' : opening === 100 ? 'Open' : `${opening}% open`;
  ui['door-position'].disabled = !state.doorReady || Boolean(latchAnimation) || state.latches.some(Boolean);
  ui['door-open'].disabled = !state.doorReady || opening === 100;
  ui['door-close'].disabled = !state.doorReady || opening === 0;
  ui['quick-actions'].hidden = !current.builtIn;
  ui['quick-door'].hidden = !current.door;
  ui['quick-door'].disabled = !state.doorReady;
  ui['quick-door'].textContent = quickDoorTarget() ? 'Open door' : 'Close door';
  const destinations = latchDestinations();
  for (const [index, side] of ['left', 'right'].entries()) {
    const button = ui[`latch-${side}`];
    button.disabled = !canSlideLatches();
    button.textContent = `${destinations[index] ? 'Unlock' : 'Lock'} ${side} latch`;
    const hingeLatch = ui[`hinge-latch-${side}`];
    hingeLatch.disabled = !canSlideLatches(index);
    hingeLatch.textContent = `${destinations[index] ? 'Unlock' : 'Lock'} ${side} ${flush ? 'latch' : 'bolts'}`;
    const name = pendingSwing.has(index) ? 'Unlocking' : (swingAnimation[index]?.to ?? state.swing[index]) > .5 ? 'Close' : 'Open';
    for (const hingeButton of [ui[`hinge-${side}`], ui[`quick-hinge-${side}`]]) {
      hingeButton.disabled = !state.hingeReady || Boolean(animation) || pendingSwing.has(index) ||
        (flush && Boolean(swingAnimation[index]));
      hingeButton.textContent = `${name} ${side} door`;
    }
    ui[`quick-hinge-${side}`].hidden = !current.hinges;
  }
  ui['quick-latches'].disabled = !canSlideLatches();
  ui['quick-latches'].textContent = current.hinges && !flush
    ? (destinations.every(Boolean) ? 'Unlock all bolts' : 'Lock all bolts')
    : (destinations.every(Boolean) ? 'Unlock both latches' : 'Lock both latches');
  ui['quick-sequence'].textContent = quickSequenceTarget() === 0 ? 'Disassemble in order' : 'Assemble in order';
}

function laterFit(direction = ui.camera.value, room = false) {
  const key = ++fitKey;
  requestAnimationFrame(() => requestAnimationFrame(() => {
    if (key === fitKey) runtime.frame(direction, false, room);
  }));
}

function selectPart(id) {
  if (!current) return;
  const clearedIsolation = !id && Boolean(state.isolated);
  if (id !== state.selected && state.isolated) state.isolated = '';
  state.selected = id;
  updateScene();
  updateUI();
  if (clearedIsolation) laterFit();
}

function stop() {
  animation = null;
  updateUI();
}

function moveProgress(value, button = '') {
  if (animation?.button === button && button) return stop();
  state.isolated = '';
  pendingSwing.clear();
  const field = state.mode === 'sequence' ? 'timeline' : 'amount';
  if (state.latches.some(Boolean) || latchDestinations().some(Boolean)) {
    openingAfterUnlock = false;
    slideLatches([0, 0]);
  }
  if (reductions.matches || Math.abs(value - state[field]) < .0001) {
    state[field] = value;
    animation = null;
    updateScene();
    updateUI();
    if (field === 'timeline') laterFit(ui.camera.value, value < finalStep);
    return;
  }
  animation = { field, from: state[field], to: value, button, elapsed: 0 };
  if (field === 'timeline') laterFit(ui.camera.value, true);
  if (field === 'amount' && value > .6) {
    // Frame after the parts start moving so the separation remains visible.
    const token = ++fitKey;
    setTimeout(() => { if (fitKey === token && state.mode === 'exploded' && !state.isolated) runtime.frame(ui.camera.value); }, 425);
  }
  updateUI();
}

runtime?.tick((dt, elapsed) => {
  if (!animation && !doorAnimation && !latchAnimation && !swingAnimation.some(Boolean)) return;
  if (animation && !latchAnimation) {
    const tween = animation;
    const seconds = Math.abs(tween.to - tween.from) * (tween.field === 'timeline' ? 2.25 : 1.32);
    tween.elapsed += elapsed * state.speed;
    const progress = clamp(tween.elapsed / Math.max(seconds, .16));
    state[tween.field] = mix(tween.from, tween.to, tween.field === 'amount' ? smooth(progress) : progress);
    if (progress === 1) {
      animation = null;
      if (tween.field === 'timeline' && tween.to === finalStep) laterFit();
    }
  }
  if (doorAnimation) {
    const tween = doorAnimation;
    tween.elapsed += elapsed * state.speed;
    const progress = clamp(tween.elapsed / Math.max(.18, 2.2 * Math.abs(tween.to - tween.from)));
    state.doorPosition = mix(tween.from, tween.to, smooth(progress));
    if (progress === 1) doorAnimation = null;
  }
  if (latchAnimation) {
    const tween = latchAnimation;
    tween.elapsed += elapsed * state.speed;
    const progress = clamp(tween.elapsed / (current.hinges?.flush ? .36 : .72));
    const poses = tween.from.map((start, index) => current.hinges?.flush
      ? {position: mix(start, tween.to[index], smooth(progress)), lift: 0}
      : latchTravel(start, tween.lift[index], tween.to[index], progress));
    state.latches = poses.map(pose => pose.position);
    state.latchLift = poses.map(pose => pose.lift);
    if (progress === 1) {
      latchAnimation = null;
      if (openingAfterUnlock) operateDoor(1);
      for (const side of pendingSwing) startSwing(side, 1);
      pendingSwing.clear();
    }
  }
  for (const [side, tween] of swingAnimation.entries()) {
    if (!tween) continue;
    tween.elapsed += elapsed * state.speed;
    const flush = current.hinges?.flush;
    const progress = clamp(tween.elapsed / (flush ? 1.85 : Math.max(.16, 1.35 * Math.abs(tween.to - tween.from))));
    if (flush) {
      state.paddle[side] = progress < .22 ? smooth(progress / .22) : 1 - smooth((progress - .79) / .21);
    }
    const travel = flush ? smooth((progress - .22) / .57) : smooth(progress);
    state.swing[side] = mix(tween.from, tween.to, travel);
    if (progress === 1) swingAnimation[side] = null;
  }
  updateScene();
  updateUI();
});

function slideLatches(to) {
  if (reductions.matches) {
    latchAnimation = null;
    state.latches = to;
    state.latchLift = [0, 0];
    updateScene();
  } else latchAnimation = { from: state.latches, lift: state.latchLift, to, elapsed: 0 };
  updateUI();
}

function operateDoor(target) {
  if (!state.doorReady) return;
  if (target > 0 && (latchAnimation || state.latches.some(Boolean))) {
    openingAfterUnlock = !reductions.matches;
    slideLatches([0, 0]);
    if (openingAfterUnlock) return;
  }
  openingAfterUnlock = false;
  if (reductions.matches) {
    doorAnimation = null;
    state.doorPosition = target;
    updateScene();
  } else doorAnimation = { from: state.doorPosition, to: target, elapsed: 0 };
  updateUI();
}

function startSwing(side, target) {
  if (reductions.matches) state.swing[side] = target;
  else swingAnimation[side] = { from: state.swing[side], to: target, elapsed: 0 };
}

function operateSwing(side) {
  if (!state.hingeReady || animation || pendingSwing.has(side)) return;
  if (current.hinges?.flush && swingAnimation[side]) return;
  const target = (swingAnimation[side]?.to ?? state.swing[side]) > .5 ? 0 : 1;
  if (target && (state.latches[side] || state.latchLift[side] || latchDestinations()[side])) {
    if (!reductions.matches) pendingSwing.add(side);
    slideLatches(latchDestinations().map((position, index) => index === side ? 0 : position));
    if (pendingSwing.has(side)) return;
  }
  startSwing(side, target);
  updateScene();
  updateUI();
}

ui['door-open'].addEventListener('click', () => operateDoor(1));
ui['door-close'].addEventListener('click', () => operateDoor(0));
ui['quick-door'].addEventListener('click', () => operateDoor(quickDoorTarget()));
for (const [index, side] of ['left', 'right'].entries()) {
  ui[`latch-${side}`].addEventListener('click', () => {
    if (canSlideLatches()) slideLatches(latchDestinations().map((target, i) => i === index ? 1 - target : target));
  });
  ui[`hinge-${side}`].addEventListener('click', () => operateSwing(index));
  ui[`quick-hinge-${side}`].addEventListener('click', () => operateSwing(index));
  ui[`hinge-latch-${side}`].addEventListener('click', () => {
    if (canSlideLatches(index)) slideLatches(state.latches.map((position, i) => i === index ? 1 - position : position));
  });
}
ui['quick-latches'].addEventListener('click', () => {
  if (!canSlideLatches()) return;
  const target = latchDestinations().every(Boolean) ? 0 : 1;
  slideLatches([target, target]);
});
ui['door-position'].addEventListener('input', () => {
  if (!state.doorReady) return;
  doorAnimation = null;
  state.doorPosition = ui['door-position'].valueAsNumber / 100;
  updateScene();
  updateUI();
});

function showModel(model, id) {
  current = model;
  activeId = id;
  animation = null;
  doorAnimation = latchAnimation = null;
  openingAfterUnlock = false;
  pendingSwing.clear();
  swingAnimation.fill(null);
  Object.assign(state, { mode: 'exploded', amount: 0, timeline: finalStep, selected: '', isolated: '', manual: new Map(),
    doorPosition: 0, latches: [0, 0], latchLift: [0, 0], swing: [0, 0], paddle: [0, 0] });
  ui.camera.value = 'orbit';
  ui.model.value = id;
  ui['model-title'].textContent = model.title;
  ui['model-meta'].textContent = model.builtIn ? `PP42 / REVISION ${model.revision.slice(1)}` : `LOCAL MODEL / ${model.format}`;
  ui['manage-model'].hidden = model.builtIn;
  const fabricatedCount = model.parts.filter(part => !part.hardware).length;
  ui['model-summary'].textContent = model.builtIn ? `${fabricatedCount} fabricated pieces · ${model.parts.length - fabricatedCount} hardware pieces` : `${model.parts.length} renderable ${model.parts.length === 1 ? 'part' : 'parts'}`;
  ui['model-size'].textContent = model.builtIn ? `${model.size.map(value => Number(value.toFixed(2))).join(' × ')} mm` : 'Fitted to viewport';
  ui['hardware-controls'].hidden = !model.builtIn;
  ui.mode.querySelector('[value=sequence]').disabled = !model.builtIn;
  const groups = new Map();
  ui.part.replaceChildren(new Option('Whole assembly', ''));
  for (const part of model.parts) {
    if (!groups.has(part.group)) {
      const group = document.createElement('optgroup');
      group.label = part.group;
      groups.set(part.group, group);
      ui.part.append(group);
    }
    groups.get(part.group).append(new Option(part.label, part.id));
  }
  runtime.setModel(model);
  resetSection(runtime.modelBounds(), model.builtIn);
  updateScene();
  updateUI();
  laterFit();
  controls.inert = false;
  message('');
}

async function changeModel(id) {
  if (!runtime) return;
  const version = ++changeId;
  if (id === activeId && current) {
    controls.inert = false;
    message('');
    return;
  }
  const record = localModels.get(id);
  const preset = builtIns.get(id);
  controls.inert = true;
  message(preset ? `Loading ${preset.name}…` : 'Opening model…');
  try {
    if (preset && !loadedBuiltIns.has(id)) {
      loadedBuiltIns.set(id, loadBuiltIn(preset.folder).catch(error => {
        loadedBuiltIns.delete(id);
        throw error;
      }));
    }
    let model = preset ? await loadedBuiltIns.get(id) : imported.get(id);
    if (!model) {
      model = await loadImport(record);
      imported.set(id, model);
    }
    if (version === changeId) showModel(model, id);
  } catch (error) {
    if (version !== changeId) return;
    ui.model.value = activeId;
    controls.inert = !current;
    message(error.message || 'This model could not be opened.');
  }
}

function refreshModels() {
  ui.model.replaceChildren(...[...builtIns].map(([id, preset]) => new Option(preset.name, id)));
  for (const {id, name} of localModels.values()) ui.model.add(new Option(name, id));
  ui.model.value = activeId;
}

ui.model.addEventListener('change', () => changeModel(ui.model.value));
ui.mode.addEventListener('change', () => {
  if (!current) return;
  const mode = ui.mode.value;
  stop();
  state.mode = mode;
  state.isolated = '';
  updateScene();
  updateUI();
  if (state.mode === 'sequence' && state.timeline < finalStep) laterFit(ui.camera.value, true);
});
ui.timeline.addEventListener('input', () => {
  const value = ui.timeline.valueAsNumber;
  stop();
  state.isolated = '';
  const field = state.mode === 'sequence' ? 'timeline' : 'amount';
  const atAssemblyBoundary = field === 'timeline' && (state.timeline === finalStep || value === finalStep);
  state[field] = value / (field === 'amount' ? 100 : 1);
  updateScene();
  updateUI();
  if (atAssemblyBoundary) laterFit(ui.camera.value, value < finalStep);
});
ui.assemble.addEventListener('click', () => moveProgress(state.mode === 'sequence' ? finalStep : 0, 'assemble'));
ui.disassemble.addEventListener('click', () => moveProgress(state.mode === 'sequence' ? 0 : 1, 'disassemble'));
ui['quick-sequence'].addEventListener('click', () => {
  if (!current?.builtIn) return;
  ui['quick-actions'].open = false;
  const target = quickSequenceTarget();
  if (state.mode !== 'sequence') {
    state.timeline = sequencePosition();
    animation = null;
    state.mode = 'sequence';
  }
  moveProgress(target, target === 0 ? 'disassemble' : 'assemble');
});
ui.back.addEventListener('click', () => moveProgress(Math.max(0, Math.ceil(state.timeline - 1e-5) - 1)));
ui.next.addEventListener('click', () => moveProgress(Math.min(finalStep, Math.floor(state.timeline + 1e-5) + 1)));
ui.speed.addEventListener('change', () => {
  state.speed = Number(ui.speed.value);
  updateScene();
});
ui.part.addEventListener('change', () => selectPart(ui.part.value));
ui.isolate.addEventListener('click', () => {
  if (!state.selected) return;
  state.isolated = state.isolated ? '' : state.selected;
  updateScene();
  updateUI();
  laterFit();
});
ui['show-all'].addEventListener('click', () => selectPart(''));
ui['manual-toggle'].addEventListener('click', () => {
  if (!state.selected) return;
  state.isolated = '';
  if (state.manual.has(state.selected)) state.manual.delete(state.selected);
  else state.manual.set(state.selected, 1);
  updateScene();
  updateUI();
});
for (const name of ['hardware', 'guides']) ui[name].addEventListener('change', () => {
  state[name] = ui[name].checked;
  updateScene();
});
ui.camera.addEventListener('change', () => runtime?.frame(ui.camera.value));
ui.fit.addEventListener('click', () => runtime?.frame(ui.camera.value));
ui.edges.addEventListener('click', () => {
  if (!runtime) return;
  const visible = ui.edges.getAttribute('aria-pressed') === 'false';
  runtime.setEdges(visible);
  ui.edges.setAttribute('aria-pressed', String(visible));
  ui.edges.title = visible ? 'Hide edge outlines' : 'Show edge outlines';
});
let immersive = false;
let nativeFullscreen = false;
let tabStart = null;
let tabDragged = false;

function setDrawer(open) {
  const shown = immersive && open;
  controls.hidden = immersive && !shown;
  ui['controls-tab'].setAttribute('aria-expanded', String(shown));
  ui.workspace.classList.toggle('drawer-open', shown);
}

function setImmersive(active) {
  immersive = active;
  ui['quick-actions'].open = false;
  ui.workspace.classList.toggle('immersive', active);
  document.body.classList.toggle('immersive-open', active);
  for (const surrounding of document.querySelectorAll('.topbar, main > .heading, main > footer')) surrounding.inert = active;
  ui['controls-tab'].hidden = !active;
  const label = active ? 'Exit fullscreen' : 'Enter fullscreen';
  ui.full.setAttribute('aria-pressed', String(active));
  ui.full.setAttribute('aria-label', label);
  ui.full.title = label;
  setDrawer(false);
  ui.full.focus({preventScroll: true});
  if (runtime) laterFit(ui.camera.value, state.mode === 'sequence' && state.timeline < finalStep);
}

async function closeImmersive() {
  if (document.fullscreenElement === ui.workspace) {
    try { await document.exitFullscreen(); } catch { return; }
  }
  nativeFullscreen = false;
  if (immersive) setImmersive(false);
}

ui.full.addEventListener('click', async () => {
  if (immersive) return closeImmersive();
  setImmersive(true);
  try {
    await ui.workspace.requestFullscreen?.();
  } catch {
    // The fixed viewport and drawer also work without the native API.
  }
});
document.addEventListener('fullscreenchange', () => {
  if (document.fullscreenElement === ui.workspace) nativeFullscreen = true;
  else if (nativeFullscreen) {
    nativeFullscreen = false;
    setImmersive(false);
  }
});
document.addEventListener('pointerdown', event => {
  const menu = ui['quick-actions'];
  if (menu.open && !menu.contains(event.target)) menu.open = false;
});
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape' || !immersive) return;
  const menu = ui['quick-actions'];
  if (menu.open) {
    event.preventDefault();
    menu.open = false;
    menu.querySelector('summary').focus();
  } else if (!nativeFullscreen) closeImmersive();
});
ui['controls-tab'].addEventListener('pointerdown', event => {
  tabStart = event.clientY;
  tabDragged = false;
  ui['controls-tab'].setPointerCapture(event.pointerId);
});
ui['controls-tab'].addEventListener('pointerup', event => {
  if (tabStart !== null && Math.abs(event.clientY - tabStart) >= 25) {
    tabDragged = true;
    setDrawer(event.clientY < tabStart);
  }
  tabStart = null;
});
ui['controls-tab'].addEventListener('pointercancel', () => { tabStart = null; });
ui['controls-tab'].addEventListener('click', () => {
  if (!tabDragged) setDrawer(controls.hidden);
  tabDragged = false;
});
ui.help.addEventListener('click', () => el('help-dialog').showModal());
for (const button of document.querySelectorAll('dialog .close')) {
  button.addEventListener('click', () => button.closest('dialog').close());
}

function openImport(files = []) {
  ui['import-form'].reset();
  ui['import-status'].textContent = '';
  pendingFiles = files;
  if (files[0]) {
    ui['model-name'].value = files[0].name.replace(/\.[^.]+$/, '').slice(0, 64);
    ui['import-status'].textContent = `${files.length} dropped ${files.length === 1 ? 'file' : 'files'} ready`;
  }
  ui['model-files'].required = files.length === 0;
  ui['import-dialog'].showModal();
}
ui.upload.addEventListener('click', () => openImport());
ui['model-files'].addEventListener('change', () => {
  pendingFiles = [...ui['model-files'].files];
  if (!ui['model-name'].value && pendingFiles[0]) ui['model-name'].value = pendingFiles[0].name.replace(/\.[^.]+$/, '').slice(0, 64);
});
let dragDepth = 0;
stage.addEventListener('dragenter', (event) => {
  if (!event.dataTransfer.types.includes('Files')) return;
  event.preventDefault();
  dragDepth++;
  ui['drag-target'].hidden = false;
});
stage.addEventListener('dragover', (event) => event.preventDefault());
stage.addEventListener('dragleave', () => {
  if (--dragDepth <= 0) {
    dragDepth = 0;
    ui['drag-target'].hidden = true;
  }
});
stage.addEventListener('drop', (event) => {
  event.preventDefault();
  dragDepth = 0;
  ui['drag-target'].hidden = true;
  if (runtime && event.dataTransfer.files.length) openImport([...event.dataTransfer.files]);
});
ui['import-form'].addEventListener('submit', async (event) => {
  event.preventDefault();
  const name = ui['model-name'].value.trim();
  if (!name || !pendingFiles.length) {
    ui['import-status'].textContent = 'Enter a name and choose a model file.';
    return;
  }
  const record = { id: crypto.randomUUID(), name, files: pendingFiles };
  const submit = event.submitter;
  submit.disabled = true;
  ui['import-status'].textContent = 'Reading model…';
  try {
    const model = await loadImport(record);
    let saved = true;
    try { await modelStore('put', record); } catch { saved = false; }
    localModels.set(record.id, record);
    imported.set(record.id, model);
    refreshModels();
    ++changeId;
    showModel(model, record.id);
    ui['import-dialog'].close();
    if (!saved) message('Model opened for this session. Browser storage is unavailable.');
  } catch (error) {
    ui['import-status'].textContent = error.message || 'This file could not be imported.';
  } finally {
    submit.disabled = false;
  }
});

ui['manage-model'].addEventListener('click', () => {
  ui.rename.value = localModels.get(activeId).name;
  ui['manage-status'].textContent = '';
  ui['manage-dialog'].showModal();
});
ui['manage-form'].addEventListener('submit', async (event) => {
  event.preventDefault();
  const name = ui.rename.value.trim();
  if (!name) return;
  const record = { ...localModels.get(activeId), name };
  let saved = true;
  try { await modelStore('put', record); } catch { saved = false; }
  localModels.set(activeId, record);
  current.title = name;
  ui['model-title'].textContent = name;
  refreshModels();
  ui['manage-dialog'].close();
  if (!saved) message('Name updated for this session. Browser storage is unavailable.');
});
ui['remove-model'].addEventListener('click', async () => {
  if (!confirm('Remove this imported model from this browser?')) return;
  const id = activeId;
  try { await modelStore('delete', id); } catch {
    ui['manage-status'].textContent = 'Browser storage could not remove the model. Please try again.';
    return;
  }
  imported.get(id)?.release();
  imported.delete(id);
  localModels.delete(id);
  refreshModels();
  ui['manage-dialog'].close();
  changeModel('pp42');
});

modelStore('getAll').then((records) => {
  for (const record of records) localModels.set(record.id, record);
  refreshModels();
}).catch(() => {});
if (runtime) {
  controls.inert = true;
  changeModel('pp42');
}
