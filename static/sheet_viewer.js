/* Zoom the safe page image and report a rendering failure without leaving the reader. */
document.addEventListener("DOMContentLoaded", function () {
  const panel = document.getElementById("reader-raster");
  const zoom = document.getElementById("reader-zoom");
  const image = document.getElementById("reader-image");

  function showError() {
    panel.hidden = true;
    document.getElementById("reader-image-error").hidden = false;
  }

  zoom.addEventListener("change", function () {
    panel.dataset.zoom = zoom.value;
    panel.scrollLeft = 0;
  });
  image.addEventListener("error", showError);
  if (image.complete && !image.naturalWidth) showError();
});
