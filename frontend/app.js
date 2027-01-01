let items = [];
let demo = location.protocol === "file:";
const message = document.querySelector("#message");
const feedback = document.querySelector("#feedback");
const add = document.querySelector("#add");
const cancel = document.querySelector("#cancel");
const list = document.querySelector("#items");
const dialog = document.querySelector("dialog");
const form = dialog.querySelector("form");
const fields = form.elements;
const picker = document.querySelector("#picker");
const fileInput = picker.querySelector("input");
const gallery = document.querySelector("#photos");
const euros = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 2 });
let editing;
let previews = [];

function thumbnail(url) {
  const img = new Image();
  img.src = url;
  img.alt = "";
  return img;
}

function render() {
  list.replaceChildren();
  message.textContent = demo ? "Demo · Änderungen bleiben bis zum Neuladen."
    : items.length ? "" : "Noch keine Artikel. Mit + fügst du Fotos hinzu.";
  for (const item of items) {
    const li = document.createElement("li");
    const button = document.createElement("button");
    button.className = "row";
    const text = document.createElement("span");
    const title = document.createElement("strong");
    title.textContent = item.title || item.notes || "Neuer Artikel";
    const status = document.createElement("small");
    status.textContent = item.price_cents == null
      ? "Entwurf" : `Entwurf · ${euros.format(item.price_cents / 100)} €`;
    if (item.question && !item.notes) {
      status.textContent = "Rückfrage offen";
      status.className = "pending";
    }
    text.append(title, status);
    button.append(thumbnail(item.photos[0]), text);
    button.onclick = () => edit(item);
    li.append(button);
    list.append(li);
  }
}

function edit(item) {
  editing = item;
  form.reset();
  document.querySelector("#question").textContent = item?.question || "Notizen";
  fileInput.setCustomValidity("");
  fileInput.disabled = picker.hidden = Boolean(item);
  fileInput.required = !item;
  document.querySelector("#heading").textContent = item ? "Artikel bearbeiten" : "Neuer Artikel";
  feedback.hidden = true;
  document.querySelector("#title-field").hidden = !item;
  document.querySelector("#price-field").hidden = !item;
  fields.title.value = item?.title || "";
  fields.notes.value = item?.notes || "";
  fields.price.value = item?.price_cents == null ? "" : item.price_cents / 100;
  gallery.replaceChildren(...(item?.photos || []).map(thumbnail));
  dialog.showModal();
  dialog.scrollTop = 0;
}

function discardPreviews() {
  previews.forEach(url => URL.revokeObjectURL(url));
  previews = [];
}

fileInput.onchange = () => {
  discardPreviews();
  gallery.replaceChildren();
  const files = Array.from(fileInput.files);
  const invalid = files.length > 5 || files.some(file => !file.type.startsWith("image/"));
  fileInput.setCustomValidity(invalid ? "Bitte wähle bis zu fünf Bilder aus." : "");
  if (!fileInput.reportValidity()) return;
  previews = files.map(file => URL.createObjectURL(file));
  gallery.append(...previews.map(thumbnail));
};

async function save() {
  const notes = fields.notes.value.trim();
  let response;
  if (editing) {
    const changes = {
      title: fields.title.value.trim(),
      notes,
      price_cents: fields.price.value ? Math.round(fields.price.valueAsNumber * 100) : null,
    };
    if (demo) return { ...editing, ...changes };
    response = await fetch(`/api/articles/${editing.id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(changes),
    });
  } else {
    if (demo) {
      const photos = previews;
      previews = [];
      return { notes, photos };
    }
    const body = new FormData();
    for (const photo of fileInput.files) body.append("photos", photo);
    body.append("notes", notes);
    response = await fetch("/api/articles", { method: "POST", body });
  }
  if (response.status === 401) {
    location.replace("/login");
    return null;
  }
  const result = await response.json();
  if (!response.ok) {
    feedback.textContent = typeof result.detail === "string"
      ? result.detail : "Bitte prüfe deine Fotos und Eingaben.";
    return null;
  }
  return result;
}

const submit = form.querySelector("[type=submit]");
dialog.oncancel = event => {
  if (submit.disabled) event.preventDefault();
};
form.onsubmit = async event => {
  event.preventDefault();
  if (submit.disabled) return;
  submit.textContent = "Wird gespeichert …";
  for (const field of fields) field.disabled = true;
  feedback.hidden = true;
  try {
    const saved = await save();
    if (!saved) {
      feedback.hidden = false;
      return;
    }
    if (editing) Object.assign(editing, saved);
    else items.unshift(saved);
    dialog.close();
    render();
  } catch {
    feedback.textContent = "Speichern nicht bestätigt. Bitte prüfe die Verbindung.";
    feedback.hidden = false;
  } finally {
    for (const field of fields) field.disabled = false;
    fileInput.disabled = Boolean(editing);
    submit.textContent = "Speichern";
  }
};

add.onclick = () => edit();
cancel.onclick = () => dialog.close();
dialog.onclose = discardPreviews;

async function start() {
  if (!demo) {
    const response = await fetch("/api/articles", { cache: "no-store" });
    if (response.status === 401) return location.replace("/login");
    if (response.status === 404) demo = true;
    else if (!response.ok) throw new Error("Cannot load articles");
    else {
      items = await response.json();
      const user = await (await fetch("/api/me")).json();
      const account = document.querySelector("#account");
      account.querySelector("span").textContent = user.username;
      account.hidden = false;
    }
  }
  if (demo) {
    items = [
      { title: "Schreibtisch", question: "Wie groß ist die Tischplatte?", photos: ["desk.svg"] },
      { title: "Winterjacke", photos: ["jacket.svg"], price_cents: 3500 },
      { title: "Stehlampe", photos: ["lamp.svg"], price_cents: 4500 },
      { title: "Sofortbildkamera", photos: ["camera.svg"], price_cents: 6000 },
    ];
  }
  render();
  add.disabled = false;
}

start().catch(() => {
  message.textContent = "Artikel konnten nicht geladen werden. Bitte lade die Seite neu.";
});

window.addEventListener("pageshow", event => {
  if (event.persisted && !demo) location.reload();
});
