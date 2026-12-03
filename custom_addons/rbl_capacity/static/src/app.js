const capacityEdit = () => allowed("sb", "sk");
const capacitySections = () =>
  S.user.section ? { [S.user.section]: sections[S.user.section] } : any(sections);
const capacityStatus = {
  Aman: "good",
  "Hampir penuh": "warn",
  Overload: "bad",
};
const issueKinds = {
  reminder: "Pengingat",
  issue: "Kendala",
  escalation: "Eskalasi",
};

function capbars(rs) {
  return rs.length
    ? rs
        .map((r) => {
          let utilization = 0;
          if (r.valid) {
            utilization = r.amount ? (100 * r.load) / r.amount : Number(r.load > 0) * 100;
          }
          return (
            '<div class="statline"><span>' +
            esc(r.product + " · " + sections[r.section]) +
            '</span><div class="bar"><i style="width:' +
            Math.min(100, utilization) +
            "%;background:" +
            (r.indicator === "Overload"
              ? "#bd654b"
              : r.indicator === "Hampir penuh"
                ? "#d1a34b"
                : "#6758cd") +
            '"></i></div><small>' +
            esc(r.load + " / " + (r.valid ? r.amount : "–") + " " + r.unit) +
            "</small></div>"
          );
        })
        .join("")
    : '<p class="empty">Belum ada kapasitas untuk periode ini.</p>';
}
page(
  "capacity",
  "Kapasitas Produksi",
  "Operasional",
  () => ops() && !allowed("admin"),
  async () => {
    const f = S.memo.capacity || { day: today() },
      [r, c] = await Promise.all([api("capacities", f), api("catalog")]),
      rr = r.filter((x) => !f.product || String(x.product_id) === f.product),
      uni = [...new Set(rr.map((x) => x.unit))];
    const catalog = c.products.filter(
      (p) => !S.user.section || p.section === S.user.section,
    );
    const products = catalog.filter((p) => p.active);
    const amount = (k) =>
      uni
        .filter((u) => rr.some((x) => x.unit === u && (k === "load" || x.valid)))
        .map(
          (u) =>
            rr
              .filter((x) => x.unit === u && (k === "load" || x.valid))
              .reduce((v, x) => v + (x[k] || 0), 0) +
            " " +
            u,
        )
        .join(" · ") || "–";
    V.innerHTML =
      screenTop(
        "Kapasitas Produksi",
        "Pantau kapasitas produksi berdasarkan bagian, produk, dan tanggal.",
        capacityEdit() && products.length ? btn("addcap", "Atur Kapasitas", false) : "",
      ) +
      '<form class="tools" id="caf">' +
      input("day", "Periode", f.day, "date", true) +
      select("section", "Bagian", capacitySections(), f.section) +
      select(
        "product",
        "Produk",
        any(opts(catalog, (p) => [p.id, p.name])),
        f.product,
      ) +
      "<button>Terapkan</button></form>" +
      kpis([
        ["Total kapasitas", amount("amount")],
        ["Total beban", amount("load")],
        ["Sisa kapasitas", amount("remaining")],
        ["Kelebihan beban", amount("excess")],
      ]) +
      card("Utilisasi per Produk", capbars(rr.filter((x) => x.valid))) +
      card(
        "Rincian Kapasitas",
        table(
          [
            "Produk", "Bagian", "Periode", "Satuan", "Kapasitas", "Beban",
            "Sisa", "Kelebihan", "Status", ...(capacityEdit() ? ["Aksi"] : []),
          ],
          rr.map((x, i) => [
            esc(x.product),
            esc(sections[x.section]),
            esc(x.day),
            esc(x.unit),
            esc(x.valid ? x.amount : "–"),
            esc(x.load),
            esc(x.remaining ?? "–"),
            esc(x.excess ?? "–"),
            badge(x.indicator, capacityStatus[x.indicator]),
            ...(capacityEdit()
              ? [products.some((p) => p.id === x.product_id && p.unit === x.unit)
                  ? btn("cap" + i, "Atur")
                  : "–"]
              : []),
          ]),
        ),
      );
    if (S.pages.issues && !allowed("admin"))
      V.insertAdjacentHTML(
        "beforeend",
        link("issues", "Lihat tenggat dan pesanan bermasalah →"),
      );
    $("#caf").onsubmit = (e) => {
      e.preventDefault();
      S.memo.capacity = fields(e.target);
      draw();
    };
    function edit(x = {}) {
      dialog(
        "Atur kapasitas",
        input("day", "Periode", x.day || f.day, "date", true) +
          select(
            "product_id",
            "Produk dan satuan",
            opts(products, (p) => [p.id, p.name + " · " + p.unit]),
            x.product_id,
          ) +
          input("amount", "Jumlah kapasitas", x.amount ?? 0, "number", true) +
          select(
            "validated",
            "Validasi",
            { yes: "Tervalidasi", no: "Belum divalidasi" },
            x.valid === false ? "no" : "yes",
          ),
        async (p) => {
          const pr = products.find((a) => a.id === Number(p.product_id));
          if (!pr) throw Error("Belum ada produk aktif di bagian ini.");
          const old = (
            await api("capacities", { day: p.day, section: pr.section })
          ).find((z) => z.id && z.product_id === pr.id && z.unit === pr.unit);
          if (old && old.amount !== Number(p.amount)) {
            if (
              !confirm(
                "Ubah kapasitas dari " +
                  old.amount +
                  " menjadi " +
                  p.amount +
                  " " +
                  pr.unit +
                  "?",
              )
            )
              throw Error("Kapasitas tidak diubah.");
            p.confirmed = true;
            p.previous_amount = old.amount;
          }
          await api("capacity_save", {
            ...p,
            unit: pr.unit,
            section: pr.section,
            validated: p.validated === "yes",
          });
          S.memo.capacity = {
            day: p.day,
            section: pr.section,
            product: f.product ? String(pr.id) : "",
          };
        },
      );
    }
    act("addcap", () => edit());
    rr.forEach((x, i) => act("cap" + i, () => edit(x)));
  },
);
function issueTools(o) {
  if (allowed("admin") || ["done", "cancel"].includes(o.state)) return "";
  act("escal", async () => {
    const a = await api("people");
    dialog(
      "Eskalasi Pesanan",
      select(
        "recipient_id",
        "Penerima",
        opts(
          a.filter((u) =>
            ["head", "sp", o.section === "bakery" ? "sb" : "sk"].includes(
              u.role,
            ),
          ),
          (u) => [u.id, u.name],
        ),
      ) + input("reason", "Alasan eskalasi", "", "text", true),
      (p) => api("escalate", { ...p, id: o.id }),
      "Kirim Eskalasi",
    );
  });
  return btn("escal", "Eskalasi Pesanan");
}
async function issueDetail(o) {
  const target = $("#problem");
  const a = await api("issues", { order: o.id });
  if (!target?.isConnected) return;
  target.innerHTML = card(
    "Penanganan Masalah",
    a.length
      ? a
          .map(
            (x) =>
              "<p>" +
              badge(x.kind === "escalation" ? stages[x.stage] : issueKinds[x.kind]) +
              " " +
              esc(x.reason) +
              " · " +
              esc(x.recipient) +
              (x.follow ? " · " + esc(x.follow) : "") +
              (x.can_follow ? " " + btn("follow" + x.id, "Tindak lanjut") : "") +
              "</p>",
          )
          .join("")
      : "<small>Belum ada pengingat atau eskalasi.</small>",
  );
  a.forEach((x) =>
    act("follow" + x.id, () =>
      dialog(
        "Tindak lanjut eskalasi",
        input("action", "Tindakan", x.follow, "text", true) +
          select(
            "stage",
            "Status",
            { work: stages.work, closed: stages.closed },
            x.stage === "wait" ? "work" : x.stage,
          ),
        (p) => api("follow", { ...p, id: x.id }),
      ),
    ),
  );
}
page(
  "issues",
  "Pesanan Bermasalah",
  "Pesanan",
  () => ops() && !allowed("admin"),
  async () => {
    const f = S.memo.issues || {},
      a = await api("issues", f);
    V.innerHTML =
      screenTop(
        "Pesanan Bermasalah",
        "Prioritaskan pesanan yang membutuhkan perhatian operasional.",
      ) +
      kpis([
        [
          "Pesanan terlambat",
          new Set(
            a.filter((x) => x.reason === "Terlambat").map((x) => x.order_id),
          ).size,
        ],
        [
          "Menunggu tindak lanjut",
          new Set(
            a.filter((x) => x.kind === "escalation" && x.stage === "wait")
              .map((x) => x.order_id),
          ).size,
        ],
        [
          "Kapasitas terlampaui",
          new Set(
            a
              .filter((x) => x.reason === "Kapasitas terlampaui")
              .map((x) => x.order_id),
          ).size,
        ],
        [
          "Belum memiliki PIC",
          new Set(a.filter((x) => !x.pic).map((x) => x.order_id)).size,
        ],
      ]) +
      card(
        "",
        '<form class="tools" id="isf">' +
          select("kind", "Jenis", any(issueKinds), f.kind) +
          select("section", "Bagian", capacitySections(), f.section) +
          select("stage", "Status eskalasi", any(stages), f.stage) +
          "<button>Terapkan</button></form>" +
          table(
            [
              "Nomor",
              "Pelanggan",
              "Bagian",
              "Pengambilan",
              "Status pesanan",
              "PIC",
              "Masalah",
              "Penerima",
              "Status tindak lanjut",
              "Aksi",
            ],
            a.map((x) => [
              esc(x.name),
              esc(x.customer),
              esc(sections[x.section]),
              dtshow(x.pickup),
              pill(x.state),
              esc(x.pic || "–"),
              badge(issueKinds[x.kind]) + " " + esc(x.reason),
              esc(x.recipient),
              badge(x.kind === "escalation" ? stages[x.stage] : "Informasi"),
              link("order/" + x.order_id, "Buka"),
            ]),
          ),
      );
    $("#isf").onsubmit = (e) => {
      e.preventDefault();
      S.memo.issues = fields(e.target);
      draw();
    };
  },
);
