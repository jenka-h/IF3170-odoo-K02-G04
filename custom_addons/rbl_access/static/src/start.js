(async () => {
  try {
    S.user = await api("boot");
    if (ops() && S.user.modules.includes("orders")) await loadRefs();
    const icons = {
      Dasbor: "M3 10l9-7 9 7v11h-6v-7H9v7H3z",
      Pesanan: "M5 3h14v18H5z M8 8h8 M8 12h8 M8 16h5",
      Operasional: "M3 7l9-4 9 4v12l-9 3-9-3z M3 7l9 4 9-4 M12 11v11",
      Analisis: "M3 20h18 M6 17v-5 M12 17V7 M18 17V4",
      Pengaturan: "M12 12a4 4 0 1 0 0-8a4 4 0 1 0 0 8 M4 21a8 8 0 0 1 16 0",
    };
    const groups = {
      Dasbor: ["dashboard"],
      Pesanan: [
        "orders",
        ...(S.pages.edit && !S.pages.orders ? ["edit"] : []),
        "cycle",
        "issues",
      ],
      Operasional: ["products", "capacity"],
      Analisis: ["reports", "logs"],
      Pengaturan: ["users", "profile"],
    };
    $("#nav").innerHTML = Object.entries(groups)
      .map(([g, ids]) => {
        let a = ids.filter((k) => S.pages[k]?.can());
        return a.length
          ? "<em>" +
              g +
              "</em>" +
              a
                .map(
                  (k) =>
                    '<a href="#' +
                    k +
                    '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' +
                    icons[g] +
                    '"/></svg>' +
                    esc(S.pages[k].title) +
                    "</a>",
                )
                .join("")
          : "";
      })
      .join("");
    $("#me").innerHTML =
      (ops() && S.pages.inbox ? link("inbox", "Notifikasi") : "") +
      " " +
      link("profile", S.user.name) +
      "<small>" +
      esc(S.user.roles[S.user.role]) +
      "</small>";
    window.addEventListener("hashchange", draw);
    await draw();
    let last = Date.now(),
      sent = Date.now();
    for (const ev of ["pointerdown", "keydown", "scroll"])
      window.addEventListener(
        ev,
        () => {
          let n = Date.now();
          if (n - last >= 900000) {
            location.assign("/web/login?redirect=/rbl");
            return;
          }
          last = n;
          if (n - sent >= 30000) {
            sent = n;
            api("touch").catch(() => {});
          }
        },
        { passive: true },
      );
    setInterval(() => {
      if (Date.now() - last >= 900000)
        location.assign("/web/session/logout?redirect=/web/login");
    }, 10000);
  } catch (e) {
    V.textContent = e.message;
  }
})();
