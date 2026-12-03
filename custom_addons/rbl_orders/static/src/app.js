const sales = () => allowed("cp", "sp"),
  opts = (a, fn) => Object.fromEntries(a.map(fn)),
  any = (x, lab = "Semua") => ({ "": lab, ...x });
const dtshow = (x) => esc((x || "–").replace("T", " ")),
  stockState = (p) =>
    p.stock <= 0 ? "Habis" : p.stock <= p.minimum ? "Menipis" : "Aman";
const pill = (s) =>
  badge(
    states[s] || s,
    ["done", "ready"].includes(s) ? "good" : s === "cancel" ? "bad" : "",
  );
const orderCols = [
  "Nomor Pesanan",
  "Pelanggan",
  "Kanal",
  "Pengambilan (WIB)",
  "Bagian",
  "PIC",
  "Prioritas",
  "Status",
  "Aksi",
];
const orderRow = (o) => [
  link("order/" + o.id, o.name),
  esc(o.customer || "–"),
  esc(channels[o.channel]),
  dtshow(o.pickup),
  esc(sections[o.section]),
  esc(o.pic || "–"),
  esc(priorities[o.priority]),
  pill(o.state),
  link("order/" + o.id, "Buka"),
];
page("edit", "Formulir Pesanan Baru", "", sales, async (id) => {
  const data = id ? await api("order", { id }) : {},
    c = await api("catalog"),
    products = c.products.filter(
      (p) =>
        p.active &&
        c.categories.some((k) => k.id === p.category_id[0] && k.active),
    ),
    lines = data.lines ? data.lines.map((l) => ({ ...l })) : [];
  let saved = false;
  const basic =
    input("customer", "Nama pelanggan (opsional)", data.customer) +
    input("phone", "Kontak pelanggan", data.phone) +
    select(
      "channel",
      "Sumber pesanan",
      opts(
        (S.refs || []).filter(
          (r) =>
            r.family === "channel" && (r.active || r.code === data.channel),
        ),
        (r) => [r.code, r.name],
      ),
      data.channel,
    ) +
    select(
      "kind",
      "Jenis pesanan",
      { regular: "Reguler", big: "Big Order" },
      data.kind,
    ) +
    input(
      "ordered",
      "Tanggal pemesanan (WIB)",
      data.ordered || wib(),
      "datetime-local",
      true,
    ) +
    input(
      "pickup",
      "Jadwal pengambilan (WIB)",
      data.pickup,
      "datetime-local",
      true,
    ) +
    select("section", "Bagian produksi", sections, data.section) +
    select("priority", "Prioritas", priorities, data.priority);
  V.innerHTML =
    screenTop(
      id ? "Edit Pesanan" : "Buat Pesanan Baru",
      "Lengkapi informasi pesanan, produk, dan jadwal pengambilan.",
    ) +
    '<form id="orderForm">' +
    card("Informasi Pesanan", '<div class="cols">' + basic + "</div>") +
    card(
      "Detail Produk",
      '<div class="row">' +
        select(
          "productChoice",
          "Produk",
          opts(products, (p) => [p.id, p.name + " · " + p.unit]),
        ) +
        input("quantity", "Jumlah", 1, "number") +
        btn("addline", "+ Tambah Produk") +
        '</div><div id="lines"></div>',
    ) +
    card("Catatan internal", input("note", "Catatan", data.note)) +
    '<div class="row"><button>Simpan Pesanan</button>' +
    link(id ? "order/" + id : "orders", "Batal") +
    "</div></form>";
  function list() {
    let el = $("#lines");
    el.innerHTML =
      table(
        ["Produk", "Jumlah", "Satuan", "Harga satuan", "Subtotal", ""],
        lines.map((l, i) => [
          esc(l.name),
          esc(l.qty),
          esc(l.unit),
          idr(l.price),
          idr(l.qty * l.price),
          btn("rm" + i, "Hapus"),
        ]),
      ) +
      "<p><b>Total " +
      idr(lines.reduce((n, l) => n + l.price * l.qty, 0)) +
      "</b></p>";
    lines.forEach((_, i) =>
      act("rm" + i, () => {
        lines.splice(i, 1);
        list();
      }),
    );
  }
  list();
  act("addline", () => {
    const f = fields($("#orderForm")),
      p = products.find((v) => v.id == f.productChoice),
      q = Number(f.quantity);
    if (!p || q <= 0) return notice("Pilih produk dan jumlah positif.");
    const l = lines.find((l) => l.product_id === p.id);
    if (l) l.qty += q;
    else
      lines.push({
        product_id: p.id,
        name: p.name,
        qty: q,
        unit: p.unit,
        price: p.price,
      });
    list();
  });
  $("#orderForm").onsubmit = async (e) => {
    e.preventDefault();
    if (saved) return;
    let p = fields(e.target);
    if (id && p.pickup !== data.pickup) {
      if (!confirm("Simpan perubahan jadwal pengambilan?")) return;
      p.confirmed = true;
    }
    try {
      saved = true;
      let n = await api("order_save", { ...p, id, lines });
      location.hash = S.pages.order ? "order/" + n : "products";
      notice("Pesanan tersimpan.");
    } catch (x) {
      notice(x.message);
      saved = false;
    }
  };
});
page("products", "Produk dan Persediaan", "Operasional", ops, async () => {
  const c = await api("catalog"),
    f = S.memo.products || {};
  let rows = c.products.filter(
    (p) =>
      (p.name + " " + p.code)
        .toLowerCase()
        .includes((f.q || "").toLowerCase()) &&
      (!f.category || p.category_id[0] == f.category) &&
      (!f.stock || stockState(p) === f.stock),
  );
  V.innerHTML =
    screenTop(
      "Produk dan Persediaan",
      "Kelola produk dan pantau persediaan secara manual.",
      allowed("admin")
        ? btn("newprod", "+ Tambah Produk", false) +
            btn("cats", "Kategori") +
            btn("refs", "Kanal dan Status")
        : "",
    ) +
    kpis([
      ["Total produk", c.products.length],
      ...["Aman", "Menipis", "Habis"].map((v) => [
        "Stok " + v,
        c.products.filter((p) => stockState(p) === v).length,
      ]),
    ]) +
    card(
      "",
      '<form class="tools" id="pf">' +
        input("q", "Nama atau kode", f.q) +
        select(
          "category",
          "Kategori",
          any(opts(c.categories, (k) => [k.id, k.name])),
          f.category,
        ) +
        select(
          "stock",
          "Stok",
          any({ Aman: "Aman", Menipis: "Menipis", Habis: "Habis" }),
          f.stock,
        ) +
        "<button>Cari</button>" +
        btn("toggle", f.list ? "Grid" : "Tabel") +
        "</form>" +
        (f.list
          ? table(
              ["Kode", "Produk", "Kategori", "Stok", "Status", "Aksi"],
              rows.map((p) => [
                esc(p.code),
                esc(p.name),
                esc(p.category_id[1]),
                esc(p.stock + " " + p.unit),
                badge(p.active ? stockState(p) : "Nonaktif"),
                link("product/" + p.id, "Detail"),
              ]),
            )
          : '<div class="grid">' +
            rows
              .map((p) =>
                card(
                  p.name,
                  "<small>" +
                    esc(p.code + " · " + p.category_id[1]) +
                    "</small><p>" +
                    idr(p.price) +
                    " / " +
                    esc(p.unit) +
                    "</p>" +
                    badge(p.active ? stockState(p) : "Nonaktif") +
                    "<p><b>" +
                    esc(p.stock + " " + p.unit) +
                    "</b> tersedia</p>" +
                    link("product/" + p.id, "Detail Produk →"),
                ),
              )
              .join("") +
            "</div>"),
    );
  $("#pf").onsubmit = (e) => {
    e.preventDefault();
    S.memo.products = { ...f, ...fields(e.target) };
    draw();
  };
  act("toggle", () => {
    S.memo.products = { ...f, list: !f.list };
    draw();
  });
  act("newprod", () => productEdit({}, c));
  act("refs", referenceDialog);
  act("cats", () => {
    dialog(
      "Kelola kategori",
      select("id", "Kategori", {
        "": "Kategori baru",
        ...opts(c.categories, (k) => [k.id, k.name]),
      }) +
        input("name", "Nama kategori", "", "text", true) +
        select("active", "Status", { yes: "Aktif", no: "Nonaktif" }),
      (p) => api("category", { ...p, active: p.active === "yes" }),
    );
  });
});
function productEdit(p, c) {
  const priceStep = 500;
  const form = dialog(
    p.id ? "Perbarui produk dan stok" : "Tambah produk",
    input("name", "Nama produk", p.name, "text", true) +
      input("code", "Kode", p.code, "text", true) +
      select(
        "category_id",
        "Kategori",
        opts(
          c.categories.filter((k) => k.active),
          (k) => [k.id, k.name],
        ),
        p.category_id?.[0],
      ) +
      select("section", "Bagian", sections, p.section) +
      input("unit", "Satuan", p.unit || "pcs", "text", true) +
      input("price", "Harga (Rp)", p.price ?? 0, "number", true, priceStep) +
      input("stock", "Stok tersedia", p.stock ?? 0, "number", true) +
      input("minimum", "Stok minimum", p.minimum ?? 0, "number", true) +
      input("reason", "Catatan perubahan") +
      select(
        "active",
        "Status",
        { yes: "Aktif", no: "Nonaktif" },
        p.active === false ? "no" : "yes",
      ),
    (f) => api("product", { ...f, id: p.id, active: f.active === "yes" }),
  );
  const price = form.elements.price;
  form.noValidate = true;
  form.addEventListener(
    "submit",
    (event) => {
      // The step controls the spinner. Manually entered prices can be any nonnegative amount.
      price.step = "any";
      const valid = form.reportValidity();
      price.step = priceStep;
      if (!valid) {
        event.preventDefault();
        event.stopImmediatePropagation();
      }
    },
    { capture: true },
  );
}
page("product", "Detail Produk", "", ops, async (id) => {
  const c = await api("catalog"),
    p = c.products.find((p) => p.id == id);
  if (!p) throw Error("Produk tidak ditemukan.");
  const h = await api("stock_history", { id });
  V.innerHTML =
    screenTop(
      p.name,
      p.code + " · Produk dan Persediaan",
      allowed("admin") ? btn("update", "Perbarui Stok / Produk", false) : "",
    ) +
    '<div class="cols">' +
    card(
      "Informasi Produk",
      table(
        ["Keterangan", "Nilai"],
        [
          ["Kategori", esc(p.category_id[1])],
          ["Bagian", esc(sections[p.section])],
          ["Harga", idr(p.price)],
          ["Stok tersedia", esc(p.stock + " " + p.unit)],
          ["Batas minimum", esc(p.minimum)],
          ["Status", badge(p.active ? stockState(p) : "Nonaktif")],
        ],
      ),
    ) +
    card(
      "Persediaan Dicatat Manual",
      "<p>Pesanan tidak otomatis mengurangi stok. Gunakan Perbarui Stok untuk mencatat jumlah terbaru.</p>",
    ) +
    "</div>" +
    card(
      "Riwayat Pembaruan Stok",
      table(
        ["Waktu (UTC)", "Oleh", "Aktivitas", "Perubahan"],
        h.map((x) => [
          esc(x.create_date),
          esc(x.actor_id[1]),
          esc(x.action),
          '<details><summary>Lihat</summary><pre class="wrap">' +
            safeText(x.before) +
            " → " +
            safeText(x.after) +
            "</pre></details>",
        ]),
      ),
    );
  act("update", () => productEdit(p, c));
});

async function referenceDialog() {
  const rows = await api("refs");
  dialog(
    "Kelola kanal dan status",
    select("choice", "Data acuan", {
      "": "Tambah kanal",
      ...opts(rows, (r) => [
        r.id,
        (r.family === "channel" ? "Kanal" : "Status") + " · " + r.name,
      ]),
    }) +
      input("code", "Kode", "", "text", true) +
      input("name", "Nama tampilan", "", "text", true) +
      select("active", "Status", { yes: "Aktif", no: "Nonaktif" }),
    async (p) => {
      const old = rows.find((r) => r.id == p.choice);
      await api("ref_save", {
        family: old?.family || "channel",
        code: p.code,
        name: p.name,
        active: p.active === "yes",
      });
      await loadRefs();
    },
  );
  M.querySelector("[name=choice]").onchange = (e) => {
    let r = rows.find((x) => x.id == e.target.value);
    const form = M.querySelector("form");
    form.elements.code.value = r?.code || "";
    form.elements.code.readOnly = !!r;
    form.elements.name.value = r?.name || "";
    form.elements.active.value = r?.active === false ? "no" : "yes";
  };
}
async function loadRefs() {
  S.refs = await api("refs");
  for (const r of S.refs)
    (r.family === "channel" ? channels : states)[r.code] = r.name;
}
