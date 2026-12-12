// The sales funnel: how many deals reached each stage. The map, the overview and
// the pipeline page share it.
(function () {
  const STAGES = [
    ["new", "New"],
    ["contacted", "Contacted"],
    ["replied", "Replied"],
    ["meeting", "Meeting"],
  ];

  function add(parent, tag, className) {
    const element = document.createElement(tag);
    element.className = className;
    parent.append(element);
    return element;
  }

  // Each column starts at its own height and ends at the height of the next
  // stage, so the columns together draw the funnel.
  function shape(from, to) {
    const top = (share) => 100 - Math.max(share * 100, 1.5);
    return `polygon(0 ${top(from)}%, 100% ${top(to)}%, 100% 100%, 0 100%)`;
  }

  function create() {
    const element = document.createElement("ol");
    element.className = "funnel";

    const columns = STAGES.map(([stage, label]) => {
      const column = add(element, "li", "funnel-stage");
      add(column, "span", "funnel-label").textContent = label;
      const count = add(column, "strong", "funnel-count");
      const rate = add(column, "span", "funnel-rate");
      const area = add(add(column, "div", "funnel-track"), "div", "funnel-area");
      return { stage, count, rate, area };
    });

    function update(reached) {
      const total = reached.new;
      const share = (stage) => (total ? reached[stage] / total : 0);

      columns.forEach(({ stage, count, rate, area }, index) => {
        const next = columns[index + 1]?.stage || stage;
        const before = columns[index - 1]?.stage;
        const previous = reached[before];
        count.textContent = reached[stage].toLocaleString("en-US");
        rate.textContent = previous
          ? Math.round((reached[stage] / previous) * 100) + "% of " + before
          : "";
        area.style.clipPath = shape(share(stage), share(next));
      });
    }

    update({ new: 0, contacted: 0, replied: 0, meeting: 0 });
    return { element, update };
  }

  // Repeats a refresh while its page is the one on screen.
  function keepFresh(page, refresh, seconds = 5) {
    setInterval(() => {
      if (!page.hidden && !document.hidden) refresh();
    }, seconds * 1000);
  }

  window.ReconFunnel = { create, keepFresh };
})();
