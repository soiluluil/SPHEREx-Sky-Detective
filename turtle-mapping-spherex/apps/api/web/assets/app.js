const state = { requestId: null, observations: [], selected: new Set(), frames: [], index: 0, timer: null, zoom: 1, pan:{x:0,y:0}, rotation:0, mode: 'blink', lastSearch: null, catalogs:{}, catalogVersion:{}, currentDetections:null, catalogMatches:[], matchVersion:0, projectionVersion:0 };
const $ = (id) => document.getElementById(id);
const form = $('search-form');

function showNotice(message, kind = 'info') {
  const node = $('notice'); node.textContent = message; node.className = `notice${kind === 'error' ? ' error' : ''}`; node.hidden = false;
}
function clearNotice() { $('notice').hidden = true; $('notice').textContent = ''; }
function setBusy(busy) { $('search-button').disabled = busy; $('search-button').innerHTML = busy ? '<span>◌</span> Searching IRSA…' : '<span class="search-icon">⌕</span> Find observations <span class="arrow">↗</span>'; }
function num(value) { const n = Number(value); return Number.isFinite(n) ? n : null; }
function fmtCoord(ra, dec) { return `RA ${Number(ra).toFixed(4)}° · DEC ${Number(dec) >= 0 ? '+' : ''}${Number(dec).toFixed(4)}°`; }
function fmtDate(value) {
  if (!value) return 'Time unavailable';
  const d = new Date(value);
  if (Number.isNaN(d.valueOf())) return value;
  return new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'medium', timeZone: 'UTC' }).format(d) + ' UTC';
}
function cleanWave(frame) {
  if (frame.wavelength_min_um == null || frame.wavelength_max_um == null) return 'Not in search metadata';
  return `${Number(frame.wavelength_min_um).toFixed(3)}–${Number(frame.wavelength_max_um).toFixed(3)} μm*`;
}
function writeUrl(extra = {}) {
  const url = new URL(location.href);
  for (const key of ['ra', 'dec', 'radius', 'start', 'end','wave-min','wave-max','detector']) {
    const value = $(key).value;
    if (value) url.searchParams.set(key, value); else url.searchParams.delete(key);
  }
  url.searchParams.set('mode', state.mode);
  if (state.selected.size) url.searchParams.set('obs', [...state.selected].join(',')); else url.searchParams.delete('obs');
  if (state.frames.length) url.searchParams.set('frame', String(state.index)); else url.searchParams.delete('frame');
  for (const [key, value] of Object.entries(extra)) url.searchParams.set(key, value);
  history.replaceState({}, '', url);
}

async function checkHealth() {
  const dot = document.querySelector('.status-dot');
  try {
    const response = await fetch('/api/v1/health');
    if (!response.ok) throw new Error();
    dot.className = 'status-dot ok'; $('service-label').textContent = 'API online · archive checked on search';
  } catch {
    dot.className = 'status-dot off'; $('service-label').textContent = 'API unavailable';
  }
}


function renderInventory() {
  const host = $('observation-list'); host.replaceChildren();
  $('result-count').textContent = `${state.observations.length} RESULTS`;
  if (!state.observations.length) {
    const empty = document.createElement('div'); empty.className = 'list-empty'; empty.textContent = 'No observations match these filters. Try a different date range, wavelength band, detector, or a wider field radius.'; host.append(empty);
    $('load-selected').disabled = true; return;
  }
  state.observations.forEach((item) => {
    const row = document.createElement('div'); row.className = 'observation-row';
    const checkbox = document.createElement('input'); checkbox.type = 'checkbox'; checkbox.checked = state.selected.has(item.observation_id); checkbox.setAttribute('aria-label', `Select observation ${item.archive_id}`);
    checkbox.addEventListener('change', () => {
      if (checkbox.checked) state.selected.add(item.observation_id); else state.selected.delete(item.observation_id);
      if (state.selected.size > 6) { checkbox.checked = false; state.selected.delete(item.observation_id); showNotice('Choose up to six observations per cutout request.'); }
      $('load-selected').disabled = state.selected.size === 0;
      writeUrl();
    });
    const main = document.createElement('div'); main.className = 'observation-main';
    const open = document.createElement('button'); open.type = 'button'; open.textContent = item.archive_id || item.observation_id; open.title = 'Inspect archive metadata';
    open.addEventListener('click', () => showInventoryMetadata(item));
    const sub = document.createElement('small'); sub.textContent = `${fmtDate(item.observation_time_start)} · ${item.release} · ${item.wavelength_min_um == null ? 'wavelength coverage unavailable' : cleanWave(item)}${item.upload_id ? ' · approved community FITS' : ''}`;
    main.append(open, sub);
    const detector = document.createElement('span'); detector.className = 'observation-type'; detector.textContent = item.detector || '—';
    row.append(checkbox, main, detector); host.append(row);
  });
  $('load-selected').disabled = state.selected.size === 0;
}

function showInventoryMetadata(item) {
  $('meta-date').textContent = fmtDate(item.observation_time_start);
  $('meta-detector').textContent = item.detector || 'Not reported';
  $('meta-release').textContent = item.release || item.collection || 'Not reported';
  $('meta-wave').textContent = cleanWave(item);
  $('meta-units').textContent = 'Available after FITS cutout';
  $('quality-copy').textContent = 'IRSA search metadata do not include decoded pixel flags. Select and load the FITS cutout to inspect extension availability.';
  $('archive-link').href = item.source_url;
  $('archive-link').textContent = 'Open archive FITS product ↗';
  $('frame-date').textContent = `${fmtDate(item.observation_time_start)} · ${item.detector || 'detector unavailable'}`;
}

async function runSearch({ restore = false } = {}) {
  clearNotice();
  const restoreParams = restore ? new URL(location.href).searchParams : null;
  const restoreIds = restoreParams?.get('obs')?.split(',').filter(Boolean) || [];
  const restoreFrame = Number(restoreParams?.get('frame'));
  const ra = num($('ra').value), dec = num($('dec').value), radius = num($('radius').value);
  if (ra === null || ra < 0 || ra >= 360 || dec === null || dec < -90 || dec > 90) { showNotice('Enter RA from 0° to less than 360° and declination from −90° to +90°.', 'error'); return; }
  if ($('start').value && $('end').value && $('start').value > $('end').value) { showNotice('The start date must be earlier than or equal to the end date.', 'error'); return; }
  const sampleMode = new URL(location.href).searchParams.get('sample') === 'spherex-dr1-d2';
  const params = new URLSearchParams({ ra, dec, radius, max_frames: sampleMode ? '100' : '36' });
  if (sampleMode) params.set('sample', 'spherex-dr1-d2');
  if ($('start').value) params.set('start', $('start').value);
  if ($('end').value) params.set('end', $('end').value);
  if ($('wave-min').value) params.set('wavelength_min_um',$('wave-min').value);
  if ($('wave-max').value) params.set('wavelength_max_um',$('wave-max').value);
  if ($('detector').value) params.set('detector',$('detector').value);
  setBusy(true); $('service-label').textContent = 'Searching SPHEREx collections';
  state.selected.clear(); state.frames = []; state.requestId = null; state.index = 0; state.catalogs = {}; state.currentDetections = null; state.catalogMatches = []; $('catalog-markers').replaceChildren(); $('science-results').hidden = true; document.querySelectorAll('[data-catalog]').forEach(box => { box.checked = false; }); stopPlayback(); updateFrameControls();
  try {
    const response = await fetch(`/api/v1/search?${params}`);
    const body = await response.json();
    if (!response.ok) throw new Error(body.detail || 'Archive search failed.');
    state.requestId = body.request_id; state.observations = body.observations || []; state.lastSearch = { ra, dec, radius };
    $('meta-coords').textContent = `${ra.toFixed(4)}°, ${dec >= 0 ? '+' : ''}${dec.toFixed(4)}°`;
    $('field-coords').textContent = fmtCoord(ra, dec);
    $('result-count').textContent = `${state.observations.length} RESULTS`;
    $('timeline-count').textContent = `${state.observations.length} found`;
    $('service-label').textContent = 'API online · search completed';
    $('empty-state').hidden = false; $('frame-image').hidden = true; $('field-label').hidden = true; $('image-overlay').hidden = true;
    renderInventory();
    if (!restore) writeUrl();
    if (body.warnings?.length) showNotice(body.warnings.join(' '), state.observations.length ? 'info' : 'error');
    if (body.limitations?.length) $('quality-copy').textContent = body.limitations.join(' ');
    if (sampleMode) {
      const sample = state.observations.find((item) => item.archive_id === '2025W19_1B_0166_1' && item.detector === 'D2');
      if (sample) {
        state.selected.add(sample.observation_id);
        renderInventory();
        const loaded = await loadSelected();
        if (loaded) {
          showNotice('NASA SPHEREx DR1 tutorial observation loaded. Display preview only; consult the FITS metadata for scientific interpretation.', 'info');
        }
      }
    }
    if (restore) {
      restoreIds.forEach((id) => { if (state.observations.some((item) => item.observation_id === id)) state.selected.add(id); });
      renderInventory();
      if (state.selected.size) await loadSelected(true, restoreFrame);
      else writeUrl();
    }
  } catch (error) {
    $('service-label').textContent = 'Archive search unavailable';
    showNotice(error.message || 'The archive could not be reached. Please retry.', 'error');
  } finally { setBusy(false); }
}

function updateFrameControls() {
  const hasFrames = state.frames.length > 0;
  const many = state.frames.length > 1;
  const sequence = checkSequence(state.frames);
  const distinctTimes = new Set(state.frames.map((frame) => frame.observation_time_start).filter(Boolean)).size;
  const distinctBands = new Set(state.frames.map((frame) => {
    if(frame.wavelength_min_um==null||frame.wavelength_max_um==null)return null;
    const low=Number(frame.wavelength_min_um),high=Number(frame.wavelength_max_um);
    return Number.isFinite(low)&&Number.isFinite(high)?((low+high)/2).toFixed(2):null;
  }).filter(Boolean)).size;
  $('previous').disabled = !many; $('next').disabled = !many; $('play').disabled = !many || !sequence.ok; $('speed').disabled = !many || !sequence.ok;
  if (!sequence.ok && state.timer) stopPlayback();
  $('timeline').disabled = !hasFrames; $('timeline').max = String(Math.max(0, state.frames.length - 1)); $('timeline').value = String(state.index);
  $('contrast').disabled = !hasFrames; $('stretch').disabled = !hasFrames;
  $('brightness').disabled=!hasFrames;
  $('stack').disabled=!many; $('spectrum').disabled=distinctBands<2; $('detect').disabled=!hasFrames; $('tracklets').disabled=distinctTimes<3;
  $('stack').title=many?'Needs same-detector frames with overlapping wavelength coverage.':'Load at least two observations to stack.';
  $('spectrum').title=distinctBands>=2?'Needs per-pixel wavelength maps (CWAVE/WCS-WAVE) and at least two wavelength bands.':'Load at least two different wavelength bands to extract a spectrum.';
  $('tracklets').title=distinctTimes>=3?'Builds candidate tracklets; it does not validate orbits.':'Load observations from at least three distinct times.';
  document.querySelector('.mode[data-mode="side"]')?.setAttribute('title',many?'Shows adjacent raw cutouts; no registration is applied.':'Load at least two cutouts for side-by-side viewing.');
  document.querySelector('.mode[data-mode="difference"]')?.setAttribute('title',many?'Runs WCS-registered, background-subtracted difference imaging; compatibility is checked by the science worker.':'Load exactly two timestamped observations to create a difference image.');
  $('science-help').textContent=!hasFrames?'Load an observation to enable source detection. Difference/stack need 2 compatible frames; spectrum needs 2 wavelength bands; tracklets need 3 distinct times.':`Loaded ${state.frames.length} frame${many?'s':''}: ${distinctTimes} distinct time${distinctTimes===1?'':'s'}, ${distinctBands} wavelength band${distinctBands===1?'':'s'}. Stack/difference require compatible WCS, detector and wavelength coverage; spectra need CWAVE/WCS-WAVE maps.`;
  $('frame-index').textContent = hasFrames ? `FRAME ${String(state.index + 1).padStart(2, '0')} / ${String(state.frames.length).padStart(2, '0')}` : 'NO FRAME';
  $('timeline-count').textContent = `${state.frames.length} loaded`;
}

function checkSequence(frames) {
  if (frames.length < 2) return { ok: false, reason: 'Load at least two observations to play a sequence.' };
  const first = frames[0];
  if (!first.detector || frames.some((frame) => frame.detector !== first.detector)) return { ok: false, reason: 'These cutouts use different detectors. Select one detector before temporal playback.' };
  if (!first.release || frames.some((frame) => frame.release !== first.release)) return { ok: false, reason: 'These cutouts use different archive releases. Select one release before temporal playback.' };
  const bounds = frames.map((frame) => [Number(frame.wavelength_min_um), Number(frame.wavelength_max_um)]);
  if (bounds.some(([low, high]) => !Number.isFinite(low) || !Number.isFinite(high))) return { ok: false, reason: 'Wavelength coverage is missing for one or more frames, so temporal playback is disabled.' };
  if (bounds.some(([low, high]) => Math.abs(low - bounds[0][0]) > 0.01 || Math.abs(high - bounds[0][1]) > 0.01)) return { ok: false, reason: 'These cutouts have different wavelength coverage. Select a compatible wavelength range before temporal playback.' };
  const times = frames.map((frame) => Date.parse(frame.observation_time_start || '')).filter(Number.isFinite);
  if (times.length !== frames.length || new Set(times).size < 2) return { ok: false, reason: 'At least two distinct observation times are required for temporal playback.' };
  return { ok: true };
}

async function loadSelected(restore = false, restoreFrame = null) {
  if (!state.requestId || state.selected.size === 0) return;
  clearNotice();
  const ids = [...state.selected];
  $('load-selected').disabled = true; $('load-selected').textContent = 'Retrieving FITS cutouts…';
  try {
    const response = await fetch('/api/v1/cutouts', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ request_id: state.requestId, frame_ids: ids, ra: state.lastSearch.ra, dec: state.lastSearch.dec, radius: state.lastSearch.radius }) });
    const body = await response.json();
    if (!response.ok) throw new Error(body.detail || 'Cutout request failed.');
    state.frames = body.frames || []; state.index = 0;
    if (body.failures?.length) showNotice(`${body.frames.length} cutout(s) loaded; ${body.failures.length} could not be retrieved. ${body.failures.map((x) => `${x.archive_id}: ${x.reason}`).join(' ')}`, body.frames.length ? 'info' : 'error');
    if (!state.frames.length) {
      showNotice(body.failures?.length
        ? `NASA FITS retrieval failed: ${body.failures.map((x) => `${x.archive_id}: ${x.reason}`).join(' ')}`
        : 'No selected cutouts were available.', 'error');
      return false;
    }
    const params = new URL(location.href).searchParams;
    const requestedFrame = restoreFrame === null ? Number(params.get('frame')) : restoreFrame;
    if (restore && Number.isInteger(requestedFrame) && requestedFrame >= 0 && requestedFrame < state.frames.length) state.index = requestedFrame;
    renderFrame();
    const sequence = checkSequence(state.frames);
    if (state.frames.length > 1 && !sequence.ok) showNotice(`${sequence.reason} The cutouts remain available for frame stepping and side-by-side inspection; they are raw, unregistered previews.`);
    if (body.failures?.length) {
      showNotice(`Partial FITS retrieval: ${body.frames.length} loaded, ${body.failures.length} failed. ${body.failures.map((x) => `${x.archive_id}: ${x.reason}`).join(' ')}`, 'error');
      writeUrl();
      return false;
    }
    if (body.warnings?.length) showNotice(body.warnings.join(' '), 'info');
    writeUrl();
    return true;
  } catch (error) {
    showNotice(error.message || 'The selected cutouts could not be loaded.', 'error');
    return false;
  } finally { $('load-selected').disabled = state.selected.size === 0; $('load-selected').innerHTML = 'Load selected cutouts <span>→</span>'; }
}

function renderFrame() {
  const frame = state.frames[state.index]; if (!frame) return;
  $('frame-image').src = renderUrl(frame); $('frame-image').hidden = false; $('empty-state').hidden = true;
  $('field-label').hidden = false; $('image-overlay').hidden = false;
  $('overlay-detector').textContent = `${frame.detector || 'Detector unavailable'} · ${frame.release || ''}`;
  $('overlay-time').textContent = fmtDate(frame.observation_time_start);
  $('frame-date').textContent = fmtDate(frame.observation_time_start);
  $('meta-date').textContent = fmtDate(frame.observation_time_start);
  $('meta-detector').textContent = frame.detector || 'Not reported';
  $('meta-release').textContent = frame.release || frame.collection || 'Not reported';
  $('meta-wave').textContent = cleanWave(frame);
  $('meta-units').textContent = frame.image_unit || 'Not reported in FITS header';
  $('quality-copy').textContent = `${frame.quality_status}. FITS HDUs: ${(frame.fits_hdus || []).join(', ') || 'not reported'}. ${frame.has_celestial_wcs ? 'Celestial WCS is present; astrometric alignment has not been validated.' : 'No recognized celestial WCS was found.'} ${frame.variance_available ? 'Variance extension available.' : 'Variance extension not found.'}`;
  $('archive-link').href = frame.source_url; $('archive-link').textContent = `Open ${frame.archive_id || 'source'} in IRSA ↗`;
  $('timeline').value = String(state.index); $('field-coords').textContent = fmtCoord(state.lastSearch.ra, state.lastSearch.dec);
  updateFrameControls(); updateSideBySide(); writeUrl();
}

function updateSideBySide() {
  const isSide = state.mode === 'side' && state.frames.length >= 2;
  $('image-stage').classList.toggle('side-view', isSide);
  $('second-image-wrap').hidden = !isSide;
  if (isSide) $('second-image').src = renderUrl(state.frames[(state.index + 1) % state.frames.length]);
  document.querySelectorAll('.mode[data-mode]').forEach((button) => button.classList.toggle('active', button.dataset.mode === state.mode));
}
function setFrame(index) { if (!state.frames.length) return; state.index = (index + state.frames.length) % state.frames.length; renderFrame(); if(document.querySelector('[data-catalog="gaia"]')?.checked)loadCatalog('gaia',true);else renderCatalogMarkers(); }
function stopPlayback() { if (state.timer) clearInterval(state.timer); state.timer = null; $('play').textContent = '▶'; $('play').setAttribute('aria-label', 'Play observation sequence'); }
function togglePlayback() {
  if (state.timer) { stopPlayback(); return; }
  if (!checkSequence(state.frames).ok) return;
  $('play').textContent = 'Ⅱ'; $('play').setAttribute('aria-label', 'Pause observation sequence');
  state.timer = setInterval(() => setFrame(state.index + 1), Number($('speed').value));
}

form.addEventListener('submit', (event) => { event.preventDefault(); runSearch(); });
$('refresh-search').addEventListener('click', () => runSearch());
$('load-selected').addEventListener('click', () => loadSelected());
$('previous').addEventListener('click', () => setFrame(state.index - 1));
$('next').addEventListener('click', () => setFrame(state.index + 1));
$('play').addEventListener('click', togglePlayback);
$('timeline').addEventListener('input', () => setFrame(Number($('timeline').value)));
$('speed').addEventListener('change', () => { if (state.timer) { stopPlayback(); togglePlayback(); } });
$('contrast').addEventListener('input', () => { $('frame-image').style.filter = `contrast(${$('contrast').value}%)`; });
$('zoom-in').addEventListener('click', () => setZoom(state.zoom + .2));
$('zoom-out').addEventListener('click', () => setZoom(state.zoom - .2));
$('zoom-value').addEventListener('click', () => setZoom(1));
function renderUrl(frame){const d=frame.fits_checksum_sha256;if(!d)return frame.preview_url;return `/api/v1/previews/${d}-${$('stretch').value}-${String(Number($('brightness').value)+50).padStart(3,'0')}-${String(Number($('contrast').value)).padStart(3,'0')}.png`;}
function setZoom(value) { state.zoom = Math.min(4, Math.max(.5, value)); $('zoom-value').textContent = `${state.zoom.toFixed(1).replace('.0', '')}×`; applyImageTransform(); }
function applyImageTransform(){const transform=`translate(${state.pan.x}px,${state.pan.y}px) rotate(${state.rotation}deg) scale(${state.zoom})`;$('frame-image').style.transform=transform;$('second-image').style.transform=transform;$('catalog-markers').style.transform=transform;}
function rerenderFrame(){const frame=state.frames[state.index];if(!frame)return;$('frame-image').src=renderUrl(frame);if(state.mode==='side')$('second-image').src=renderUrl(state.frames[(state.index+1)%state.frames.length]);renderCatalogMarkers();}
document.querySelectorAll('.mode[data-mode]').forEach((button) => button.addEventListener('click', () => {
  if (button.dataset.mode === 'difference') {
    runScienceJob('difference');
    return;
  }
  if (button.dataset.mode === 'side' && state.frames.length < 2) { showNotice('Load at least two cutouts to compare them side by side.'); return; }
  state.mode = button.dataset.mode; updateSideBySide(); writeUrl();
  if (state.mode === 'side' && !checkSequence(state.frames).ok) showNotice('These raw previews span different detectors, wavelength coverage, or observation times. Side-by-side is exploratory context only; no registration or calibrated comparison has been applied.');
}));
async function resolveName(){const name=$('object-name').value.trim();if(!name)return showNotice('Enter an object name first.','error');const button=$('resolve-name');button.disabled=true;$('resolved-name').textContent='Resolving…';try{const response=await fetch(`/api/v1/resolve?name=${encodeURIComponent(name)}`);const body=await response.json();if(!response.ok)throw new Error(body.detail||'Could not resolve that name.');$('ra').value=body.ra.toFixed(6);$('dec').value=body.dec.toFixed(6);$('resolved-name').textContent=`${body.name}: ${body.ra.toFixed(4)}°, ${body.dec>=0?'+':''}${body.dec.toFixed(4)}°`;await runSearch();}catch(error){$('resolved-name').textContent='';showNotice(error.message,'error');}finally{button.disabled=false;}}
$('resolve-name').addEventListener('click',resolveName);$('object-name').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();resolveName();}});
async function runScienceJob(kind){const minimum=kind==='difference'||kind==='stack'||kind==='spectrum'?2:kind==='detect'?1:3;if(state.frames.length<minimum){showNotice(`${kind} needs ${minimum} loaded observation${minimum===1?'':'s'}. Select and load them first.`,'error');return;}const selectedFrames=state.frames.slice(0,kind==='difference'?2:undefined);if(kind==='difference')selectedFrames.sort((a,b)=>Date.parse(a.observation_time_start)-Date.parse(b.observation_time_start));state.differencePair=selectedFrames;const ids=selectedFrames.map(x=>x.observation_id);if(ids.some(x=>!x)){showNotice('The selected product is missing an archive observation ID.','error');return;}const payload={request_id:state.requestId,frame_ids:ids,ra:state.lastSearch.ra,dec:state.lastSearch.dec,radius:state.lastSearch.radius,threshold_sigma:Number($('threshold-sigma').value),aperture_px:Number($('aperture-px').value)};$('job-state').textContent=`Submitting ${kind}…`;try{const response=await fetch(`/api/v1/jobs/${kind}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});let body=await response.json();if(!response.ok)throw new Error(body.detail||'Processing job could not be submitted.');$('job-state').textContent=`${kind} queued · ${body.queue}`;for(let attempt=0;attempt<900;attempt++){await new Promise(r=>setTimeout(r,1000));const statusResponse=await fetch(body.status_url);body=await statusResponse.json();if(!statusResponse.ok)throw new Error(body.detail||'Could not read job status.');if(body.status==='complete'){const result=body.result||{};$('job-state').textContent=`${kind} complete`;if(result.preview_url){$('frame-image').src=result.preview_url;$('frame-image').hidden=false;$('empty-state').hidden=true;$('preview-tag').textContent='DERIVED PRODUCT · REVIEW WARNINGS';}if(kind==='difference'){$('raw-frame-a').src=renderUrl(state.frames[0]);$('raw-frame-b').src=renderUrl(state.frames[1]);$('raw-comparison').hidden=false;$('image-stage').dataset.product='difference';$('frame-image').alt='Later minus earlier SPHEREx difference image';document.querySelectorAll('.mode[data-mode]').forEach(x=>x.classList.toggle('active',x.dataset.mode==='difference'));}renderJobLinks(result);showNotice((result.warnings||[]).join(' ')||'Processing completed.');if(kind==='detect'||kind==='tracklets')showScienceResult(result);return;}if(body.status==='failed')throw new Error(body.error||`${kind} processing failed.`);if(attempt%5===4)$('job-state').textContent=`${kind} ${body.status}…`;}}catch(error){$('job-state').textContent='';showNotice(error.message,'error');}}
function renderJobLinks(result){const node=$('job-state');for(const [key,label] of [['fits_url','Download FITS product'],['csv_url','Download CSV spectrum'],['report_url','Download PDF report']])if(result[key]){const a=document.createElement('a');a.href=result[key];a.textContent=label;a.target='_blank';a.rel='noreferrer';a.className='job-download';node.append(' · ',a);}}
function showScienceResult(result){const host=$('science-results');host.replaceChildren();host.hidden=false;if(result.points){state.currentDetections=null;const title=document.createElement('h3');title.textContent='Sampled aperture flux by SPHEREx band';host.append(title);const pts=result.points.filter(p=>Number.isFinite(Number(p.wavelength_um))&&Number.isFinite(Number(p.flux)));if(pts.length){const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 640 240');svg.setAttribute('role','img');svg.setAttribute('aria-label','Flux versus wavelength');const minX=Math.min(...pts.map(p=>+p.wavelength_um)),maxX=Math.max(...pts.map(p=>+p.wavelength_um)),minY=Math.min(...pts.map(p=>+p.flux)),maxY=Math.max(...pts.map(p=>+p.flux));const sx=x=>40+(x-minX)/Math.max(maxX-minX,1e-9)*570,sy=y=>210-(y-minY)/Math.max(maxY-minY,1e-9)*180;const axis=document.createElementNS(svg.namespaceURI,'path');axis.setAttribute('d','M40 15V210H620');axis.setAttribute('fill','none');axis.setAttribute('stroke','#86968a');svg.append(axis);const line=document.createElementNS(svg.namespaceURI,'polyline');line.setAttribute('points',pts.map(p=>`${sx(+p.wavelength_um)},${sy(+p.flux)}`).join(' '));line.setAttribute('fill','none');line.setAttribute('stroke','#4d8763');line.setAttribute('stroke-width','2');svg.append(line);for(const p of pts){const c=document.createElementNS(svg.namespaceURI,'circle');c.setAttribute('cx',sx(+p.wavelength_um));c.setAttribute('cy',sy(+p.flux));c.setAttribute('r','3');c.setAttribute('fill','#547e61');svg.append(c);}host.append(svg);}const table=document.createElement('table');table.innerHTML='<thead><tr><th>Wavelength μm</th><th>Flux</th><th>Uncertainty</th><th>UTC</th></tr></thead>';const body=document.createElement('tbody');for(const p of pts.slice(0,120)){const tr=document.createElement('tr');for(const value of [p.wavelength_um,p.flux,p.uncertainty??'Not reported',p.time??'Not reported']){const td=document.createElement('td');td.textContent=String(value);tr.append(td);}body.append(tr);}table.append(body);host.append(table);showNotice(result.warnings?.join(' ')||'Aperture spectrum complete.');return;}if(result.detections){state.currentDetections=result.detections;state.catalogMatches=[];const title=document.createElement('h3');title.textContent=`${result.detections.length} detections · ${result.threshold_sigma}σ`;host.append(title);showNotice(`${result.detections.length} source candidates above threshold. Review quality flags and artifacts; these are not classifications.`);updateCatalogMatches();}if(result.candidates){state.currentDetections=null;const title=document.createElement('h3');title.textContent=`${result.candidates.length} unverified tracklet candidates`;host.append(title);const table=document.createElement('table');table.innerHTML='<thead><tr><th>Candidate</th><th>Epochs</th><th>Mean SNR</th><th>Motion arcsec/day</th><th>Direction °</th><th>Status</th></tr></thead>';const body=document.createElement('tbody');for(const candidate of result.candidates){const row=document.createElement('tr');for(const value of [candidate.candidate_id,candidate.epoch_count,Number(candidate.mean_snr).toFixed(1),candidate.motion_arcsec_per_day?.toFixed(3)??'—',candidate.position_angle_deg?.toFixed(1)??'—',candidate.status]){const td=document.createElement('td');td.textContent=String(value);row.append(td);}body.append(row);}table.append(body);host.append(table);showNotice(result.warning);}}
const showScienceResultBeforeOrbitCheck = showScienceResult;
showScienceResult = function(result) {
  showScienceResultBeforeOrbitCheck(result);
  if (!Array.isArray(result.candidates) || !result.candidates.length) return;
  const panel = document.createElement('section'); panel.className = 'orbit-check-panel';
  const title = document.createElement('h3'); title.textContent = 'Check a known orbit with NASA/JPL'; panel.append(title);
  const label = document.createElement('label'); label.textContent = 'Known asteroid or comet designation';
  const input = document.createElement('input'); input.className = 'orbit-designation'; input.maxLength = 80; input.placeholder = 'e.g. 99942 or Apophis'; label.append(input); panel.append(label);
  const select = document.createElement('select'); select.className = 'orbit-candidate';
  result.candidates.forEach((candidate, index) => { const option = document.createElement('option'); option.value = String(index); option.textContent = `Candidate ${candidate.candidate_id} · ${candidate.epoch_count} epochs`; select.append(option); }); panel.append(select);
  const button = document.createElement('button'); button.type = 'button'; button.className = 'quick-button orbit-check-button'; button.textContent = 'Compare JPL ephemeris'; panel.append(button);
  const output = document.createElement('pre'); output.className = 'orbit-check-output'; output.hidden = true; panel.append(output);
  panel.dataset.candidates = JSON.stringify(result.candidates.map(candidate => candidate.positions));
  $('science-results').append(panel);
};
document.querySelectorAll('.science-tools button').forEach(b=>b.addEventListener('click',()=>runScienceJob(b.id)));
document.addEventListener('click', async event => {
  const button = event.target.closest('.orbit-check-button'); if (!button) return;
  const panel = button.closest('.orbit-check-panel'); const designation = panel.querySelector('.orbit-designation').value.trim();
  if (!designation) { panel.querySelector('.orbit-designation').focus(); showNotice('Enter a known asteroid or comet designation first.','error'); return; }
  const candidates = JSON.parse(panel.dataset.candidates || '[]'); const positions = candidates[Number(panel.querySelector('.orbit-candidate').value)];
  button.disabled = true; button.textContent = 'Querying NASA/JPL…';
  try {
    const response = await fetch('/api/v1/orbits/known-body-check',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({designation,positions:positions.map(p=>({time:p.time,ra:p.ra,dec:p.dec,astrometric_error_arcsec:p.astrometric_error_arcsec}))})});
    const body = await response.json(); if (!response.ok) throw new Error(body.detail || 'Known-orbit comparison failed.');
    const lines = [`${body.designation} · ${body.status.replaceAll('_',' ')}`,`JPL orbit solution: ${body.orbit_solution_date || 'date not supplied'} · data arc: ${body.data_arc_days ?? 'unknown'} days · observations used: ${body.observations_used_by_jpl ?? 'unknown'}`,`Mean residual: ${body.mean_residual_arcsec.toFixed(2)}″ · max: ${body.max_residual_arcsec.toFixed(2)}″`,...body.epochs.map(row=>`${row.time}: ${row.residual_arcsec.toFixed(2)}″ residual (${row.consistent?'within':'outside'} ${row.accepted_tolerance_arcsec.toFixed(1)}″ screening tolerance)`),'',...body.limitations];
    const output = panel.querySelector('.orbit-check-output'); output.textContent = lines.join('\n'); output.hidden = false;
  } catch (error) { showNotice(error.message,'error'); }
  finally { button.disabled = false; button.textContent = 'Compare JPL ephemeris'; }
});
document.querySelectorAll('[data-catalog]').forEach(box=>box.addEventListener('change',()=>loadCatalog(box.dataset.catalog,box.checked)));
async function loadCatalog(name,enabled){state.catalogVersion[name]=(state.catalogVersion[name]||0)+1;const version=state.catalogVersion[name];if(!enabled){delete state.catalogs[name];renderCatalogMarkers();updateCatalogMatches();return;}const p=state.lastSearch;if(!p)return;const epoch=state.frames[state.index]?.observation_time_start;try{const query=new URLSearchParams({ra:String(p.ra),dec:String(p.dec),radius:String(p.radius)});if(name==='gaia'&&epoch)query.set('epoch',epoch);const response=await fetch(`/api/v1/catalog/${name}?${query}`);const body=await response.json();if(version!==state.catalogVersion[name])return;if(!response.ok)throw new Error(body.detail||`${name} query failed.`);state.catalogs[name]=body.rows||[];renderCatalogMarkers();updateCatalogMatches();showNotice(`${body.count} ${body.source} sources loaded.${name==='gaia'&&epoch?' Gaia proper motions were advanced to the selected exposure epoch.':''} ${body.note}`);}catch(error){if(version===state.catalogVersion[name])showNotice(error.message,'error');}}
async function updateCatalogMatches(){
  const version=++state.matchVersion;
  const host=$('science-results');
  host.querySelector('.match-summary')?.remove();
  host.querySelector('.match-table')?.remove();
  const rows=Object.entries(state.catalogs).flatMap(([catalog,items])=>items.map(row=>({...row,catalog})));
  if(!state.currentDetections?.length||!rows.length){state.catalogMatches=[];renderCatalogMarkers();return;}
  try{
    const response=await fetch('/api/v1/crossmatch',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({detections:state.currentDetections.map((d,i)=>({id:String(i+1),ra:d.ra,dec:d.dec,astrometric_error_arcsec:d.astrometric_error_arcsec})),catalog_rows:rows.map(({id,label,ra,dec,catalog,position_error_ra_mas,position_error_dec_mas})=>({id:String(id||''),label:`${catalog.toUpperCase()} ${label||id||''}`,ra,dec,position_error_ra_mas,position_error_dec_mas})),tolerance_arcsec:2})});
    const body=await response.json();if(version!==state.matchVersion)return;if(!response.ok)throw new Error(body.detail||'Catalog cross-match failed.');
    state.catalogMatches=body.matches||[];renderCatalogMarkers();
    const summary=document.createElement('p');summary.className='match-summary';summary.textContent=`${state.catalogMatches.length} one-to-one positional matches across ${rows.length} sources. Gaia uses the selected exposure epoch when proper motion is measured; astrometric errors set a 3σ match radius (minimum 2″, maximum 30″). Matches remain candidates.`;host.append(summary);
    const table=document.createElement('table');table.className='match-table';const thead=document.createElement('thead'),head=document.createElement('tr');for(const label of ['Detection','Catalog source','Separation (″)','Match radius (″)']){const th=document.createElement('th');th.textContent=label;head.append(th);}thead.append(head);table.append(thead);
    const bodyNode=document.createElement('tbody');for(const match of state.catalogMatches){const row=document.createElement('tr');for(const value of [match.detection_index+1,match.catalog_label||match.catalog_id,match.separation_arcsec.toFixed(3),match.accepted_tolerance_arcsec.toFixed(3)]){const cell=document.createElement('td');cell.textContent=String(value);row.append(cell);}bodyNode.append(row);}table.append(bodyNode);host.append(table);
  }catch(error){showNotice(error.message,'error');}
}
async function renderCatalogMarkers(){const version=++state.projectionVersion;const host=$('catalog-markers'),frame=state.frames[state.index];host.replaceChildren();if(!frame?.fits_checksum_sha256)return;const rows=Object.entries(state.catalogs).flatMap(([catalog,items])=>items.map(row=>({...row,catalog})));if(!rows.length)return;try{const response=await fetch('/api/v1/project',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({fits_checksum_sha256:frame.fits_checksum_sha256,positions:rows.map(({ra,dec,id,label,catalog,epoch_propagated})=>({ra,dec,id,label,catalog,epoch_propagated}))})});const body=await response.json();if(!response.ok)throw new Error(body.detail||'Could not project catalog positions through the FITS WCS.');if(version!==state.projectionVersion||frame!==state.frames[state.index])return;const stage=$('image-stage'),rect=stage.getBoundingClientRect(),[height,width]=body.image_shape,aspect=width/height,displayWidth=Math.min(rect.width,rect.height*aspect),displayHeight=displayWidth/aspect,offsetX=(rect.width-displayWidth)/2,offsetY=(rect.height-displayHeight)/2;host.replaceChildren();host.dataset.projection=body.projection;const matchedIds=new Set(state.catalogMatches.map(match=>String(match.catalog_id)));for(const point of body.positions){const mark=document.createElement('span');mark.className=`catalog-mark ${point.catalog||'context'}${matchedIds.has(String(point.id))?' matched':''}`;mark.style.left=`${offsetX+point.x/width*displayWidth}px`;mark.style.top=`${offsetY+point.y/height*displayHeight}px`;mark.title=`${(point.catalog||'catalog').toUpperCase()}: ${point.label||point.id||''}${point.epoch_propagated?' · proper-motion propagated to exposure epoch':''}${matchedIds.has(String(point.id))?' · matched to a detected source':''}`;mark.setAttribute('aria-label',mark.title);host.append(mark);}}catch(error){showNotice(error.message,'error');}}
$('stretch').addEventListener('change',rerenderFrame);$('brightness').addEventListener('input',rerenderFrame);$('contrast').addEventListener('input',rerenderFrame);
$('orientation').addEventListener('click',()=>{state.rotation=(state.rotation+90)%360;$('orientation').textContent=`Rotate view · ${state.rotation}°`;applyImageTransform();});
let drag=null;$('image-stage').addEventListener('pointerdown',e=>{if(!state.frames.length||e.target.closest('button,a,input,select'))return;drag={x:e.clientX-state.pan.x,y:e.clientY-state.pan.y,id:e.pointerId};$('image-stage').setPointerCapture(e.pointerId);$('image-stage').classList.add('dragging');});$('image-stage').addEventListener('pointermove',e=>{if(!drag)return;state.pan={x:e.clientX-drag.x,y:e.clientY-drag.y};applyImageTransform();});for(const type of ['pointerup','pointercancel'])$('image-stage').addEventListener(type,()=>{drag=null;$('image-stage').classList.remove('dragging');});
document.querySelectorAll('.quick-targets button').forEach((button) => button.addEventListener('click', () => {
  $('ra').value = button.dataset.ra; $('dec').value = button.dataset.dec; runSearch();
}));
$('copy-link').addEventListener('click', async () => {
  writeUrl();
  try { await navigator.clipboard.writeText(location.href); showNotice('Shareable investigation link copied. The link restores coordinates, filters, selected observations, and the current frame.'); }
  catch { showNotice(`Copy this investigation URL: ${location.href}`); }
});
document.addEventListener('keydown', (event) => {
  if (event.target.matches('input,select,button')) return;
  if (event.code === 'Space' && state.frames.length > 1) { event.preventDefault(); togglePlayback(); }
  if (event.key === 'ArrowLeft' && state.frames.length > 1) setFrame(state.index - 1);
  if (event.key === 'ArrowRight' && state.frames.length > 1) setFrame(state.index + 1);
});

async function initialize() {
  await checkHealth();
  window.startSpaceScene?.();
  const params = new URL(location.href).searchParams;
  const sampleMode = params.get('sample') === 'spherex-dr1-d2';
  if (sampleMode) { $('ra').value = '304.693508808'; $('dec').value = '42.4436872991'; $('radius').value = '0.02'; $('detector').value = 'D2'; }
  const requestedRa = Number(params.get('ra'));
  const requestedDec = Number(params.get('dec'));
  const validDeepLinkCoordinates = !sampleMode
    && params.has('ra') && params.has('dec')
    && Number.isFinite(requestedRa) && requestedRa >= 0 && requestedRa < 360
    && Number.isFinite(requestedDec) && requestedDec >= -90 && requestedDec <= 90;
  if (!sampleMode) {
    if (validDeepLinkCoordinates) {
      $('ra').valueAsNumber = requestedRa;
      $('dec').valueAsNumber = requestedDec;
    }
    const numericRanges = {
      'wave-min': [0, 100, false],
      'wave-max': [0, 100, false],
    };
    for (const [key, [minimum, maximum, inclusiveMinimum]] of Object.entries(numericRanges)) {
      if (!params.has(key) || !$(key)) continue;
      const candidate = Number(params.get(key));
      if (Number.isFinite(candidate) && (inclusiveMinimum ? candidate >= minimum : candidate > minimum) && candidate < maximum) {
        $(key).valueAsNumber = candidate;
      }
    }
    if (params.has('radius') && ['0.02', '0.05', '0.1', '0.2'].includes(params.get('radius'))) {
      $('radius').selectedIndex = Array.from($('radius').options).findIndex(option => option.value === params.get('radius'));
    }
    if (params.has('detector') && /^(D[1-6])?$/.test(params.get('detector'))) {
      $('detector').selectedIndex = Array.from($('detector').options).findIndex(option => option.value === params.get('detector'));
    }
    for (const key of ['start', 'end']) {
      const value = params.get(key) || '';
      if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
        const parsed = new Date(value + 'T00:00:00Z');
        if (!Number.isNaN(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === value) $(key).valueAsDate = parsed;
      }
    }
  }
  const mode = params.get('mode'); if (mode === 'side') state.mode = 'side';
  $('meta-coords').textContent = `${Number($('ra').value).toFixed(4)}°, ${Number($('dec').value) >= 0 ? '+' : ''}${Number($('dec').value).toFixed(4)}°`;
  if (sampleMode || validDeepLinkCoordinates) await runSearch({ restore: !sampleMode });
}
initialize();
