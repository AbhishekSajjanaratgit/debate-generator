// Shows one debate: its progress, verdict, transcript and fact-check.

import { get, remove } from "./api.js";
import { askToDelete, h, whileBusy } from "./dom.js";

const POLL_MS = 3000;
const QUEUE_WARNING_MS = 20000;
const RUNNING = ["QUEUED", "GENERATING", "FACT_CHECKING", "REVISING", "EVALUATING"];
const LABELS = {
  VERIFIED: "Verified",
  CONTRADICTED: "Contradicted",
  DISPUTED: "Disputed",
  UNVERIFIED: "Unverified",
  OPINION: "Opinion",
};
const STANCES = { SUPPORTS: "Supports it", CONTRADICTS: "Contradicts it", NEUTRAL: "Doesn't settle it" };

export const isRunning = (debate) => RUNNING.includes(debate.status);

export async function debatePage({ id, show, isCurrent, retry }) {
  let last = "";
  let first = true;
  while (isCurrent()) {
    let debate;
    try {
      debate = await get(`/debates/${id}/`);
    } catch (error) {
      if (first || error.status === 404 || error.status === 401) throw error;
      await pause(); // A brief interruption. The page keeps what it already shows.
      continue;
    }
    const slow = debate.status === "QUEUED" && Date.now() - new Date(debate.created_at) > QUEUE_WARNING_MS;
    const state = JSON.stringify([debate, slow]);
    if (state !== last) {
      const claims = isRunning(debate) ? [] : await get(`/debates/${id}/claims/`);
      if (!isCurrent()) return;
      show(view(debate, claims, slow, retry), first);
      last = state;
      first = false;
    }
    if (!isRunning(debate)) return;
    await pause();
  }
}

const pause = () => new Promise((resolve) => setTimeout(resolve, POLL_MS));

function view(debate, claims, slow, retry) {
  document.body.dataset.lean = debate.actual_winner || debate.preferred_winner;
  return h(
    "article",
    { class: "debate" },
    h("div", { class: "head" }, h("h1", { tabindex: "-1" }, debate.topic.title)),
    isRunning(debate) ? progress(debate, slow) : outcome(debate, claims, retry),
    transcript(debate, claims),
    h("div", { class: "row" }, deleteButton(debate)),
  );
}

function progress(debate, slow) {
  const last =
    debate.preferred_winner === "AI_DECIDES"
      ? ["EVALUATING", "Judging the winner"]
      : ["REVISING", "Correcting false claims"];
  const stages = [["QUEUED", "In the queue"], ["GENERATING", "Writing"], ["FACT_CHECKING", "Checking facts"], last];
  const now = stages.findIndex(([status]) => status === debate.status);
  return h(
    "section",
    { class: "glass flight", role: "status" },
    h("h2", {}, `${stages[now][1]}…`),
    h(
      "div",
      { class: "path", "aria-hidden": "true" },
      h("span", { "--at": now / (stages.length - 1) }, h("img", { src: gliderImage(), alt: "", width: 44, height: 44 })),
    ),
    h(
      "ol",
      { class: "stages" },
      stages.map(([, label], index) => h("li", { "aria-current": index === now ? "step" : null }, label)),
    ),
    slow
      ? h("p", { class: "notice" }, "Still in the queue. Check that the debate worker is running: python manage.py run_debate_worker")
      : h("p", { class: "soft" }, "This can take a few minutes. You can leave this page and find it under Your debates."),
  );
}

const gliderImage = () => document.querySelector(".brand img").src;

function outcome(debate, claims, retry) {
  if (debate.status === "FAILED") {
    return h(
      "section",
      { class: "glass stack" },
      h("h2", {}, "There is no winner"),
      h("p", {}, debate.error_message),
      h("div", { class: "row" }, h("button", { class: "primary", type: "button", onclick: () => retry(debate) }, "Change it and try again")),
    );
  }
  const chosen = debate.preferred_winner !== "AI_DECIDES";
  return h(
    "section",
    { class: "glass stack" },
    h(
      "div",
      { class: "verdict", "data-side": debate.actual_winner },
      h("strong", {}, `${debate.actual_winner} wins`),
      h("p", {}, debate.winner_reason),
      h("p", { class: "soft" }, chosen ? "You chose this side to win." : "The AI judged this debate."),
    ),
    factCheck(debate, claims),
  );
}

function factCheck(debate, claims) {
  if (debate.fact_check_status === "FAILED") {
    return h("p", { class: "notice" }, "The claims in this debate could not be checked, because the source search was unavailable.");
  }
  if (!claims.length) return h("p", { class: "soft" }, "The fact-check found no claims to list.");
  const counts = Object.keys(LABELS)
    .map((name) => [name, claims.filter((claim) => claim.classification === name).length])
    .filter(([, count]) => count);
  return h(
    "ul",
    { class: "tally", "aria-label": "Fact-check results" },
    counts.map(([name, count]) => h("li", { class: name }, h("b", {}, String(count)), LABELS[name])),
  );
}

function transcript(debate, claims) {
  const statements = debate.participants.flatMap((person) => [
    ...(person.opening_statement ? [{ ...person.opening_statement, kind: "Opening" }] : []),
    ...person.arguments.map((item) => ({ ...item, kind: `Argument ${item.round}` })),
    ...person.rebuttals.map((item) => ({ ...item, kind: `Rebuttal ${item.round}` })),
    ...(person.closing_statement ? [{ ...person.closing_statement, kind: "Closing" }] : []),
  ].map((item) => ({ ...item, side: person.side })));
  if (!statements.length || debate.status === "FAILED") return null;
  statements.sort((a, b) => a.sequence - b.sequence);
  // The same turn of both sides shares a row on wide screens.
  const rows = [...new Set(statements.map((item) => item.kind))];
  return h(
    "section",
    { class: "talk", "aria-label": "Debate" },
    statements.map((item) =>
      h(
        "article",
        { class: "statement", "data-side": item.side, "--row": rows.indexOf(item.kind) + 1 },
        h("header", {}, h("span", { class: "side" }, item.side), h("span", { class: "soft" }, item.kind)),
        h("p", {}, item.content),
        item.supporting_evidence && h("p", { class: "soft" }, item.supporting_evidence),
        item.revised && h("p", { class: "revised" }, "Corrected after the fact-check"),
        claimList(claims.filter((claim) => claim.statement_id === item.id)),
      ),
    ),
  );
}

function claimList(claims) {
  if (!claims.length) return null;
  return h("div", { class: "claims" }, claims.map(claimDetails));
}

function claimDetails(claim) {
  const box = h("div", {}, h("p", {}, claim.explanation));
  const details = h(
    "details",
    {},
    h("summary", {}, h("span", { class: `mark ${claim.classification}` }, LABELS[claim.classification]), ` ${claim.claim_text}`),
    box,
  );
  if (claim.source_count) {
    details.addEventListener("toggle", () => details.open && !box.dataset.loaded && loadSources(claim, box));
  }
  return details;
}

async function loadSources(claim, box) {
  box.dataset.loaded = "yes";
  const note = h("p", { class: "soft" }, "Loading sources…");
  box.append(note);
  try {
    const sources = await get(`/claims/${claim.id}/sources/`);
    note.replaceWith(h("ul", { class: "sources" }, sources.map(sourceItem)));
  } catch (error) {
    delete box.dataset.loaded; // Closing and opening the claim tries again.
    note.textContent = error.message;
  }
}

function sourceItem(source) {
  const safe = source.url.startsWith("https://");
  return h(
    "li",
    {},
    safe
      ? h("a", { href: source.url, target: "_blank", rel: "noopener noreferrer" }, source.title)
      : source.title,
    h("br"),
    h("span", { class: "soft" }, `${STANCES[source.stance]}, from ${source.publisher}`),
  );
}

function deleteButton(debate) {
  const error = h("p", { class: "error", role: "alert" });
  const button = h("button", { class: "danger", type: "button" }, "Delete debate");
  button.addEventListener("click", async () => {
    if (!(await askToDelete(debate.topic.title))) return;
    try {
      await whileBusy(button, "Deleting…", () => remove(`/debates/${debate.id}/`));
      location.hash = "#/debates";
    } catch (problem) {
      error.textContent = problem.message;
    }
  });
  return [button, error];
}
