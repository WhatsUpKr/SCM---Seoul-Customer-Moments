// value.js: is the week worth sending? Its value against silence, message by message,
// and the size of base a silence test needs to see it. Figures come from join1/value.py
// and join1/scale.py through docs/data.json; this file only lays them out.

import { t, num, signed, channel } from "./i18n.js";
import { $, esc } from "./panels.js";

let world;

export function initValue(w) { world = w; renderValue(); }

export function renderValue() {
  if (!world) return;
  const V = world.data.value, S = world.data.scale, panel = $("value-panel");
  panel.hidden = !V;
  if (!V) return;
  const w = V.week, krw = x => t("val.krw", { v: signed(x, 0) });
  const tile = (strong, label) => `<div class="tile"><strong>${esc(strong)}</strong><span>${esc(label)}</span></div>`;
  $("valWeek").innerHTML = `<div class="tiles three">` +
    tile(krw(w.net_before_exits), t("val.tNet")) +
    tile(num(w.exits, 0), t("val.tExits")) +
    tile(w.breakeven_weeks != null ? t("val.weeks", { v: num(w.breakeven_weeks, 0) }) : "—", t("val.tBreak")) + `</div>` +
    `<p>${esc(t("val.s1", { c: num(w.caused), d: num(w.destroyed), cost: num(w.sending_cost, 0), net: signed(w.net_before_exits, 0), x: num(w.exits, 0) }))}</p>` +
    (w.breakeven_contact_value != null ? `<p>${esc(t("val.s2", { v: num(w.breakeven_contact_value, 0), wk: num(w.breakeven_weeks, 0) }))}</p>` : "");
  const head = ["msg", "net", "exits", "extra", "ch", "test"].map(k => `<th>${esc(t("val.col." + k))}</th>`).join("");
  const rows = V.messages.map(r => {
    const test = r.brand_estimate != null ? `${signed(r.brand_estimate)} (${signed(r.brand_ci95[0])} ~ ${signed(r.brand_ci95[1])})` : "—";
    const net = r.net_with_exits_26w;
    return `<tr><td>${esc(t("val.names")[r.message] || r.message)}</td><td${net < 0 ? ' class="neg"' : ""}>${signed(net, 0)}</td>` +
      `<td>${num(r.exits, 0)}</td><td>${signed(r.true_marginal_purchases)}</td><td>${esc(channel(r.channel))}</td><td>${esc(test)}</td></tr>`;
  }).join("");
  $("valTable").innerHTML = `<thead><tr><th></th>${head}</tr></thead><tbody>${rows.replace(/<tr><td>/g, "<tr><td></td><td>")}</tbody>`;
  if (S && S.rows) {
    const R = S.rows.filter(r => [300, 3000, 10000, 30000, 100000, 300000].includes(r.customers));
    const cells = f => R.map(r => `<td>${f(r)}</td>`).join("");
    $("valScale").innerHTML = `<thead><tr><th></th><th>${esc(t("val.sc.n"))}</th>${R.map(r => `<th>${num(r.customers, 0)}</th>`).join("")}</tr></thead><tbody>` +
      `<tr><td></td><td>${esc(t("val.sc.range"))}</td>${cells(r => `${signed(r.estimate_p5, 0)} ~ ${signed(r.estimate_p95, 0)}`)}</tr>` +
      `<tr><td></td><td>${esc(t("val.sc.see"))}</td>${cells(r => `${Math.round(r.right_sign_confident * 100)}%`)}</tr></tbody>`;
  }
  const truth = S && S.rows && S.rows.length ? S.rows[S.rows.length - 1].truth_per_1000 : null;
  $("valNote").textContent = [truth != null ? t("val.truthNote", { v: signed(truth) }) : "", t("val.note", { s: num(V.sensitivity.share_creating_value * 100, 0), n: V.sensitivity.settings })].filter(Boolean).join(" ");
}
