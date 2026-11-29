// season2.js: five message tests from Season 2 (season2/analyse.py through docs/data.json).
// Value per household against silence, with the bootstrap range over households.

import { t, num, signed } from "./i18n.js";
import { $, esc } from "./panels.js";

let world;
export function initSeason2(w) { world = w; renderSeason2(); }

const pct = x => `${Math.round(x * 100)}%`;
const range = ci => (ci && ci[0] != null ? `${signed(ci[0], 0)} ~ ${signed(ci[1], 0)}` : "—");

function armTable(title, arms) {
  const head = ["arm", "n", "value", "range", "unsub"].map(k => `<th>${esc(t("s2.col." + k))}</th>`).join("");
  const body = arms.map(a => `<tr><td>${esc(t("s2.arm")[a.arm] || a.arm)}</td><td>${num(a.households, 0)}</td>` +
    `<td${a.value_per_household < 0 ? ' class="neg"' : ""}>${signed(a.value_per_household, 0)}</td><td>${range(a.ci95)}</td><td>${pct(a.unsub_rate)}</td></tr>`).join("");
  return `<h3>${esc(title)}</h3><div class="scroll"><table class="tbl s2"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}

export function renderSeason2() {
  if (!world) return;
  const S = world.data.season2, panel = $("season2");
  panel.hidden = !S;
  if (!S) return;
  $("s2Intro").textContent = t("s2.intro", { n: num(S.households, 0), reach: num(S.reach_value, 0) });
  const T = S.tests;
  let html = armTable(t("s2.t2"), T.discount) + armTable(t("s2.t3a"), T.tone) + armTable(t("s2.t3b"), T.channel) +
    armTable(t("s2.t5"), T.preference) + `<p class="small">${esc(t("s2.chose", { p: pct(S.chose_less_share) }))}</p>` +
    armTable(t("s2.t4"), T.count);
  const P = S.who_gets_the_last_message;
  if (P) {
    const rows = Object.entries(P.value_per_1000_eligible).map(([k, v]) =>
      `<tr><td>${esc(t("s2.pol")[k] || k)}</td><td${v < 0 ? ' class="neg"' : ""}>${signed(v, 0)}</td></tr>`).join("");
    html += `<h3>${esc(t("s2.t1"))}</h3><p class="small">${esc(t("s2.t1note"))}</p>` +
      `<div class="scroll"><table class="tbl s2 two"><tbody>${rows}</tbody></table></div>`;
  }
  $("s2Body").innerHTML = html;
}
