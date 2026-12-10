/* Delete buttons on the list of sheets without an owner. Assignment uses the shared form handler. */

document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("[data-supprimer]").forEach(function (bouton) {
    bouton.addEventListener("click", function () {
      deleteSheet(bouton.dataset.supprimer);
    });
  });
});
