"use strict";
(() => {
/* Build editable document blocks. Preview and saves use the same validated server format. */
window.NoteEditor = Object.freeze({ mount });

function mount(root, options) {
  const tr = options.translate || (message => message);
  const form = root.querySelector("#note-editor");
  const editor = root.querySelector("#note-work");
  const container = root.querySelector("#note-blocks");
  const preview = root.querySelector("#note-preview");
  const toggle = root.querySelector("#toggle-note-preview");
  const submit = form.querySelector("button[type=submit]");
  const imageInput = root.querySelector("#note-image-input");
  const titles = {
    heading: tr("Heading"), text: tr("Text"), callout: tr("Callout"), image: tr("Image"), code: tr("Code")
  };
  let blockNumber = 0;
  let dirty = false;
  let pending = false;
  let imageTarget = null;

  function status(message, type) {
    options.status(message, type);
  }

  function markDirty() {
    dirty = true;
    status("", "");
    options.onChange?.();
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
      status(tr("Add between 1 and 80 blocks."), "erreur");
      return;
    }
    const images = container.querySelectorAll('[data-kind="image"]');
    if (!block && images.length >= 12) {
      status(tr("Add at most 12 images."), "erreur");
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
        return "\n\n" + rows.slice(0, 1).join("\n") + "\n" + rows[0].replace(/[^|]/g, "-") + "\n" + rows.slice(1).join("\n") + "\n\n";
      }
      case "TH":
      case "TD":
        return content;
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
    const span = document.createElement("span");
    span.style[property] = value;
    try { range.surroundContents(span); }
    catch { span.append(range.extractContents()); range.insertNode(span); }
    const selection = window.getSelection();
    const selected = document.createRange();
    selected.selectNodeContents(span);
    selection.removeAllRanges();
    selection.addRange(selected);
    input.focus();
    markDirty();
  }

  function addTextTools(block, input) {
    const strip = element("div", "note-formatting");
    strip.setAttribute("role", "group");
    strip.setAttribute("aria-label", tr("Formatting"));
    const tools = [
      [tr("Bold"), "B", "bold"],
      [tr("Italic"), "I", "italic"],
      [tr("List"), "•", "insertUnorderedList"]
    ];
    for (const [label, icon, command] of tools) {
      const button = control(label, icon, "format");
      button.addEventListener("pointerdown", event => event.preventDefault());
      button.addEventListener("click", () => runEditCommand(input, command, null));
      strip.append(button);
    }

    const center = control(tr("Center text"), "≡", "center");
    center.addEventListener("pointerdown", event => event.preventDefault());
    center.addEventListener("click", () => runEditCommand(input, "justifyCenter", null));
    strip.append(center);
    const size = element("select", "note-font-size");
    size.setAttribute("aria-label", tr("Font size"));
    for (const px of [12, 14, 16, 18, 20, 24, 28, 32]) {
      const option = element("option", "", px + " px"); option.value = px + "px"; size.append(option);
    }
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
    size.addEventListener("pointerdown", () => {
      const selection = window.getSelection(); sizeRange = selection.rangeCount ? selection.getRangeAt(0).cloneRange() : null;
    });
    size.addEventListener("change", () => {
      if (!sizeRange || sizeRange.collapsed || !input.contains(sizeRange.commonAncestorContainer)) return;
      applyInlineStyle(input, sizeRange, "fontSize", size.value);
      sizeRange = null;
    });
    strip.append(size);

    const palette = element("div", "note-color-palette");
    palette.setAttribute("role", "group");
    palette.setAttribute("aria-label", tr("Text color"));
    const colors = ["#222222", "#666666", "#d32f2f", "#ef6c00", "#fbc02d", "#2e7d32", "#1565c0", "#7b1fa2"];
    for (const color of colors) {
      const swatch = control("", "", "color");
      swatch.style.setProperty("--note-color", color);
      swatch.setAttribute("aria-label", color);
      swatch.title = color;
      swatch.addEventListener("pointerdown", event => event.preventDefault());
      swatch.addEventListener("click", () => {
        const selection = window.getSelection();
        if (!selection.rangeCount || selection.isCollapsed || !input.contains(selection.anchorNode)) return;
        applyInlineStyle(input, selection.getRangeAt(0), "color", color);
      });
      palette.append(swatch);
    }
    strip.append(palette);

    const backgrounds = element("div", "note-color-palette");
    backgrounds.setAttribute("role", "group");
    backgrounds.setAttribute("aria-label", tr("Text background"));
    for (const color of ["#fff176", "#ffcc80", "#a5d6a7", "#90caf9", "#ce93d8", "#eeeeee"]) {
      const swatch = control("", "", "background-color");
      swatch.style.setProperty("--note-color", color); swatch.setAttribute("aria-label", color); swatch.title = color;
      swatch.addEventListener("pointerdown", event => event.preventDefault());
      swatch.addEventListener("click", () => {
        const selection = window.getSelection();
        if (!selection.rangeCount || selection.isCollapsed || !input.contains(selection.anchorNode)) return;
        applyInlineStyle(input, selection.getRangeAt(0), "backgroundColor", color);
      });
      backgrounds.append(swatch);
    }
    strip.append(backgrounds);


    const link = control(tr("Link"), "↗", "link");
    const linkField = element("div", "note-link-field");
    const url = element("input");
    const confirm = control(tr("Insert link"), "", "confirm-link");
    let range = null;
    url.type = "text";
    url.inputMode = "url";
    url.placeholder = "https://…";
    url.setAttribute("aria-label", tr("Link address"));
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
        status(tr("Enter a valid link address."), "erreur");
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
    button.textContent = tr(width === "half" ? "Half width" : "Full width");
    button.setAttribute("aria-label", tr("Change width"));
    button.setAttribute("aria-pressed", String(width === "half"));
  }

  function setImage(block, source) {
    const image = block.querySelector("img");
    image.src = source;
  }

  function addBlock(data, focus = false) {
    if (container.children.length >= 80) {
      status(tr("Add between 1 and 80 blocks."), "erreur");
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
    const up = control(tr("Move block up"), "↑", "up");
    const down = control(tr("Move block down"), "↓", "down");
    const width = control(tr("Change width"), "", "width");
    const remove = control(tr("Delete block"), "×", "remove");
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
      const replace = control(tr("Replace image"), "", "replace");
      replace.addEventListener("click", function () { openPicker(block); });
      actions.prepend(replace);
      input = field(block, "text", tr("Image caption and description"), element("input"));
      input.maxLength = 300;
    } else if (kind === "heading") {
      input = field(block, "text", tr("Heading"), element("input"));
      input.maxLength = 200;
    } else {
      if (kind === "code") {
        const language = field(block, "language", tr("Programming language"), element("input"));
        language.setAttribute("list", "note-languages");
        language.placeholder = "python, rust, javascript…";
        language.maxLength = 40;
        language.spellcheck = false;
        language.value = data.language || "";
        input = field(block, "text", tr("Code"), element("textarea"));
        input.rows = 6;
        input.maxLength = 20000;
        input.spellcheck = false;
      } else {
        input = addRichText(block, data, tr("Text"));
      }
    }
    if (!input.isContentEditable) input.value = data.text || "";
    if (kind === "code" && options.highlight) {
      attachHighlight(input, block.querySelector('[data-field="language"]'));
    }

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
      if ((readContent(input).trim() || kind === "image") && !window.confirm(tr("Delete this block?"))) return;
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
      status(tr("Select a PNG, JPEG or WebP image under 20 MiB."), "erreur");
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
      status(tr("The image is invalid or too large."), "erreur");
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

  function showEditor() {
    preview.hidden = true;
    editor.hidden = false;
    toggle.textContent = tr("Preview");
    toggle.setAttribute("aria-pressed", "false");
  }

  async function showPreview() {
    if (pending) return false;
    setPending(true);
    try {
      preview.innerHTML = await options.preview(documentData());
      editor.hidden = true;
      preview.hidden = false;
      toggle.textContent = tr("Back to editing");
      toggle.setAttribute("aria-pressed", "true");
      preview.focus();
      status("", "");
      return true;
    } catch (error) {
      status(error.message || tr("Preview unavailable."), "erreur");
      return false;
    } finally {
      setPending(false);
    }
  }

  toggle.addEventListener("click", () => preview.hidden ? showPreview() : showEditor());

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    if (pending) return;
    setPending(true);
    form.inert = true;
    try {
      if (await options.save(documentData(), form)) dirty = false;
    } catch (error) {
      status(error.message || tr("Unable to save"), "erreur");
    } finally {
      form.inert = false;
      setPending(false);
    }
  });

  function attachHighlight(input, language) {
    const backdrop = element("pre", "syntax-code note-code-overlay");
    backdrop.setAttribute("aria-hidden", "true");
    const frame = element("span", "note-code-input");
    input.before(frame);
    frame.append(backdrop, input);
    input.wrap = "off";

    let request = 0;
    let timer;
    function scroll() {
      backdrop.scrollTop = input.scrollTop;
      backdrop.scrollLeft = input.scrollLeft;
    }
    function refresh() {
      const current = ++request;
      const source = input.value;
      backdrop.textContent = source + "\n";
      scroll();
      clearTimeout(timer);
      if (!source || !language.value.trim()) return;
      timer = setTimeout(async () => {
        try {
          const html = await options.highlight(source, language.value.trim());
          if (current !== request || !input.isConnected) return;
          backdrop.innerHTML = html + "\n";
          scroll();
        } catch {
          // The plain text backdrop remains visible if highlighting is unavailable.
        }
      }, 180);
    }
    input.addEventListener("scroll", scroll);
    input.addEventListener("input", refresh);
    language.addEventListener("input", refresh);
    refresh();
  }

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
  if (options.warnOnUnload !== false) window.addEventListener("beforeunload", function (event) {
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

  function load(document) {
    container.querySelectorAll(".note-edit-block").forEach(block => block.dispatchEvent(new Event("note-editor-dispose")));
    container.replaceChildren();
    showEditor();
    dirty = false;
    const blocks = document.blocks;
    for (const block of blocks.length ? blocks : [{ type: "text" }]) addBlock(block);
    status("", "");
  }

  load(options.document || { version: 1, blocks: [] });
  return { load, document: documentData, showPreview, isDirty: () => dirty };
}
})();
