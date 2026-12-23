/* DIVAMAX free-source player switcher.
 * Primary: direct MP4 file hosted by Internet Archive, where available.
 * Backup: the official Internet Archive embedded player for the same item.
 */
(() => {
  'use strict';
  const video = document.getElementById('freeNativePlayer');
  const nativeStage = document.getElementById('nativeStage');
  const archiveStage = document.getElementById('archiveStage');
  const nativeTab = document.getElementById('nativeTab');
  const archiveTab = document.getElementById('archiveTab');
  const error = document.getElementById('nativeError');
  if (!archiveStage || !archiveTab) return;

  function select(which) {
    const nativeOn = which === 'native' && !!nativeStage;
    const leavingArchive = nativeOn && !archiveStage.hidden;
    if (nativeStage) nativeStage.hidden = !nativeOn;
    archiveStage.hidden = nativeOn;
    if (leavingArchive) {
      // The embed is cross-origin, so it can't be paused from here. Swapping in
      // a fresh copy stops it; otherwise both soundtracks play at once.
      const frame = document.getElementById('archivePlayerFrame');
      if (frame) frame.replaceWith(frame.cloneNode(false));
    }
    if (nativeTab) nativeTab.setAttribute('aria-pressed', String(nativeOn));
    archiveTab.setAttribute('aria-pressed', String(!nativeOn));
    if (video) {
      if (nativeOn) {
        const p = video.play();
        if (p && typeof p.catch === 'function') p.catch(() => {});
      } else {
        video.pause();
      }
    }
  }

  if (nativeTab) nativeTab.addEventListener('click', () => select('native'));
  archiveTab.addEventListener('click', () => select('archive'));
  if (video) {
    const fallback = () => {
      if (error) error.hidden = false;
      select('archive');
    };
    // Capture phase: a file that fails to load fires `error` on the <source>
    // child, and that event does not bubble up to <video>.
    video.addEventListener('error', fallback, true);
    // The file may already have failed before this deferred script ran.
    if (video.networkState === HTMLMediaElement.NETWORK_NO_SOURCE) fallback();
  }
})();
