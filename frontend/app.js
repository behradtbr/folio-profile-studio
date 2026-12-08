const $ = (s, root = document) => root.querySelector(s);
const app = $('#app');
const modal = $('#modal');
const state = {csrf: '', data: null, page: 'overview', auth: 'register', busy: false, speaking: false, timer: null, playing: false, slide: 0, dirty: false};
const icons = {
 grid:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
 user:'<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2"/>',
 image:'<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8" cy="8" r="1.5"/><path d="m3 17 5-5 4 4 4-7 5 8"/>',
 spark:'<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5z"/>',
 settings:'<path d="M4 7h16M4 17h16"/><circle cx="8" cy="7" r="3"/><circle cx="16" cy="17" r="3"/>',
 speaker:'<path d="m11 4-6 5H2v6h3l6 5zM15 8a6 6 0 0 1 0 8M18 4a11 11 0 0 1 0 16"/>',
 play:'<path d="m8 4 12 8-12 8z"/>', stop:'<rect x="5" y="5" width="14" height="14" rx="2"/>',
 plus:'<path d="M12 5v14M5 12h14"/>', edit:'<path d="m16 3 5 5-12 12-6 1 1-6zM13 6l5 5"/>',
 lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
 logout:'<path d="M9 4H4v16h5M10 12h11m-5-5 5 5-5 5"/>',
 pin:'<path d="M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 0 1 14 0z"/><circle cx="12" cy="10" r="2"/>',
 trash:'<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7"/>',
 close:'<path d="m6 6 12 12M6 18 18 6"/>', arrow:'<path d="M4 12h16m-6-6 6 6-6 6"/>',
 help:'<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 0 1 6 0c0 2-3 2-3 5M12 17v1"/>'
};
const icon = name => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name] || ''}</svg>`;
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const wave = '<div class="wave" aria-hidden="true">'+ '<i></i>'.repeat(9) +'</div>';
const brand = '<span class="brand">folio<span class="brand-dot">.</span></span>';
const initials = name => name.trim().split(/\s+/).slice(0,2).map(s => s[0]).join('').toUpperCase();
let noticeTimer;
function notice(text) { clearTimeout(noticeTimer); $('#announcement').textContent = text; noticeTimer = setTimeout(() => $('#announcement').textContent = '', 6000); }
async function api(path, {method='GET', body} = {}) {
  const response = await fetch(path, {method, headers: method==='GET' ? {} : {'Content-Type':'application/json','X-Requested-With':'profile-studio','X-CSRF-Token':state.csrf}, body:body===undefined?undefined:JSON.stringify(body)});
  let data;
  try {data = await response.json();} catch {throw new Error('The server returned an unreadable response. Please try again.');}
  if (!response.ok) {
    if (response.status===401 && state.data) { stopMedia();state.data=null;state.csrf='';renderAuth(); }
    const message = typeof data.detail==='string' ? data.detail : 'Check the required fields and try again.';
    throw new Error(message);
  }
  return data;
}
async function refresh() {state.data = await api('/api/dashboard');}
async function tool(name, args) {return api(`/api/tools/${name}`, {method:'POST',body:args});}
function errorIn(form, message) {
  const error = $('.form-error', form);
  if (error) {error.textContent=message;error.tabIndex=-1;error.focus();}
  else notice(message);
}
async function submit(form, fn) {
  if (state.busy) return;
  state.busy = true;
  form.setAttribute('aria-busy','true');
  const button = $('button[type=submit]',form);
  const old = button?.innerHTML;
  if(button){button.disabled=true;button.textContent='Saving…';}
  const err = $('.form-error',form); if(err)err.textContent='';
  try {await fn();} catch(e){errorIn(form,e.message);} finally {state.busy=false;form.removeAttribute('aria-busy');if(button){button.disabled=false;button.innerHTML=old;if(!button.isConnected&&form.id)$(`#${form.id} button[type=submit]`)?.focus({preventScroll:true});}}
}
function renderAuth() {
  state.dirty=false;
  const signup=state.auth==='register';
  app.removeAttribute('aria-busy');
  app.innerHTML=`<main id="main" class="auth"><section class="auth-story">${brand}<h1>A little space.<br>A fuller picture of you.</h1><p>Bring your words and photographs together. Build your profile, hear your story, and let your gallery do the talking.</p><div class="story-visual" aria-hidden="true"><div class="story-disc">${wave}</div><div class="story-paper">${icon('user')}<span></span><span></span><span></span></div></div><p class="story-bottom">Your profile. Your photographs. A place to make them your own.</p></section><section class="auth-panel"><form id="auth-form" class="auth-form"><h2>${signup?'Make yourself at home.':'Welcome back.'}</h2><p class="muted">${signup?'Create your private profile studio.':'Log in to your personal profile studio.'}</p>${signup?'<div class="field"><label for="name">Your name</label><input id="name" name="name" autocomplete="name" maxlength="80" required></div>':''}<div class="field"><label for="email">Email address</label><input id="email" name="email" type="email" maxlength="254" autocomplete="email" required></div><div class="field"><label for="password">Password</label><input id="password" name="password" type="password" minlength="12" maxlength="128" autocomplete="${signup?'new-password':'current-password'}" aria-describedby="password-hint" required><span class="hint" id="password-hint">Use 12–128 characters. A long, unique passphrase works well.</span></div><p class="form-error" id="auth-error" role="alert"></p><button type="submit" class="btn">${signup?'Create account':'Log in'} ${icon('arrow')}</button><p class="auth-switch">${signup?'Already have an account?':'New to Folio?'} <button type="button" class="text-btn" data-action="auth-switch">${signup?'Log in':'Create an account'}</button></p><p class="auth-privacy">${icon('lock')} Your profile and gallery are private to your account. Speech uses the voices available in your browser.</p></form></section></main>`;
  $('#auth-form').addEventListener('submit',e=>{e.preventDefault();submit(e.target,async()=>{
    const body=Object.fromEntries(new FormData(e.target));
    await api(signup?'/api/register':'/api/login',{method:'POST',body});
    state.csrf=(await api('/api/session')).csrf;
    await refresh();state.page='overview';render();notice(signup?'Your studio is ready. Make it yours.':'You are logged in.');
  });});
}
const pages={overview:'Overview',profile:'My profile',gallery:'Photo gallery',automations:'Automations',settings:'Settings'};
function render() {
  state.dirty=false;
  const p=state.data.profile;
  app.innerHTML=`<div class="shell"><aside class="sidebar">${brand}<p class="workspace-label">Your workspace</p><nav class="nav" aria-label="Workspace">${Object.entries(pages).map(([key,label],i)=>`<button data-page="${key}" class="${state.page===key?'active':''}" ${state.page===key?'aria-current="page"':''}>${icon(['grid','user','image','spark','settings'][i])}${label}</button>`).join('')}</nav><div class="sidebar-bottom"><div class="private-note">${icon('lock')} Just for you<br>Your studio is private.</div><div class="account"><div class="avatar" aria-hidden="true">${esc(initials(p.name))}</div><div class="account-text"><div class="account-name">${esc(p.name)}</div><small>Personal account</small></div><button class="icon-btn" data-action="logout" aria-label="Log out">${icon('logout')}</button></div></div></aside><div class="workspace"><header class="topbar"><div class="breadcrumb">Workspace <span aria-hidden="true">/</span> <strong>${pages[state.page]}</strong></div><div class="actions"><span class="pill">${icon('lock')} Private studio</span><button class="icon-btn" data-action="help" aria-label="Open help">${icon('help')}</button></div></header><main id="main" class="main" tabindex="-1">${view()}</main></div></div>`;
  app.removeAttribute('aria-busy');
  bindForms();
}
function heading(title,description,action='') {return `<div class="page-head"><div><h1>${esc(title)}</h1><p>${esc(description)}</p></div>${action}</div>`;}
function profileCanvas() {
  const p=state.data.profile;
  const interests=p.interests.split(',').map(t=>t.trim()).filter(Boolean);
  return `<article class="profile-canvas"><div class="canvas-cover" aria-hidden="true"></div><div class="canvas-top"><div class="avatar large" aria-hidden="true">${esc(initials(p.name))}</div><span class="pill">${icon('lock')} Personal profile</span></div><div class="canvas-body"><h2>${esc(p.name)}</h2><p class="headline">${esc(p.headline||'A new story starts here.')}</p><div class="location">${icon('pin')} ${esc(p.location||'Add your location')}</div><p class="bio">${esc(p.about||'What makes you, you? Add a few words about yourself to bring your profile to life.')}</p><div class="chips">${interests.map(t=>`<span class="chip">${esc(t)}</span>`).join('')}</div></div><div class="canvas-footer"><button class="listen" data-action="speak-profile">${icon('speaker')} Listen to my profile</button><span>Words, with a voice.</span></div></article>`;
}
function photoGrid(photos=state.data.photos) {
  if(!photos.length) return `<div class="empty-gallery"><div class="empty-symbol">${icon('image')}</div><div><h3>Your gallery starts with one photo.</h3><p>Upload something that tells a little of your story.</p></div><button class="btn secondary" data-page="gallery">${icon('plus')} Add a photo</button></div>`;
  return `<div class="gallery-grid">${photos.map(photo=>`<figure class="photo-card"><button class="photo-open" data-action="open-photo" data-id="${photo.id}" aria-label="View ${esc(photo.caption||'photo')}"><img src="/api/photos/${photo.id}" alt="${esc(photo.caption||'Your uploaded photograph')}" loading="lazy"></button><figcaption class="photo-caption"><p>${esc(photo.caption||'Untitled photo')}</p><button class="icon-btn" data-action="delete-photo" data-id="${photo.id}" aria-label="Delete ${esc(photo.caption||'photo')}">${icon('trash')}</button></figcaption></figure>`).join('')}</div>`;
}
function overview() {
  const p=state.data.profile, photos=state.data.photos;
  const checks=[['Your name',!!p.name],['A headline & location',!!p.headline&&!!p.location],['A little about you',!!p.about],['Your interests',!!p.interests],['Your first photograph',!!photos.length]];
  const percent=checks.filter(x=>x[1]).length*20;
  return `${heading(`Hello, ${p.name.split(' ')[0]}.`,'This is your space. Make it feel like you.',`<button class="btn" data-page="profile">${icon('edit')} Edit profile</button>`)}<div class="overview-grid">${profileCanvas()}<aside class="guide"><h2>A fuller picture of you</h2><p>A few small details make your profile feel a lot more personal.</p><div class="progress-label"><span>Profile completeness</span><strong>${percent}%</strong></div><progress value="${percent}" max="100" aria-label="Profile completeness">${percent}%</progress><ul class="checklist">${checks.map(([label,done])=>`<li><span class="checkmark ${done?'done':''}" aria-hidden="true">${done?'✓':''}</span>${label}<span class="sr-only">${done?' (complete)':' (not complete)'}</span></li>`).join('')}</ul><button class="btn secondary" data-page="${percent===80&&!photos.length?'gallery':'profile'}">${percent===100?'Review your profile':'Keep making it yours'} ${icon('arrow')}</button></aside></div><div class="speech-strip"><div class="speech-icon">${icon('speaker')}</div><div><h3>Your words, brought to life.</h3><p>Listen to your profile or play a narrated photo gallery.</p></div><button class="text-btn" data-page="automations">Set up automations</button></div><div class="section-head"><div><h2>Your photo gallery</h2><p>${photos.length?`${photos.length} of 50 photos • A collection of your moments.`:'A little more of your world.'}</p></div><button class="text-btn" data-page="gallery">${photos.length?'View all photos':'Open gallery'}</button></div>${photoGrid(photos.slice(0,3))}<div class="footer-note"><span>${icon('lock')} Everything here is private to your account.</span><span>Made for your words and your world.</span></div>`;
}
function profileEditor() {
  const p=state.data.profile;
  return `${heading('My profile','The details that make your story yours.',`<button class="btn secondary" data-action="preview-profile">${icon('user')} Preview profile</button>`)}<form id="profile-form" class="editor"><div class="editor-head"><h2>Your story</h2><p>Your saved details appear on your overview. Only you can see them.</p></div><div class="form-grid">${[['name','Your name',80,'name'],['headline','Headline',160,'organization-title'],['location','Location',120,'address-level2'],['interests','Interests',500,'off']].map(([key,label,max,auto])=>`<div class="field"><label for="p-${key}">${label}${key==='name'?' (required)':''}</label><input id="p-${key}" name="${key}" value="${esc(p[key])}" maxlength="${max}" autocomplete="${auto}" ${key==='name'?'required':''} ${key==='interests'?'aria-describedby="interests-hint"':''}>${key==='interests'?'<span id="interests-hint" class="hint">Separate interests with commas.</span>':''}</div>`).join('')}<div class="field full"><div class="section-speak"><label for="p-about">About you</label><div class="actions"><button type="button" class="listen" data-action="speak-field" data-field="about">${icon('speaker')} Listen</button><button type="button" class="listen" data-action="stop-speech">Stop speech</button></div></div><textarea id="p-about" name="about" rows="7" maxlength="5000" aria-describedby="about-hint">${esc(p.about)}</textarea><span class="hint" id="about-hint">Share a little about yourself. Up to 5,000 characters.</span></div></div><p class="form-error" id="profile-error" role="alert"></p><div class="form-footer"><p>Changes are saved when you choose Save profile.</p><button type="submit" class="btn">Save profile</button></div></form>`;
}
function gallery() {
  return `${heading('Photo gallery','A collection of moments, places, and things you love.',`<button class="btn secondary" data-action="slideshow" ${state.data.photos.length?'':'disabled title="Upload a photo first"'}>${icon('play')} Play gallery</button>`)}<form class="upload-panel" id="upload-form"><h2>Add a moment</h2><div class="upload-grid"><div class="field"><label for="photo-file">Choose a photo</label><input id="photo-file" type="file" accept="image/jpeg,image/png,image/webp" required aria-describedby="photo-hint"><span class="hint" id="photo-hint">JPEG, PNG or WebP. Maximum 5 MB and 20 megapixels.</span></div><div class="field"><label for="photo-caption">Caption</label><input id="photo-caption" name="caption" maxlength="300" placeholder="The story behind this photo" aria-describedby="caption-hint"><span class="hint" id="caption-hint">Optional. Captions can be read during playback.</span></div><button class="btn" type="submit">${icon('plus')} Upload photo</button></div><p class="form-error" id="upload-error" role="alert"></p></form><div class="section-head"><div><h2>Your photographs</h2><p>${state.data.photos.length} of 50 photos used. Original upload order.</p></div><button class="text-btn" data-page="automations">Playback settings</button></div>${state.data.photos.length?photoGrid():`<div class="empty-center"><div class="empty-symbol">${icon('image')}</div><h2>No photos yet.</h2><p>Choose a photo above and add your first moment.</p></div>`}`;
}
function automations() {
  const s=state.data.settings;
  return `${heading('Bring your profile to life','Set the pace, choose a voice, and press play.')}<div class="automation-layout"><form class="editor" id="automation-form"><div class="editor-head"><h2>Gallery playback</h2><p>Play your photos in order. Playback starts only when you choose Play gallery.</p></div><div class="field"><label for="interval">Time between photos</label><select name="interval" id="interval">${[3,5,8,10,15,20,30].map(n=>`<option value="${n}" ${s.interval===n?'selected':''}>${n} seconds</option>`).join('')}</select></div><label class="check-field"><input type="checkbox" name="speak_captions" ${s.speak_captions?'checked':''}><span>Read photo captions aloud<br><small class="muted">Each caption plays as its photo appears.</small></span></label><div class="editor-head"><h2>Text-to-speech</h2><p>These settings also apply when listening to your profile.</p></div><div id="speech-support" class="note-box">${'speechSynthesis' in window?'Voices come from your browser and device. Availability and pronunciation can vary; some voices use your device’s online speech services.':'Speech is unavailable in this browser. Try a current Chrome, Edge, or Safari browser on a device with installed voices.'}</div><div class="field"><label for="voice">Voice</label><select id="voice" name="voice"><option value="">Device default</option></select></div><div class="field"><label for="rate">Speaking speed</label><select id="rate" name="rate">${[0.5,0.75,1,1.25,1.5,1.75,2].map(n=>`<option value="${n}" ${s.rate===n?'selected':''}>${n===1?'Normal':n+'×'}</option>`).join('')}</select></div><div class="actions"><button type="button" class="btn secondary" data-action="test-voice">${icon('speaker')} Test saved voice</button><button type="button" class="btn quiet" data-action="stop-speech">${icon('stop')} Stop speech</button></div><p class="speech-status" id="speech-status" role="status"></p><p class="form-error" id="automation-error" role="alert"></p><div class="form-footer"><p>Save before testing your changes.</p><button class="btn" type="submit">Save settings</button></div></form><aside class="play-panel">${wave}<h2>Your stories.<br>On a little loop.</h2><p>Turn your gallery into a slideshow. Add captions to give each photograph its own voice.</p><button class="btn" data-action="slideshow" ${state.data.photos.length?'':'disabled'}>${icon('play')} Play gallery</button>${state.data.photos.length?'':'<p>Upload your first photo to start playback.</p>'}<p>Stop at any time. Leaving this page stops all playback.</p></aside></div>`;
}
const toolLabels={update_profile:'Profile updated',upload_photo:'Photo uploaded',delete_photo:'Photo deleted',save_automation:'Playback settings saved'};
function settings() {
  return `${heading('Your account','A few details about your private studio.')}<section class="editor"><div class="editor-head"><h2>Account details</h2><p>Your account email is used to log in.</p></div><div class="field"><label for="account-email">Email address</label><input id="account-email" type="email" value="${esc(state.data.email)}" readonly></div><div class="note-box">Your profile and photographs are private. Logging out stops playback and revokes this session.</div><button class="btn secondary" data-action="logout">${icon('logout')} Log out</button></section><section class="editor activity-panel"><h2>Recent activity</h2><p class="muted small">Your most recent saved changes.</p>${state.data.events.length?`<ul class="activity">${state.data.events.map(e=>`<li><span>${toolLabels[e.tool]||esc(e.tool)}</span><time datetime="${new Date(e.created*1000).toISOString()}">${new Date(e.created*1000).toLocaleString(undefined,{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'})}</time></li>`).join('')}</ul>`:'<p class="muted small">No saved changes yet. Start with your profile.</p>'}</section>`;
}
function view(){return ({overview,profile:profileEditor,gallery,automations,settings}[state.page]||overview)();}
function bindForms() {
  $('#profile-form')?.addEventListener('submit',e=>{e.preventDefault();submit(e.target,async()=>{
    const result=await tool('update_profile',{...Object.fromEntries(new FormData(e.target)),version:state.data.profile.version});
    state.dirty=false;await refresh();render();notice('Profile saved. Your overview is up to date.');
  });});
  $('#upload-form')?.addEventListener('submit',e=>{e.preventDefault();submit(e.target,async()=>{
    const file=$('#photo-file').files[0];if(!file)throw new Error('Choose a photo first.');
    if(file.size>5000000)throw new Error('Choose a photo smaller than 5 MB.');
    const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=()=>reject(new Error('Cannot read this file. Choose it again.'));reader.readAsDataURL(file);});
    await tool('upload_photo',{data,caption:$('#photo-caption').value});await refresh();render();notice('Photo added to your gallery.');
  });});
  $('#automation-form')?.addEventListener('submit',e=>{e.preventDefault();submit(e.target,async()=>{
    const form=new FormData(e.target);await tool('save_automation',{interval:Number(form.get('interval')),speak_captions:form.has('speak_captions'),rate:Number(form.get('rate')),voice:form.get('voice')});
    state.dirty=false;await refresh();render();notice('Playback settings saved.');
  });});
  for(const f of [$('#profile-form'),$('#automation-form')]) f?.addEventListener('input',()=>state.dirty=true);
  loadVoices();
}
function loadVoices(){
  const select=$('#voice');if(!select||!('speechSynthesis'in window))return;
  const voices=window.speechSynthesis.getVoices();
  select.innerHTML='<option value="">Device default</option>'+voices.map(v=>`<option value="${esc(v.voiceURI)}">${esc(v.name)} (${esc(v.lang)})</option>`).join('');
  if(state.data.settings.voice&&!voices.some(v=>v.voiceURI===state.data.settings.voice))select.insertAdjacentHTML('beforeend',`<option value="${esc(state.data.settings.voice)}">Saved voice unavailable on this device</option>`);
  select.value=state.data.settings.voice;
}
if('speechSynthesis'in window)window.speechSynthesis.addEventListener('voiceschanged',loadVoices);
function speak(text){
  if(!('speechSynthesis'in window)){notice('Speech is unavailable. Try a browser with text-to-speech support.');return;}
  if(!text.trim()){notice('Add some text before listening.');return;}
  stopSpeech();
  try {
  const utterance=new SpeechSynthesisUtterance(text);
  utterance.rate=state.data.settings.rate;
  utterance.voice=window.speechSynthesis.getVoices().find(v=>v.voiceURI===state.data.settings.voice)||null;
  state.speaking=true;
  const status=$('#speech-status');if(status)status.textContent='Speaking… Use Stop speech to cancel.';
  utterance.onend=()=>{state.speaking=false;if(status)status.textContent='Finished speaking.';};
  utterance.onerror=e=>{state.speaking=false;if(e.error!=='interrupted'&&e.error!=='canceled')notice('This voice could not play. Choose another voice or check your device audio.');};
  window.speechSynthesis.speak(utterance);
  } catch {state.speaking=false;notice('Speech could not start. Choose another voice or check your device audio.');}
}
function stopSpeech(){if('speechSynthesis'in window)window.speechSynthesis.cancel();state.speaking=false;const status=$('#speech-status');if(status)status.textContent='Speech stopped.';}
function pauseGallery(){clearInterval(state.timer);state.timer=null;state.playing=false;const b=$('[data-action="toggle-play"]',modal);if(b)b.innerHTML=icon('play')+' Play';}
function stopMedia(){pauseGallery();stopSpeech();}
function openDialog(html,player=false){if(modal.open)modal.close();modal.classList.toggle('player',player);modal.innerHTML=html;modal.showModal();}
const dialogHead=title=>`<div class="dialog-head"><h2 id="dialog-title">${title}</h2><button class="icon-btn" data-action="close-dialog" aria-label="Close dialog">${icon('close')}</button></div>`;
modal.addEventListener('close',()=>stopMedia());
modal.addEventListener('keydown',e=>{
  if(e.key!=='Tab')return;
  const controls=[...modal.querySelectorAll('button:not(:disabled),a[href],input:not(:disabled),select:not(:disabled),textarea:not(:disabled),[tabindex="0"]')].filter(el=>el.getClientRects().length);
  const first=controls[0],last=controls.at(-1);
  if(!first){e.preventDefault();modal.focus();return;}
  if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();}
  else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}
});
function showSlide(){
  const photos=state.data.photos;if(!photos.length)return;
  state.slide=(state.slide+photos.length)%photos.length;
  const photo=photos[state.slide];$('#slide-image').src=`/api/photos/${photo.id}`;$('#slide-image').alt=photo.caption||'Your uploaded photograph';$('#slide-caption').textContent=photo.caption||'Untitled photo';$('#slide-count').textContent=`${state.slide+1} of ${photos.length}`;
  stopSpeech();if(state.playing&&state.data.settings.speak_captions&&photo.caption)speak(photo.caption);
}
function startGallery(){
  if(!state.data.photos.length)return;
  state.playing=true;showSlide();
  $('[data-action="toggle-play"]',modal).innerHTML=icon('stop')+' Pause';
  clearInterval(state.timer);state.timer=setInterval(showNext,state.data.settings.interval*1000);
}
function showNext(){state.slide++;showSlide();}
function player(index=0,autoplay=false){
  state.slide=index;
  openDialog(`${dialogHead('Your gallery')}<img class="player-image" id="slide-image" alt=""><p class="player-caption" id="slide-caption"></p><div class="player-controls"><span id="slide-count" aria-live="polite"></span><div class="actions"><button class="btn secondary" data-action="previous-slide">Previous</button><button class="btn" data-action="toggle-play">${icon('play')} Play</button><button class="btn secondary" data-action="next-slide">Next</button></div></div>`,true);
  showSlide();if(autoplay)startGallery();
}
async function navigate(page){
  if(state.busy)return;
  if(state.dirty&&!window.confirm('Leave without saving your changes?'))return;
  stopMedia();state.page=page;render();$('#main').focus({preventScroll:true});window.scrollTo(0,0);
}
async function handleAction(action,button){
  switch(action){
    case 'auth-switch':state.auth=state.auth==='register'?'login':'register';renderAuth();$('#email').focus();break;
    case 'logout':
      if(state.dirty&&!window.confirm('Log out without saving your changes?'))return;
      await api('/api/logout',{method:'POST',body:{}});stopMedia();state.data=null;state.csrf='';state.auth='login';renderAuth();notice('You are logged out.');break;
    case 'help':openDialog(`${dialogHead('Make yourself at home')}<p><strong>My profile</strong> is where you edit your name, headline, location, biography, and interests. Save your changes to update your overview.</p><p><strong>Photo gallery</strong> holds your JPEG, PNG, and WebP uploads. Add a caption if you want it read aloud.</p><p><strong>Automations</strong> lets you set your slideshow timing, voice, and speaking speed. Save settings, then choose Play gallery.</p><p>Speech depends on browser voices and device audio. All playback stops when you close the player or log out.</p>`);break;
    case 'preview-profile':openDialog(`${dialogHead('Saved profile preview')}${profileCanvas()}<p class="small">This preview shows your last saved profile.</p><button class="btn secondary" data-action="stop-speech">Stop speech</button>`);break;
    case 'speak-profile':speak(['name','headline','location','about','interests'].map(k=>state.data.profile[k]).filter(Boolean).join('. '));notice('Reading your profile. Use Stop speech to cancel.');
      if(!modal.open)openDialog(`${dialogHead('Listen to your profile')}<p>Your saved profile is being read aloud with your saved voice settings.</p><button class="btn secondary" data-action="stop-speech">${icon('stop')} Stop speech</button>`);break;
    case 'speak-field':speak($(`[name="${button.dataset.field}"]`)?.value||'');break;
    case 'test-voice':speak('Your words, brought to life. Welcome to your personal profile studio.');break;
    case 'stop-speech':stopSpeech();break;
    case 'close-dialog':modal.close();break;
    case 'slideshow':player(0,true);break;
    case 'open-photo':player(state.data.photos.findIndex(p=>p.id===button.dataset.id));break;
    case 'toggle-play':if(state.playing){pauseGallery();stopSpeech();}else startGallery();break;
    case 'next-slide':showNext();break;
    case 'previous-slide':state.slide--;showSlide();break;
    case 'delete-photo':
      openDialog(`${dialogHead('Delete this photo?')}<p>This removes the photo and its caption from your gallery. This action cannot be undone.</p><div class="actions"><button class="btn secondary" data-action="close-dialog">Keep photo</button><button class="btn danger" data-action="confirm-delete" data-id="${button.dataset.id}">Delete photo</button></div><p class="form-error" id="delete-error" role="alert"></p>`);break;
    case 'confirm-delete':
      button.disabled=true;
      try{await tool('delete_photo',{photo_id:button.dataset.id});await refresh();modal.close();render();notice('Photo deleted.');}catch(e){$('#delete-error').textContent=e.message;button.disabled=false;}break;
  }
}
document.addEventListener('click',e=>{
  const button=e.target.closest('button');if(!button||button.disabled)return;
  if(button.dataset.page){navigate(button.dataset.page);return;}
  if(button.dataset.action)handleAction(button.dataset.action,button).catch(err=>notice(err.message));
});
window.addEventListener('beforeunload',e=>{stopMedia();if(state.dirty){e.preventDefault();e.returnValue='';}});
document.addEventListener('visibilitychange',()=>{if(document.hidden){pauseGallery();stopSpeech();}});
async function boot(){
  try{const s=await api('/api/session');if(s.authenticated){state.csrf=s.csrf;await refresh();render();}else renderAuth();}
  catch(e){app.removeAttribute('aria-busy');app.innerHTML=`<main id="main" class="error-page">${brand}<h1>Your studio could not open.</h1><p>${esc(e.message)}</p><button class="btn" id="retry">Try again</button></main>`;$('#retry').onclick=boot;}
}
boot();
