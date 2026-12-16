// Credits for the work this dashboard is built on.
//
// They are not part of the normal interface. Typing "credits" in the site
// search (Ctrl+K or Cmd+K) lists an action that opens them in a side panel,
// and they are printed once to the browser console. The same lines are in
// humans.txt and at the top of index.html. Please keep them when you adapt
// the dashboard for your own unit.
(function () {
  "use strict";
  const LINES = [
    "Based on the LSA Web Accessibility Data Dashboard by LSA Technology Services (LSA TS), University of Michigan.",
    "Original developer: Regan Maharjan.",
  ];

  function open() {
    SitePanel.open({
      title: "Credits",
      closeLabel: "Close credits",
      build(body) {
        for (const line of LINES) {
          const paragraph = document.createElement("p");
          paragraph.style.margin = "0";
          paragraph.textContent = line;
          body.appendChild(paragraph);
        }
      },
    });
  }

  console.info(LINES.join(" "));
  window.Credits = { open, lines: LINES };
})();
