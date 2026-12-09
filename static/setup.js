document.addEventListener("DOMContentLoaded", function () {
  const configuration = document.getElementById("site-configuration");
  configuration.addEventListener("change", function (event) {
    if (event.target.name === "theme" && event.target.checked) {
      document.documentElement.dataset.theme = event.target.value;
    }
  });

  const panel = document.getElementById("setup-accounts");
  if (!panel) return;
  const add = document.getElementById("setup-add-account");
  const template = document.getElementById("setup-account-template");
  add.addEventListener("click", function () {
    if (panel.childElementCount >= 20) return;
    const row = template.content.firstElementChild.cloneNode(true);
    const remove = row.querySelector(".setup-remove-account");
    remove.hidden = false;
    remove.addEventListener("click", function () {
      row.remove();
      add.disabled = false;
      add.focus();
    });
    panel.append(row);
    add.disabled = panel.childElementCount >= 20;
    row.querySelector("input").focus();
  });
});
