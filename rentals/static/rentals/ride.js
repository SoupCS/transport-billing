const ride = document.querySelector("[data-progress-url]");

if (ride) {
  const timer = document.getElementById("ride-elapsed");
  const cost = document.getElementById("ride-cost");
  const note = document.getElementById("ride-price-note");
  const originalNote = note.textContent;
  let synchronizedAt = performance.now();
  let synchronizedSeconds = Number(ride.dataset.elapsed);
  const money = new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  function updateTimer() {
    const seconds = synchronizedSeconds + Math.floor((performance.now() - synchronizedAt) / 1000);
    timer.textContent = [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
      .map(value => String(value).padStart(2, "0")).join(":");
  }

  function showCost(value, hint) {
    if (cost.textContent !== value) cost.textContent = value;
    note.textContent = hint;
  }

  async function updateCost() {
    try {
      const response = await fetch(ride.dataset.progressUrl, { headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error("Ride progress unavailable");
      const progress = await response.json();
      if (progress.state === "closed" || progress.state === "pending") {
        location.hash = progress.state === "closed" ? "my-rides" : "current-ride";
        location.reload();
        return;
      }
      synchronizedSeconds = progress.elapsed;
      synchronizedAt = performance.now();
      updateTimer();
      showCost(`${money.format(Number(progress.cost))} ₽`, originalNote);
    } catch {
      const hasCost = cost.textContent !== "—";
      showCost(cost.textContent, hasCost ? "Последний расчёт. Обновляем сумму…" : "Расчёт временно недоступен.");
    }
    window.setTimeout(updateCost, 5000);
  }

  window.setInterval(updateTimer, 1000);
  updateCost();
}
