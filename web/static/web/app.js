// Chooses which page to show, and holds the sign-in, new debate and history pages.

import { get, isSignedIn, post, register, signIn, signOut } from "./api.js";
import { debatePage, isRunning } from "./debate.js";
import { day, glider, h, whileBusy } from "./dom.js";

const main = document.getElementById("main");
const nav = document.getElementById("nav");
const MEANINGS = {
  FOR: "The side that supports the topic wins. Its false claims are corrected or removed.",
  AI_DECIDES: "Both sides argue equally well. The AI picks the winner after the fact-check.",
  AGAINST: "The side that opposes the topic wins. Its false claims are corrected or removed.",
};
const emptyDraft = () => ({ title: "", winner: "AI_DECIDES", rounds: "2", category: "TECHNOLOGY", ideas: [] });

let draft = emptyDraft();
let visit = 0;

// Routing

async function route() {
  const mine = ++visit;
  const isCurrent = () => mine === visit;
  const show = (content, focus = true) => {
    if (!isCurrent()) return;
    main.replaceChildren(content);
    if (focus) {
      window.scrollTo(0, 0);
      main.querySelector("h1")?.focus({ preventScroll: true });
    }
  };

  nav.hidden = !isSignedIn();
  if (!isSignedIn()) {
    document.body.dataset.lean = "AI_DECIDES";
    return show(welcomePage());
  }
  const [, page = "new", id] = location.hash.split("/");
  for (const link of nav.querySelectorAll("a")) {
    if (link.hash === `#/${page}` && !id) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  try {
    if (page === "debates" && /^\d+$/.test(id || "")) {
      await debatePage({ id, show, isCurrent, retry });
    } else if (page === "debates") {
      document.body.dataset.lean = "AI_DECIDES";
      show(await historyPage());
    } else {
      show(newDebatePage(await get("/topics/categories/")));
    }
  } catch (error) {
    if (error.status !== 401) show(problemPage(error));
  }
}

function problemPage(error) {
  const missing = error.status === 404;
  return h(
    "section",
    { class: "glass compose" },
    h("h1", { tabindex: "-1" }, missing ? "This debate isn't here" : "This page didn't load"),
    h("p", {}, missing ? "It may have been deleted, or it belongs to another account." : error.message),
    h(
      "div",
      { class: "row" },
      missing
        ? h("a", { class: "primary", href: "#/debates" }, "See your debates")
        : h("button", { class: "primary", type: "button", onclick: route }, "Try again"),
    ),
  );
}

// Signed out

function field(label, props, hint) {
  const error = h("span", { class: "error", id: `${props.id}-error` });
  const input = h("input", { ...props, name: props.id, "aria-describedby": `${props.id}-error` });
  const box = h("label", { class: "field" }, label, input, hint && h("small", {}, hint), error);
  return { box, input, error };
}

function welcomePage() {
  const card = h("section", { class: "glass" });
  const draw = (creating) => {
    const name = field("Name", { id: "name", autocomplete: "name", maxlength: 150 });
    const email = field("Email", { id: "email", type: "email", autocomplete: "email", required: true, maxlength: 254 });
    const password = field(
      "Password",
      { id: "password", type: "password", autocomplete: creating ? "new-password" : "current-password", required: true },
      creating && "At least 8 characters, and not a common password.",
    );
    const failure = h("p", { class: "error", role: "alert" });
    const action = creating ? "Create account" : "Sign in";
    const button = h("button", { class: "primary" }, action);
    const form = h("form", { class: "fields" }, creating && name.box, email.box, password.box, failure, h("div", {}, button));
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      for (const part of [name, email, password]) part.error.textContent = "";
      failure.textContent = "";
      try {
        await whileBusy(button, creating ? "Creating account…" : "Signing in…", () =>
          creating
            ? register(name.input.value, email.input.value, password.input.value)
            : signIn(email.input.value, password.input.value),
        );
        draft = emptyDraft();
        route();
      } catch (error) {
        const parts = { name, email, password };
        const known = Object.keys(error.details).filter((key) => parts[key]);
        for (const key of known) parts[key].error.textContent = [error.details[key]].flat().join(" ");
        if (known.length) parts[known[0]].input.focus();
        else failure.textContent = error.code === "no_active_account" ? "That email and password don't match an account." : error.message;
      }
    });
    const tab = (label, value) =>
      h("button", { type: "button", "aria-pressed": String(creating === value), onclick: () => draw(value) }, label);
    card.replaceChildren(h("div", { class: "tabs" }, tab("Sign in", false), tab("Create account", true)), form);
  };
  draw(false);
  return h(
    "div",
    { class: "welcome" },
    h(
      "div",
      {},
      h("h1", { tabindex: "-1" }, "debate_generator007"),
      h("p", { class: "lead" }, "Give it a topic. Two AI debaters argue FOR and AGAINST it, you choose who wins, and their main claims are checked against real sources."),
    ),
    card,
  );
}

// New debate

function retry(debate) {
  draft = { ...emptyDraft(), title: debate.topic.title, winner: debate.preferred_winner, rounds: String(debate.rounds) };
  location.hash = "#/new";
}

function newDebatePage(categories) {
  const title = h("textarea", { id: "topic", maxlength: 300, minlength: 10, required: true, rows: 2, placeholder: "Homework should be banned" });
  title.value = draft.title;
  const list = h("ul", { class: "suggestions" });
  const drawIdeas = () =>
    list.replaceChildren(
      ...draft.ideas.map((idea) =>
        h("li", {}, h("button", { type: "button", "aria-pressed": String(idea === draft.title), onclick: () => choose(idea) }, idea)),
      ),
    );
  const choose = (idea) => {
    title.value = draft.title = idea;
    drawIdeas();
    title.focus();
  };
  title.addEventListener("input", () => {
    draft.title = title.value;
    for (const button of list.querySelectorAll("button")) button.setAttribute("aria-pressed", String(button.textContent === draft.title));
  });
  drawIdeas();

  const ideaError = h("p", { class: "error", role: "alert" });
  const category = h("select", { "aria-label": "Category" }, categories.map(({ value, label }) => h("option", { value }, label)));
  category.value = draft.category;
  category.addEventListener("change", () => (draft.category = category.value));
  const suggest = h("button", { class: "plain", type: "button" }, "Suggest topics");
  suggest.addEventListener("click", async () => {
    ideaError.textContent = "";
    try {
      const topics = await whileBusy(suggest, "Thinking…", () => post("/topics/suggestions/", { category: category.value, count: 5 }));
      draft.ideas = topics.map((topic) => topic.title);
      drawIdeas();
    } catch (error) {
      ideaError.textContent = error.message;
    }
  });

  const meaning = h("p", { class: "meaning soft", "aria-live": "polite" });
  const winner = glider({
    name: "winner",
    legend: "Who should win?",
    className: "winner",
    choices: [["FOR", "FOR"], ["AI_DECIDES", "AI decides"], ["AGAINST", "AGAINST"]],
    value: draft.winner,
    onchange: (value) => {
      draft.winner = document.body.dataset.lean = value;
      meaning.textContent = MEANINGS[value];
    },
  });
  winner.append(meaning);
  const rounds = glider({
    name: "rounds",
    legend: "Rebuttals per side",
    className: "small",
    choices: [["1", "1"], ["2", "2"], ["3", "3"]],
    value: draft.rounds,
    onchange: (value) => (draft.rounds = value),
  });

  const failure = h("div", { class: "error", role: "alert" });
  const button = h("button", { class: "primary" }, "Generate debate");
  const form = h(
    "form",
    { class: "glass" },
    h(
      "div",
      { class: "topic" },
      h("label", { for: "topic" }, "Topic"),
      title,
      h("div", { class: "ideas" }, h("span", { class: "soft" }, "Need an idea?"), category, suggest),
      ideaError,
      list,
    ),
    winner,
    h("div", { class: "launch" }, rounds, button),
    failure,
  );
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    failure.replaceChildren();
    try {
      const debate = await whileBusy(button, "Starting…", async () => {
        const topic = await post("/topics/", { title: title.value.trim() });
        return post("/debates/", { topic_id: topic.id, preferred_winner: draft.winner, rounds: Number(draft.rounds) });
      });
      draft = emptyDraft();
      location.hash = `#/debates/${debate.id}`;
    } catch (error) {
      failure.replaceChildren(...(await explain(error)));
    }
  });
  return h("div", { class: "compose" }, h("h1", { tabindex: "-1" }, "What should they debate?"), form);
}

async function explain(error) {
  if (error.code === "debate_in_progress") {
    const active = await get("/debates/").then((page) => page.results.find(isRunning), () => null);
    return [error.message, active ? h("p", {}, h("a", { href: `#/debates/${active.id}` }, "Open the debate in progress")) : ""];
  }
  const details = Object.values(error.details).flat();
  return [details.length ? details.join(" ") : error.message];
}

// History

const RESULTS = { FAILED: "No winner", COMPLETED: "" };

function historyRow(debate) {
  const result = debate.status === "COMPLETED" ? `${debate.actual_winner} won` : RESULTS[debate.status] || "In progress";
  return h(
    "li",
    {},
    h(
      "a",
      { href: `#/debates/${debate.id}` },
      h("b", {}, debate.topic.title),
      h("span", { class: "side", "data-side": debate.actual_winner }, result),
      h("span", { class: "soft" }, day(debate.created_at)),
    ),
  );
}

async function historyPage() {
  const first = await get("/debates/");
  const heading = h("h1", { tabindex: "-1" }, "Your debates");
  if (!first.count) {
    return h(
      "div",
      { class: "compose" },
      heading,
      h(
        "section",
        { class: "glass stack" },
        h("p", {}, "You haven't generated a debate yet. Pick a topic and it will appear here."),
        h("div", {}, h("a", { class: "primary", href: "#/new" }, "Start your first debate")),
      ),
    );
  }
  const list = h("ul", { class: "glass history" }, first.results.map(historyRow));
  const error = h("p", { class: "error", role: "alert" });
  const more = h("button", { class: "plain", type: "button" }, "Show older debates");
  let page = 1;
  more.hidden = !first.next;
  more.addEventListener("click", async () => {
    error.textContent = "";
    try {
      const older = await whileBusy(more, "Loading…", () => get(`/debates/?page=${page + 1}`));
      page += 1;
      list.append(...older.results.map(historyRow));
      more.hidden = !older.next;
    } catch (problem) {
      error.textContent = problem.message;
    }
  });
  return h("div", { class: "stack" }, heading, list, h("div", { class: "row" }, more, error));
}

// Start

document.getElementById("signout").addEventListener("click", async (event) => {
  await whileBusy(event.currentTarget, "Signing out…", signOut);
  history.replaceState(null, "", "#/new");
  route();
});
document.querySelector(".skip").addEventListener("click", (event) => {
  event.preventDefault(); // The address after # belongs to the page routes.
  main.focus();
});
window.addEventListener("hashchange", route);
window.addEventListener("signedout", route);
window.addEventListener("storage", () => {
  // Signing in or out in another tab updates this one.
  if (nav.hidden === isSignedIn()) route();
});
route();
