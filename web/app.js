const intro = document.getElementById('intro');
const panel = document.getElementById('panel');
const frame = document.getElementById('workspace');
const status = document.getElementById('offline-status');
document.getElementById('connect').addEventListener('click', () => {
  intro.hidden = true;
  panel.hidden = false;
  document.body.classList.add('workspace');
  frame.src = 'http://127.0.0.1:8001/workspace';
});
document.getElementById('back').addEventListener('click', () => {
  frame.removeAttribute('src');
  panel.hidden = true;
  intro.hidden = false;
  document.body.classList.remove('workspace');
});
if ('serviceWorker' in navigator && window.isSecureContext) {
  navigator.serviceWorker.register('./sw.js').then(() => navigator.serviceWorker.ready)
    .then(() => { status.textContent = 'Offline portal assets installed. Local backend still required.'; })
    .catch(() => { status.textContent = 'Offline portal cache unavailable. Open the local workspace directly.'; });
} else {
  status.textContent = 'Offline portal cache unavailable in this browser.';
}
