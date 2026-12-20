"use strict";
const filter = document.querySelector("[data-chapter-filter]");
if (filter) {
  filter.hidden = false;
  const input = filter.querySelector("input"), output = filter.querySelector("output");
  const volumes = [...document.querySelectorAll(".volume")];
  input.addEventListener("input", () => {
    const q = input.value.trim().normalize("NFKC").toLowerCase();
    let count = 0;
    for (const vol of volumes) {
      let found = false;
      for (const row of vol.querySelectorAll(".chapter-item")) {
        const visible = row.dataset.key.normalize("NFKC").toLowerCase().includes(q);
        row.hidden = !visible;
        if (visible) { found = true; count += 1; }
      }
      vol.hidden = !found;
    }
    output.textContent = q ? (count ? `找到 ${count} 章` : "没有匹配章节") : "";
  });
}
