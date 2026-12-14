const screens = [...document.querySelectorAll(".screen")];
const navigation = [...document.querySelectorAll(".menu [data-section]")];

function showScreen() {
  const target = document.getElementById(window.location.hash.slice(1));
  const fallback = window.location.hash.startsWith("#trip-") ? "trips" :
    window.location.pathname.startsWith("/tariffs/") ? "calculator" : "transport";
  const current = target?.closest(".screen") ?? document.getElementById(fallback);
  for (const screen of screens) screen.hidden = screen !== current;
  for (const link of navigation) {
    if (link.dataset.section === current.id) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (target && target !== current && target.closest(".screen") === current) {
    target.scrollIntoView({ block: "nearest" });
  } else if (target === current || !target) {
    window.scrollTo(0, 0);
  }
}

if (screens.length) {
  showScreen();
  window.addEventListener("hashchange", showScreen);
}

const availableOnly = document.getElementById("available-only");
if (availableOnly) {
  const cards = [...document.querySelectorAll(".vehicle-card")];
  const empty = document.getElementById("no-available-vehicles");
  function filterFleet() {
    for (const card of cards) card.hidden = availableOnly.checked && card.dataset.available === "no";
    empty.hidden = cards.some(card => !card.hidden);
  }
  availableOnly.closest("label").hidden = false;
  availableOnly.addEventListener("change", filterFleet);
  filterFleet();
}
