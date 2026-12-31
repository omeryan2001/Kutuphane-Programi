(() => {
  const video = document.getElementById('guide-video');
  document.getElementById('guide-expand').addEventListener('click', async () => {
    if (video.paused) video.play().catch(() => {});
    try {
      if (video.requestFullscreen) return await video.requestFullscreen();
      if (video.webkitEnterFullscreen) {
        if (video.readyState) video.webkitEnterFullscreen();
        else video.addEventListener('loadedmetadata', () => video.webkitEnterFullscreen(), {once:true});
        return;
      }
    } catch {}
    video.pause();
    location.assign(video.src);
  });
})();
