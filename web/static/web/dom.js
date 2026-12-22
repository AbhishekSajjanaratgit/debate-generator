// Small helpers for building the page. Text is always added as text, never as HTML.

export function h(tag, props = {}, ...children) {
  const element = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (name.startsWith("on")) element.addEventListener(name.slice(2), value);
    else if (name.startsWith("--")) element.style.setProperty(name, value);
    else element.setAttribute(name, value === true ? "" : value);
  }
  element.append(...children.flat().filter((child) => child !== null && child !== undefined && child !== false));
  return element;
}

// A pill that slides between radio choices. `choices` is a list of [value, label].
export function glider({ name, legend, choices, value, className = "", onchange }) {
  const track = h("div", { class: `glider ${className}`, "--count": choices.length });
  const place = (chosen) => {
    track.dataset.value = chosen;
    track.style.setProperty("--at", choices.findIndex(([option]) => option === chosen));
    onchange(chosen);
  };
  for (const [option, label] of choices) {
    const input = h("input", { type: "radio", name, value: option, checked: option === value });
    input.addEventListener("change", () => place(option));
    track.append(h("label", {}, input, label));
  }
  place(value);
  return h("fieldset", {}, h("legend", {}, legend), track);
}

export async function whileBusy(button, label, work) {
  const original = button.textContent;
  button.disabled = true;
  button.textContent = label;
  try {
    return await work();
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
}

export function askToDelete(title) {
  return new Promise((resolve) => {
    const dialog = h(
      "dialog",
      { "aria-labelledby": "ask" },
      h("h2", { id: "ask" }, "Delete this debate?"),
      h("p", {}, `“${title}” and its fact-check will be removed. This can't be undone.`),
      h(
        "div",
        { class: "row" },
        h("button", { class: "plain", type: "button", onclick: () => dialog.close("") }, "Keep it"),
        h("button", { class: "danger", type: "button", onclick: () => dialog.close("yes") }, "Delete"),
      ),
    );
    dialog.addEventListener("close", () => {
      dialog.remove();
      resolve(dialog.returnValue === "yes");
    });
    document.body.append(dialog);
    dialog.showModal();
  });
}

const dates = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short", year: "numeric" });
export const day = (iso) => dates.format(new Date(iso));
