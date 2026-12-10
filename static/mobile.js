/* Phone controls for the header menu, sheet filters and card-style tables. mobile.css decides when they apply. */

document.addEventListener("DOMContentLoaded", function () {
  document.documentElement.classList.add("js-mobile");
  mountHeaderMenu();
  mountFilterToggle();
  labelTables();
});

function mountHeaderMenu() {
  const barre = document.querySelector(".barre");
  const bouton = document.getElementById("bouton-menu");
  if (!barre || !bouton) return;

  function setOpen(ouvert) {
    barre.classList.toggle("ouverte", ouvert);
    bouton.setAttribute("aria-expanded", ouvert ? "true" : "false");
    /* The account links are listed directly inside the open menu. */
    const compte = barre.querySelector("#nav-compte details");
    if (compte) compte.open = ouvert;
  }

  bouton.addEventListener("click", function () {
    setOpen(!barre.classList.contains("ouverte"));
  });
  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape" || !barre.classList.contains("ouverte")) return;
    setOpen(false);
    bouton.focus();
  });
  document.addEventListener("click", function (event) {
    if (barre.classList.contains("ouverte") && !barre.contains(event.target)) setOpen(false);
  });
}

function mountFilterToggle() {
  const filtres = document.querySelector(".filtres-fiches");
  const bouton = document.getElementById("bouton-filtres");
  if (!filtres || !bouton) return;

  function setOpen(ouvert) {
    filtres.classList.toggle("ouvert", ouvert);
    bouton.setAttribute("aria-expanded", ouvert ? "true" : "false");
  }

  /* Staff pages list nothing until a course is chosen, so their filters start open. */
  setOpen(Boolean(document.getElementById("staff-config")));
  bouton.addEventListener("click", function () {
    setOpen(!filtres.classList.contains("ouvert"));
  });
}

function labelTables() {
  const contenu = document.getElementById("contenu");
  if (!contenu) return;

  function labelAll() {
    contenu.querySelectorAll("table.comptes").forEach(function (table) {
      const titres = Array.from(table.querySelectorAll("thead th"), function (th) {
        return th.textContent.trim();
      });
      /* Explicit roles keep table semantics when CSS turns rows into blocks. */
      table.setAttribute("role", "table");
      table.querySelectorAll("tr").forEach(function (ligne) {
        ligne.setAttribute("role", "row");
        Array.from(ligne.children).forEach(function (cellule, rang) {
          const entete = cellule.tagName === "TH";
          cellule.setAttribute("role", entete ? "columnheader" : "cell");
          if (!entete) cellule.dataset.label = titres[rang] || "";
        });
      });
    });
  }

  labelAll();
  /* Tables are filled and refreshed by page scripts. */
  new MutationObserver(labelAll).observe(contenu, { childList: true, subtree: true });
}
