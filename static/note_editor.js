/* Build editable document blocks. Preview and saves use the same validated server format. */
document.addEventListener("DOMContentLoaded", function () {
  // Prefer the shared Note Editor package when its reviewed upstream asset is
  // available. The application-specific adapter keeps course and save logic
  // here; this file also retains a local fallback.
  if (window.NoteEditor?.mount) {
    const initial = readJson("note-data");
    const form = document.getElementById("note-editor");
    const course = mountCourseSelector(document.getElementById("selecteur"), {
      valeurs: initial.revision ? initial.metadata : initial.course
    });
    course.demarrer();
    const frenchLabels = {
      "Add at most 12 images.": "Ajoute au maximum 12 images.",
      "Add between 1 and 80 blocks.": "Ajoute entre 1 et 80 blocs.",
      "Back to editing": "Revenir à l’édition",
      "Bold": "Gras", "Callout": "Encadré", "Center text": "Centrer le texte",
      "Change width": "Changer la largeur", "Code": "Code", "Delete block": "Supprimer le bloc",
      "Delete this block?": "Supprimer ce bloc ?",
      "Enter a valid link address.": "Saisis une adresse de lien valide.",
      "Font size": "Taille de police", "Formatting": "Mise en forme", "Heading": "Intertitre",
      "Image": "Image", "Image caption and description": "Description et légende de l’image",
      "Insert link": "Insérer le lien", "Italic": "Italique", "Link": "Lien",
      "Link address": "Adresse du lien", "List": "Liste", "Move block down": "Descendre le bloc",
      "Move block up": "Monter le bloc", "Preview": "Aperçu",
      "Preview unavailable.": "Aperçu indisponible.", "Programming language": "Langage de programmation",
      "Replace image": "Remplacer l’image",
      "Select a PNG, JPEG or WebP image under 20 MiB.": "Choisis une image PNG, JPEG ou WebP de moins de 20 Mio.",
      "Text": "Texte", "Text background": "Couleur de fond du texte",
      "Text color": "Couleur du texte", "The image is invalid or too large.": "L’image est invalide ou trop volumineuse.",
      "Unable to save": "Enregistrement impossible"
    };
    const translateEditor = message => tr(frenchLabels[message] || message);
    const requireResponse = response => {
      if (!response.ok) throw new Error(response.data.error || tr("Réponse inattendue du serveur."));
      return response.data;
    };
    window.NoteEditor.mount(document, {
      document: initial.document,
      translate: translateEditor,
      status: (message, type) => showStatus("note-status", translateEditor(message), type),
      preview: async note => requireResponse(await api(form.dataset.previewUrl, {
        method: "POST", json: { document: note }
      })).html,
      highlight: async (text, language) => requireResponse(await api(form.dataset.highlightUrl, {
        method: "POST", json: { text, language }
      })).html,
      save: async note => {
        const chosen = course.lire();
        if (!chosen) {
          showStatus("note-status", tr("Choisis une matière, une classe et une spécialité."), "erreur");
          return false;
        }
        const data = requireResponse(await api(form.dataset.saveUrl, {
          method: "POST",
          json: {
            ...chosen, title: form.elements.title.value, desc: form.elements.desc.value,
            revision: initial.revision, document: note
          }
        }));
        const id = initial.metadata.id || data.metadata.id;
        window.location.assign("/fiches/" + encodeURIComponent(id) + "/lire");
        return true;
      }
    });
    return;
  }
  const initial = readJson("note-data");
  const form = document.getElementById("note-editor");
  const editor = document.getElementById("note-work");
  const container = document.getElementById("note-blocks");
  const preview = document.getElementById("note-preview");
  const toggle = document.getElementById("toggle-note-preview");
  const submit = form.querySelector("button[type=submit]");
  const imageInput = document.getElementById("note-image-input");
  const titles = {
    heading: tr("Intertitre"), text: tr("Texte"), callout: tr("Encadré"), image: tr("Image"), code: tr("Code")
  };
  const course = mountCourseSelector(document.getElementById("selecteur"), {
    valeurs: initial.revision ? initial.metadata : initial.course
  });
  course.demarrer();
  let blockNumber = 0;
  let dirty = false;
  let pending = false;
  let imageTarget = null;

  function status(message, type) {
    showStatus("note-status", message, type);
  }

  function markDirty() {
    dirty = true;
    status("", "");
  }

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function control(label, icon, action) {
    const button = element("button", "note-small-button", icon || label);
    button.type = "button";
    button.title = label;
    button.setAttribute("aria-label", label);
    button.dataset.action = action;
    return button;
  }

  function field(block, name, label, input) {
    input.id = block.id + "-" + name;
    input.dataset.field = name;
    const caption = element("label", "champ", label);
    caption.htmlFor = input.id;
    caption.append(input);
    block.append(caption);
    return input;
  }

  function openPicker(block = null) {
    if (pending) return;
    if (!block && container.children.length >= 80) {
      status(tr("Ajoute entre 1 et 80 blocs."), "erreur");
      return;
    }
    const images = container.querySelectorAll('[data-kind="image"]');
    if (!block && images.length >= 12) {
      status(tr("Ajoute au maximum 12 images."), "erreur");
      return;
    }
    imageTarget = block;
    imageInput.value = "";
    imageInput.click();
  }

  function updateOrder() {
    const blocks = Array.from(container.children);
    blocks.forEach(function (block, index) {
      block.querySelector('[data-action="up"]').disabled = index === 0;
      block.querySelector('[data-action="down"]').disabled = index === blocks.length - 1;
    });
  }

  function richTextToMarkdown(node) {
    if (node.nodeType === Node.TEXT_NODE) {
      return node.data.replaceAll("\u00a0", " ").replace(/[\\`*_\[\]<>|~]/g, "\\$&");
    }
    const content = Array.from(node.childNodes, richTextToMarkdown).join("");
    switch (node.nodeName) {
      case "B":
      case "STRONG":
        return content.trim() ? content.replace(/^(\s*)(.*?)(\s*)$/s, "$1**$2**$3") : content;
      case "I":
      case "EM":
        return content.trim() ? content.replace(/^(\s*)(.*?)(\s*)$/s, "$1*$2*$3") : content;
      case "BR":
        return "\n";
      case "P":
      case "DIV": {
        const align = ["center", "right", "justify"].includes(node.style.textAlign) ? node.style.textAlign : "";
        return "\n\n" + (align ? "[[align=" + align + "]]" + content + "[[/align]]" : content) + "\n\n";
      }
      case "A": {
        const url = node.getAttribute("href") || "";
        return validLink(url) ? "[" + content + "](<" + url + ">)" : content;
      }
      case "UL":
      case "OL":
        return "\n\n" + Array.from(node.children, function (item, index) {
          const prefix = node.nodeName === "OL" ? (index + 1) + ". " : "- ";
          return prefix + richTextToMarkdown(item).trim().replaceAll("\n", "\n   ");
        }).join("\n") + "\n\n";
      case "CODE":
        return "`" + node.textContent.replaceAll("`", "'") + "`";
      case "TABLE": {
        const rows = Array.from(node.rows, row => "| " + Array.from(row.cells, cell => richTextToMarkdown(cell).trim().replaceAll("|", "\\|")).join(" | ") + " |");
        return "\n\n" + rows[0] + "\n" + rows[0].replace(/[^|]/g, "-") + "\n" + rows.slice(1).join("\n") + "\n\n";
      }
      case "TH":
      case "TD": return content;
      case "SPAN": {
        if (!content) return "";
        const color = node.style.color;
        const hex = color.match(/^#[0-9a-f]{6}$/i) ? color : color.startsWith("rgb(")
          ? "#" + color.match(/[0-9]+/g).slice(0, 3).map(value => Number(value).toString(16).padStart(2, "0")).join("") : "";
        const background = node.style.backgroundColor;
        const bg = background.match(/^#[0-9a-f]{6}$/i) ? background : background.startsWith("rgb(")
          ? "#" + background.match(/[0-9]+/g).slice(0, 3).map(value => Number(value).toString(16).padStart(2, "0")).join("") : "";
        const size = /^(12|14|16|18|20|24|28|32)px$/.test(node.style.fontSize) ? node.style.fontSize : "";
        let result = content;
        if (hex) result = "[[color=" + hex + "]]" + result + "[[/color]]";
        if (bg) result = "[[background=" + bg + "]]" + result + "[[/background]]";
        if (size) result = "[[size=" + size + "]]" + result + "[[/size]]";
        return result;
      }
      case "BLOCKQUOTE":
        return "\n\n" + content.trim().split("\n").map(line => "> " + line).join("\n") + "\n\n";
      default:
        return content;
    }
  }

  function validLink(url) {
    return /^(https?:\/\/|mailto:|#)\S+$/i.test(url) && !/[<>]/.test(url);
  }

  function readContent(input) {
    if (!input.isContentEditable) return input.value;
    if (input.innerHTML === input.dataset.initialHtml) return input.dataset.originalText;
    return Array.from(input.childNodes, richTextToMarkdown).join("").replace(/\n{3,}/g, "\n\n").trim();
  }

  function runEditCommand(input, command, value, range = null) {
    const selection = window.getSelection();
    const previous = selection.rangeCount ? selection.getRangeAt(0) : null;
    input.focus();
    if (range && input.contains(range.commonAncestorContainer)) {
      selection.removeAllRanges();
      selection.addRange(range);
    } else if (previous && input.contains(previous.commonAncestorContainer)) {
      selection.removeAllRanges();
      selection.addRange(previous);
    } else {
      selection.collapse(input, input.childNodes.length);
    }
    // Editing commands preserve native undo and selection in rich text fields.
    document.execCommand(command, false, value);
    markDirty();
  }

  function applyInlineStyle(input, range, property, value) {
    if (!range || range.collapsed || !input.contains(range.commonAncestorContainer)) return;
    const span = document.createElement("span"); span.style[property] = value;
    try { range.surroundContents(span); }
    catch { span.append(range.extractContents()); range.insertNode(span); }
    const selection = window.getSelection(), selected = document.createRange();
    selected.selectNodeContents(span); selection.removeAllRanges(); selection.addRange(selected);
    input.focus(); markDirty();
  }

  function addTextTools(block, input) {
    const strip = element("div", "note-formatting");
    strip.setAttribute("role", "group");
    strip.setAttribute("aria-label", tr("Mise en forme"));
    const tools = [
      [tr("Gras"), "B", "bold"],
      [tr("Italique"), "I", "italic"],
      [tr("Liste"), "•", "insertUnorderedList"]
    ];
    for (const [label, icon, command] of tools) {
      const button = control(label, icon, "format");
      button.addEventListener("pointerdown", event => event.preventDefault());
      button.addEventListener("click", () => runEditCommand(input, command, null));
      strip.append(button);
    }
    const center = control("Centrer le texte", "≡", "center");
    center.addEventListener("pointerdown", event => event.preventDefault());
    center.addEventListener("click", () => runEditCommand(input, "justifyCenter", null));
    strip.append(center);
    const size = element("select", "note-font-size");
    size.setAttribute("aria-label", "Taille de police");
    for (const px of [12, 14, 16, 18, 20, 24, 28, 32]) { const option = element("option", "", px + " px"); option.value = px + "px"; size.append(option); }
    size.value = "16px";
    function updateSizeControl() {
      const selection = window.getSelection();
      if (!selection.rangeCount || !input.contains(selection.anchorNode)) return;
      const anchor = selection.anchorNode.nodeType === Node.ELEMENT_NODE ? selection.anchorNode : selection.anchorNode.parentElement;
      const computed = anchor ? window.getComputedStyle(anchor).fontSize : "";
      if (Array.from(size.options).some(option => option.value === computed)) size.value = computed;
    }
    const formattingLifecycle = new AbortController();
    document.addEventListener("selectionchange", updateSizeControl, { signal: formattingLifecycle.signal });
    block.addEventListener("note-editor-dispose", () => formattingLifecycle.abort(), { once: true });
    let sizeRange = null;
    size.addEventListener("pointerdown", () => { const selection = window.getSelection(); sizeRange = selection.rangeCount ? selection.getRangeAt(0).cloneRange() : null; });
    size.addEventListener("change", () => {
      if (!sizeRange || sizeRange.collapsed || !input.contains(sizeRange.commonAncestorContainer)) return;
      applyInlineStyle(input, sizeRange, "fontSize", size.value);
      sizeRange = null;
    });
    strip.append(size);

    const palette = element("div", "note-color-palette");
    palette.setAttribute("role", "group");
    palette.setAttribute("aria-label", tr("Palette de couleurs"));
    const colors = ["#222222", "#666666", "#d32f2f", "#ef6c00", "#fbc02d", "#2e7d32", "#1565c0", "#7b1fa2"];
    for (const color of colors) {
      const swatch = control("", "", "color");
      swatch.style.setProperty("--note-color", color);
      swatch.setAttribute("aria-label", color);
      swatch.title = color;
      swatch.addEventListener("pointerdown", event => event.preventDefault());
      swatch.addEventListener("click", function () {
        const selection = window.getSelection();
        if (!selection.rangeCount || selection.isCollapsed || !input.contains(selection.anchorNode)) return;
        applyInlineStyle(input, selection.getRangeAt(0), "color", color);
      });
      palette.append(swatch);
    }
    strip.append(palette);
    const backgrounds = element("div", "note-color-palette");
    backgrounds.setAttribute("role", "group"); backgrounds.setAttribute("aria-label", "Couleur de fond du texte");
    for (const color of ["#fff176", "#ffcc80", "#a5d6a7", "#90caf9", "#ce93d8", "#eeeeee"]) {
      const swatch = control("", "", "background-color"); swatch.style.setProperty("--note-color", color);
      swatch.setAttribute("aria-label", color); swatch.title = color;
      swatch.addEventListener("pointerdown", event => event.preventDefault());
      swatch.addEventListener("click", () => {
        const selection = window.getSelection(); if (!selection.rangeCount || selection.isCollapsed || !input.contains(selection.anchorNode)) return;
        applyInlineStyle(input, selection.getRangeAt(0), "backgroundColor", color);
      });
      backgrounds.append(swatch);
    }
    strip.append(backgrounds);


    const link = control(tr("Lien"), "↗", "link");
    const linkField = element("div", "note-link-field");
    const url = element("input");
    const confirm = control(tr("Insérer le lien"), "", "confirm-link");
    let range = null;
    url.type = "text";
    url.inputMode = "url";
    url.placeholder = "https://…";
    url.setAttribute("aria-label", tr("Adresse du lien"));
    linkField.hidden = true;
    linkField.id = block.id + "-link";
    link.setAttribute("aria-controls", linkField.id);
    link.setAttribute("aria-expanded", "false");
    link.addEventListener("pointerdown", event => event.preventDefault());
    link.addEventListener("click", function () {
      const selection = window.getSelection();
      range = selection.rangeCount ? selection.getRangeAt(0).cloneRange() : null;
      linkField.hidden = !linkField.hidden;
      link.setAttribute("aria-expanded", String(!linkField.hidden));
      if (!linkField.hidden) url.focus();
    });
    function insertLink() {
      const address = url.value.trim();
      if (!validLink(address)) {
        status(tr("Saisis une adresse de lien valide."), "erreur");
        return;
      }
      if (!range || range.collapsed || !input.contains(range.commonAncestorContainer)) {
        const anchor = element("a", "", address);
        anchor.href = address;
        runEditCommand(input, "insertHTML", anchor.outerHTML, range);
      } else {
        runEditCommand(input, "createLink", address, range);
      }
      url.value = "";
      linkField.hidden = true;
      link.setAttribute("aria-expanded", "false");
    }
    confirm.addEventListener("click", insertLink);
    url.addEventListener("keydown", function (event) {
      if (event.key === "Enter") {
        event.preventDefault();
        insertLink();
      }
    });
    linkField.append(url, confirm);
    strip.append(link);
    block.insertBefore(strip, input);
    block.insertBefore(linkField, input);
  }

  function addRichText(block, data, label) {
    const input = element("div", "note-rich-input");
    input.dataset.field = "text";
    input.dataset.placeholder = label;
    input.dataset.originalText = data.text || "";
    input.contentEditable = "true";
    input.setAttribute("role", "textbox");
    input.setAttribute("aria-label", label);
    input.setAttribute("aria-multiline", "true");
    // Previously saved text has already passed through the server Markdown renderer.
    input.innerHTML = data.html || "";
    input.dataset.initialHtml = input.innerHTML;
    input.addEventListener("paste", function (event) {
      event.preventDefault();
      const plain = event.clipboardData?.getData("text/plain") || "";
      runEditCommand(input, "insertText", plain.slice(0, 20_000));
    });
    input.addEventListener("drop", event => event.preventDefault());
    input.addEventListener("click", function (event) {
      if (event.target.closest("a")) event.preventDefault();
    });
    block.append(input);
    addTextTools(block, input);
    return input;
  }

  function updateBlockWidth(block, button, width) {
    block.classList.toggle("note-half", width === "half");
    button.textContent = tr(width === "half" ? "Demi-largeur" : "Pleine largeur");
    button.setAttribute("aria-label", tr("Changer la largeur"));
    button.setAttribute("aria-pressed", String(width === "half"));
  }

  function setImage(block, source) {
    const image = block.querySelector("img");
    image.src = source;
  }

  function attachCodeHighlight(input, language) {
    const backdrop = element("pre", "syntax-code note-code-overlay");
    backdrop.setAttribute("aria-hidden", "true");
    const frame = element("span", "note-code-input");
    input.before(frame);
    frame.append(backdrop, input);
    input.wrap = "off";
    let request = 0;
    let timer;
    function syncScroll() {
      backdrop.scrollTop = input.scrollTop;
      backdrop.scrollLeft = input.scrollLeft;
    }
    async function refresh() {
      const current = ++request;
      const source = input.value;
      backdrop.textContent = source + "\n";
      syncScroll();
      clearTimeout(timer);
      if (!source || !language.value.trim()) return;
      timer = setTimeout(async function () {
        const response = await api(form.dataset.highlightUrl, {
          method: "POST",
          json: { text: source, language: language.value.trim() }
        });
        if (current !== request || !input.isConnected || !response.ok) return;
        backdrop.innerHTML = response.data.html + "\n";
        syncScroll();
      }, 180);
    }
    input.addEventListener("scroll", syncScroll);
    input.addEventListener("input", refresh);
    language.addEventListener("input", refresh);
    refresh();
  }

  function addBlock(data, focus = false) {
    if (container.children.length >= 80) {
      status(tr("Ajoute entre 1 et 80 blocs."), "erreur");
      return null;
    }
    const kind = data.type;
    const block = element("section", "note-edit-block");
    block.dataset.kind = kind;
    block.id = "note-block-" + (++blockNumber);
    const header = element("div", "note-block-header");
    const title = element("strong", "note-block-heading", titles[kind]);
    title.id = block.id + "-title";
    block.setAttribute("aria-labelledby", title.id);
    const actions = element("div", "note-block-actions");
    const up = control(tr("Monter le bloc"), "↑", "up");
    const down = control(tr("Descendre le bloc"), "↓", "down");
    const width = control(tr("Changer la largeur"), "", "width");
    const remove = control(tr("Supprimer le bloc"), "×", "remove");
    actions.append(width, up, down, remove);
    header.append(title, actions);
    block.append(header);
    updateBlockWidth(block, width, data.width);
    width.addEventListener("click", function () {
      updateBlockWidth(block, width, block.classList.contains("note-half") ? "full" : "half");
      markDirty();
    });

    let input;
    if (kind === "image") {
      const image = element("img", "note-edit-image");
      image.alt = "";
      block.append(image);
      setImage(block, data.image);
      const replace = control(tr("Remplacer l’image"), "", "replace");
      replace.addEventListener("click", function () { openPicker(block); });
      actions.prepend(replace);
      input = field(block, "text", tr("Légende et description de l’image"), element("input"));
      input.maxLength = 300;
    } else if (kind === "heading") {
      input = field(block, "text", tr("Intertitre"), element("input"));
      input.maxLength = 200;
    } else {
      if (kind === "code") {
        const language = field(block, "language", tr("Langage de programmation"), element("input"));
        language.setAttribute("list", "note-languages");
        language.placeholder = "python, rust, javascript…";
        language.maxLength = 40;
        language.spellcheck = false;
        language.value = data.language || "";
        input = field(block, "text", tr("Code"), element("textarea"));
        input.rows = 6;
        input.maxLength = 20000;
        input.spellcheck = false;
        attachCodeHighlight(input, language);
      } else {
        input = addRichText(block, data, tr("Texte"));
      }
    }
    if (!input.isContentEditable) input.value = data.text || "";

    up.addEventListener("click", function () {
      const previous = block.previousElementSibling;
      if (!previous) return;
      previous.before(block);
      updateOrder();
      (up.disabled ? down : up).focus();
      markDirty();
    });
    down.addEventListener("click", function () {
      const next = block.nextElementSibling;
      if (!next) return;
      next.after(block);
      updateOrder();
      (down.disabled ? up : down).focus();
      markDirty();
    });
    remove.addEventListener("click", function () {
      if ((readContent(input).trim() || kind === "image") && !window.confirm(tr("Supprimer ce bloc ?"))) return;
      const neighbor = block.nextElementSibling || block.previousElementSibling;
      block.dispatchEvent(new Event("note-editor-dispose"));
      block.remove();
      updateOrder();
      (neighbor?.querySelector('[data-field="text"]') || editor.querySelector('[data-add="text"]')).focus();
      markDirty();
    });
    container.append(block);
    updateOrder();
    if (focus) input.focus();
    return block;
  }

  function loadLocalImage(file) {
    return new Promise(function (resolve, reject) {
      const reader = new FileReader();
      reader.addEventListener("error", reject);
      reader.addEventListener("load", function () {
        const image = new Image();
        image.addEventListener("error", reject);
        image.addEventListener("load", function () { resolve(image); });
        image.src = reader.result;
      });
      reader.readAsDataURL(file);
    });
  }

  imageInput.addEventListener("change", async function () {
    const file = imageInput.files[0];
    const target = imageTarget;
    if (!file || pending) return;
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type) || file.size > 20 * 1024 * 1024) {
      status(tr("Choisis une image PNG, JPEG ou WebP de moins de 20 Mo."), "erreur");
      return;
    }
    setPending(true);
    try {
      const image = await loadLocalImage(file);
      const scale = Math.min(1, 1600 / Math.max(image.naturalWidth, image.naturalHeight));
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
      canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
      canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
      const source = canvas.toDataURL("image/webp", 0.83);
      if (source.length > (2 * 1024 * 1024 * 4 / 3)) throw new Error("Image encoding exceeds the limit");
      if (target?.isConnected) {
        setImage(target, source);
      } else {
        addBlock({ type: "image", image: source }, true);
      }
      markDirty();
    } catch (error) {
      status(tr("Image invalide ou trop volumineuse."), "erreur");
    } finally {
      setPending(false);
    }
  });

  function documentData() {
    const blocks = Array.from(container.children, function (block) {
      const data = {
        type: block.dataset.kind,
        width: block.classList.contains("note-half") ? "half" : "full",
        text: readContent(block.querySelector('[data-field="text"]'))
      };
      if (data.type === "image") data.image = block.querySelector("img").getAttribute("src");
      if (data.type === "code") data.language = block.querySelector('[data-field="language"]').value.trim();
      return data;
    });
    return { version: 1, blocks: blocks };
  }

  function setPending(value) {
    pending = value;
    submit.disabled = value;
    toggle.disabled = value;
  }

  toggle.addEventListener("click", async function () {
    if (!preview.hidden) {
      preview.hidden = true;
      editor.hidden = false;
      toggle.textContent = tr("Aperçu");
      toggle.setAttribute("aria-pressed", "false");
      return;
    }
    setPending(true);
    const response = await api(form.dataset.previewUrl, { method: "POST", json: { document: documentData() } });
    setPending(false);
    if (!response.ok) {
      status(response.data.error || tr("Aperçu indisponible."), "erreur");
      return;
    }
    // The Jinja partial uses the same escaped renderers as the public reader.
    preview.innerHTML = response.data.html;
    editor.hidden = true;
    preview.hidden = false;
    toggle.textContent = tr("Revenir à l’édition");
    toggle.setAttribute("aria-pressed", "true");
    preview.focus();
    status("", "");
  });

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    if (pending) return;
    const chosen = course.lire();
    if (!chosen) {
      status(tr("Choisis une matière, une classe et une spécialité."), "erreur");
      return;
    }
    const data = {
      ...chosen,
      title: form.elements.title.value,
      desc: form.elements.desc.value,
      revision: initial.revision,
      document: documentData()
    };
    setPending(true);
    form.inert = true;
    const response = await api(form.dataset.saveUrl, { method: "POST", json: data });
    if (!response.ok) {
      setPending(false);
      form.inert = false;
      status(response.data.error || tr("Enregistrement impossible"), "erreur");
      return;
    }
    dirty = false;
    const id = initial.metadata.id || response.data.metadata.id;
    window.location.assign("/fiches/" + encodeURIComponent(id) + "/lire");
  });

  editor.querySelector(".note-toolbar").addEventListener("click", function (event) {
    const button = event.target.closest("[data-add]");
    if (!button || pending) return;
    if (button.dataset.add === "image") {
      openPicker();
    } else if (addBlock({ type: button.dataset.add }, true)) {
      markDirty();
    }
  });

  form.addEventListener("input", markDirty);
  form.addEventListener("change", markDirty);
  window.addEventListener("beforeunload", function (event) {
    if (!dirty) return;
    event.preventDefault();
    event.returnValue = "";
  });
  form.addEventListener("keydown", function (event) {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      if (!pending) form.requestSubmit();
    }
  });

  const existing = initial.document.blocks;
  for (const block of existing.length ? existing : [{ type: "text" }]) addBlock(block);
});
