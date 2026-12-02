const colors = [
  "#786adc",
  "#5ba7a4",
  "#ce9f59",
  "#9693d3",
  "#408668",
  "#b96975",
];
function ring(counts) {
  const sum = Object.values(counts).reduce((a, b) => a + b, 0);
  let end = 0;
  const parts = Object.entries(states)
    .filter(([k]) => counts[k])
    .map(([k, n], i) => {
      const start = end;
      end += (100 * counts[k]) / sum;
      return [
        colors[i % 6] + " " + start + "% " + end + "%",
        n,
        counts[k],
        colors[i % 6],
      ];
    });
  return (
    '<div class="row"><div style="padding:15px;border-radius:50%;background:' +
    (sum
      ? "conic-gradient(" + parts.map((x) => x[0]).join(",") + ")"
      : "#eee") +
    '"><b style="border-radius:50%;background:white;width:95px;height:95px;display:grid;place-items:center;font-size:25px">' +
    sum +
    "</b></div><div>" +
    parts
      .map(
        (x) =>
          '<div><i style="color:' +
          x[3] +
          '">●</i> ' +
          esc(x[1]) +
          "　" +
          x[2] +
          "</div>",
      )
      .join("") +
    "</div></div>"
  );
}
function trend(data) {
  let a = Object.entries(data).slice(-14);
  if (!a.length)
    return '<p class="empty">Belum ada pesanan pada periode ini.</p>';
  let max = Math.max(...a.map((x) => x[1]), 1),
    pts = a.map((x, i) => [
      ((i + 0.35) * 440) / Math.max(a.length, 1),
      96 - (77 * x[1]) / max,
    ]);
  return (
    '<svg viewBox="0 0 460 105" width="100%" aria-label="Tren jumlah pesanan"><path stroke="#ddd" d="M0 96h460M0 55h460" /><polyline fill="none" stroke="#6758cd" stroke-width="3" points="' +
    pts.map((v) => v.join(",")).join(" ") +
    '"/>' +
    pts
      .map(
        ([x, y], i) =>
          '<circle cx="' +
          x +
          '" cy="' +
          y +
          '" r="4" fill="#6758cd"><title>' +
          esc(a[i].join(": ")) +
          "</title></circle>",
      )
      .join("") +
    "</svg><small>" +
    esc(a[0][0]) +
    " — " +
    esc(a[a.length - 1][0]) +
    "</small>"
  );
}
page("dashboard", "Dasbor", "Dasbor", ops, async () => {
  const f = S.memo.dashboard || { day: today() },
    d = await api("dashboard", f);
  V.innerHTML =
    screenTop(
      "Dashboard",
      "Ringkasan aktivitas dan operasional Rumah Bolen Lilit Trunojoyo.",
    ) +
    '<form class="tools" id="df">' +
    input("since", "Pesanan sejak", f.since, "date") +
    input("until", "Sampai", f.until, "date") +
    input("day", "Tanggal kapasitas", f.day, "date", true) +
    select("state", "Status pesanan", any(states), f.state) +
    "<button>Terapkan</button></form>" +
    kpis([
      ["Pesanan aktif", d.active],
      ["Perlu diserahkan segera", d.near],
      ["Pesanan terlambat", d.late],
      ["Dalam produksi", d.production],
      ["Siap diserahkan", d.ready],
      ["Pesanan selesai", d.done],
      ["Kapasitas overload", d.over],
    ]) +
    '<div class="cols">' +
    card("Distribusi Status Pesanan", ring(d.states)) +
    card("Tren Pesanan", trend(d.trend)) +
    card("Beban Kapasitas Produksi", capbars(d.capacity)) +
    card(
      "Perlu Perhatian",
      d.attention
        .map(
          (o) =>
            "<p>" +
            link("order/" + o.id, o.name) +
            " · " +
            esc(o.customer) +
            "<br/><small>" +
            dtshow(o.pickup) +
            "</small></p>",
        )
        .join("") || "<p>Belum ada pesanan yang mendekati tenggat.</p>",
    ) +
    "</div>";
  $("#df").onsubmit = (e) => {
    e.preventDefault();
    S.memo.dashboard = fields(e.target);
    draw();
  };
});
page(
  "reports",
  "Laporan",
  "Analisis",
  () => sup() || allowed("head", "admin"),
  async () => {
    const f = S.memo.reports || {},
      r = await api("report", f),
      query = new URLSearchParams(f);
    V.innerHTML =
      screenTop(
        "Laporan",
        "Analisis pesanan dan kinerja operasional berdasarkan periode.",
        '<a class="btn soft" href="/rbl/export/pdf?' +
          esc(query) +
          '">Unduh PDF</a> <a class="btn" href="/rbl/export/xlsx?' +
          esc(query) +
          '">Unduh Excel</a>',
      ) +
      '<form id="rf" class="tools">' +
      input("since", "Dari", f.since, "date") +
      input("until", "Sampai", f.until, "date") +
      select("channel", "Kanal", any(channels), f.channel) +
      select("state", "Status", any(states), f.state) +
      select("section", "Bagian", any(sections), f.section) +
      "<button>Terapkan Filter</button></form>" +
      kpis([
        ["Total pesanan", r.count],
        ["Total nilai pesanan", idr(r.total)],
        ["Pesanan selesai", r.done],
        ["Dibatalkan", r.cancel],
        ["Terlambat", r.late],
      ]) +
      '<div class="cols">' +
      card("Volume Pesanan", trend(r.trend)) +
      card("Status Pesanan", ring(r.states)) +
      card(
        "Sumber Pesanan",
        Object.entries(channels)
          .map(
            ([k, v]) =>
              '<div class="statline"><span>' +
              v +
              '</span><div class="bar"><i style="width:' +
              (100 * (r.channels[k] || 0)) / (r.count || 1) +
              '%"></i></div><b>' +
              (r.channels[k] || 0) +
              "</b></div>",
          )
          .join(""),
      ) +
      "</div>" +
      card(
        "Riwayat Pesanan",
        table(
          [...orderCols, "Terlambat"],
          r.rows.map((o) => [...orderRow(o), o.late ? "Ya" : "Tidak"]),
        ),
      );
    $("#rf").onsubmit = (e) => {
      e.preventDefault();
      S.memo.reports = fields(e.target);
      draw();
    };
  },
);
