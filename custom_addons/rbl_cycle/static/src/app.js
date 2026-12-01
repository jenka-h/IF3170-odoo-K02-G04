function cycleTools(o) {
  if (["done", "cancel"].includes(o.state)) return "";
  let html = "";
  const stage = {
    new: "confirmed",
    confirmed: "production",
    production: "ready",
    ready: "done",
  }[o.state];
  if (
    stage &&
    (["confirmed", "done"].includes(stage)
      ? sales()
      : allowed("sb", "sk") || (allowed("cb", "ck") && o.pic_id === S.user.id))
  ) {
    html += btn(
      "trans" + o.id,
      {
        confirmed: "Konfirmasi Pesanan",
        production: "Mulai Produksi",
        ready: "Siap Diserahkan",
        done: "Catat Penyerahan",
      }[stage],
      false,
    );
    act("trans" + o.id, () =>
      dialog(
        "Ubah status menjadi " + states[stage],
        input("note", "Catatan pengerjaan") +
          (["production", "ready"].includes(stage)
            ? input("issue", "Kendala untuk supervisor (bila ada)")
            : ""),
        (p) => api("transition", { ...p, id: o.id, state: stage }),
        "Konfirmasi",
      ),
    );
  }
  if (sup()) {
    html += btn("assign" + o.id, "Tetapkan PIC");
    act("assign" + o.id, async () => {
      const a = await api("people");
      dialog(
        "Penugasan pesanan",
        select(
          "section",
          "Bagian",
          S.user.section
            ? { [S.user.section]: sections[S.user.section] }
            : sections,
          o.section,
        ) +
          select(
            "pic_id",
            "Penanggung jawab",
            opts(
              a.filter((u) => u.section),
              (u) => [u.id, u.name + " · " + sections[u.section]],
            ),
            o.pic_id,
          ) +
          select("priority", "Prioritas", priorities, o.priority) +
          input(
            "scheduled",
            "Jadwal pengerjaan (WIB)",
            o.scheduled || o.pickup,
            "datetime-local",
            true,
          ) +
          input("note", "Catatan penugasan"),
        (p) => api("assign", { ...p, id: o.id }),
      );
      const sec = M.querySelector("[name=section]"),
        pic = M.querySelector("[name=pic_id]");
      const refresh = () =>
        (pic.innerHTML = options(
          opts(
            a.filter((u) => u.section === sec.value),
            (u) => [u.id, u.name],
          ),
          o.pic_id,
        ));
      sec.onchange = refresh;
      refresh();
    });
  }
  if (sup() || allowed("head", "cp")) {
    html += btn("cancel" + o.id, "Batalkan Pesanan");
    act("cancel" + o.id, () =>
      dialog(
        "Batalkan pesanan " + o.name,
        input("reason", "Alasan pembatalan", "", "text", true),
        async (p) => {
          if (!confirm("Batalkan pesanan ini? Tindakan ini akan dicatat."))
            throw Error("Pesanan tidak diubah.");
          await api("cancel", { ...p, id: o.id, confirmed: true });
        },
        "Batalkan pesanan",
      ),
    );
  }
  return html;
}
page(
  "cycle",
  "Pemenuhan Pesanan",
  "Pesanan",
  () => ops() && !allowed("admin"),
  async () => {
    const p = S.memo.cycle || {},
      a = await api("people"),
      r = await api("orders", p);
    V.innerHTML =
      screenTop(
        "Pemenuhan Pesanan",
        "Pantau pesanan produksi hingga penyerahan kepada pelanggan.",
      ) +
      '<form id="cf" class="tools">' +
      select("section", "Bagian", any(sections), p.section) +
      select("pic_id", "PIC", any(opts(a, (u) => [u.id, u.name])), p.pic_id) +
      input("since", "Dari tanggal pesan", p.since, "date") +
      input("until", "Sampai", p.until, "date") +
      '<button>Terapkan</button></form><div class="board">' +
      ["new", "confirmed", "production", "ready"]
        .map(
          (s) =>
            "<section><h2>" +
            states[s] +
            "</h2>" +
            r.rows
              .filter((o) => o.state === s)
              .map((o) =>
                card(
                  o.customer || "Pelanggan umum",
                  link("order/" + o.id, o.name) +
                    "<p>" +
                    dtshow(o.pickup) +
                    " · " +
                    esc(o.pic || "Belum ada PIC") +
                    "</p>" +
                    cycleTools(o),
                ),
              )
              .join("") +
            "</section>",
        )
        .join("") +
      '</div><div class="row">' +
      btn("pr", "Sebelumnya") +
      btn("nx", "Berikutnya") +
      "<small>Halaman " +
      (1 + (p.page || 0)) +
      "</small></div>";
    $("#cf").onsubmit = (e) => {
      e.preventDefault();
      S.memo.cycle = fields(e.target);
      draw();
    };
    for (let [k, d] of [
      ["pr", -1],
      ["nx", 1],
    ])
      act(k, () => {
        const n = (p.page || 0) + d;
        if (n >= 0 && 50 * n < r.count) {
          S.memo.cycle = { ...p, page: n };
          draw();
        }
      });
  },
);
page("inbox", "Notifikasi", "", ops, async () => {
  const a = await api("inbox");
  V.innerHTML =
    screenTop("Notifikasi", "Pengingat, penugasan, dan eskalasi untuk Anda.") +
    card(
      "",
      table(
        ["Pesanan", "Informasi", "Diterima (UTC)", "Status"],
        a.map((n) => [
          link("order/" + n.order_id[0], n.order_id[1]),
          esc(n.reason),
          esc(n.create_date),
          n.read_at ? "Sudah dibaca" : btn("read" + n.id, "Tandai dibaca"),
        ]),
      ),
    );
  a.forEach((n) =>
    act("read" + n.id, async () => {
      await api("read", { id: n.id });
      draw();
    }),
  );
});

page("orders", "Daftar Pesanan", "Pesanan", ops, async () => {
  const f = S.memo.orders || {},
    r = await api("orders", f),
    people = S.pages.cycle ? await api("people") : [],
    dash = S.pages.dashboard ? await api("dashboard", {}) : null;
  V.innerHTML =
    screenTop(
      "Daftar Pesanan",
      "Kelola seluruh pesanan pelanggan.",
      sales() ? '<a class="btn" href="#edit">+ Buat Pesanan Baru</a>' : "",
    ) +
    (dash
      ? kpis([
          [
            "Total pesanan",
            Object.values(dash.states).reduce((a, b) => a + b, 0),
          ],
          ["Pesanan aktif", dash.active],
          ["Dalam produksi", dash.production],
          ["Siap diserahkan", dash.ready],
          ["Terlambat", dash.late],
        ])
      : "") +
    card(
      "",
      '<form class="tools" id="of">' +
        input("q", "Nomor pesanan atau pelanggan", f.q) +
        select("state", "Status", any(states), f.state) +
        select("channel", "Sumber", any(channels), f.channel) +
        select("section", "Bagian", any(sections), f.section) +
        select("priority", "Prioritas", any(priorities), f.priority) +
        select(
          "pic_id",
          "PIC",
          any(opts(people, (u) => [u.id, u.name])),
          f.pic_id,
        ) +
        input("since", "Dari", f.since, "date") +
        input("until", "Sampai", f.until, "date") +
        "<button>Cari</button></form>" +
        table(orderCols, r.rows.map(orderRow)) +
        '<div class="row"><small>' +
        r.count +
        " pesanan · Halaman " +
        (1 + (f.page || 0)) +
        "</small>" +
        btn("prev", "Sebelumnya") +
        btn("next", "Berikutnya") +
        "</div>",
    );
  $("#of").onsubmit = (e) => {
    e.preventDefault();
    S.memo.orders = fields(e.target);
    draw();
  };
  for (let [k, d] of [
    ["prev", -1],
    ["next", 1],
  ])
    act(k, () => {
      let n = (f.page || 0) + d;
      if (n >= 0 && n * 50 < r.count) {
        S.memo.orders = { ...f, page: n };
        draw();
      }
    });
});
page("order", "Detail Pesanan", "", ops, async (id) => {
  const o = await api("order", { id }),
    terminal = ["cancel", "done"].includes(o.state);
  let tools =
    sales() && !terminal
      ? '<a class="btn soft" href="#edit/' + o.id + '">Edit Pesanan</a>'
      : "";
  if (S.pages.cycle) tools += cycleTools(o);
  if (S.pages.issues) tools += issueTools(o);
  const paid = o.payments.reduce((n, p) => n + p.amount, 0);
  V.innerHTML =
    screenTop(
      o.name,
      [
        o.customer || "Pelanggan umum",
        channels[o.channel],
        sections[o.section],
      ].join(" · "),
      tools,
    ) +
    '<div class="timeline">' +
    Object.entries(states)
      .filter(([k]) => k !== "cancel" || o.state === "cancel")
      .map(
        ([k, v]) =>
          '<span class="' + (k === o.state ? "sel" : "") + '">' + v + "</span>",
      )
      .join("") +
    '</div><div class="cols"><div>' +
    card(
      "Informasi Pesanan",
      table(
        ["Keterangan", "Nilai"],
        [
          ["Pelanggan", esc(o.customer || "–")],
          ["Kontak pelanggan", esc(o.phone || "–")],
          ["Kanal", esc(channels[o.channel])],
          ["Waktu pemesanan", dtshow(o.ordered)],
          ["Jadwal pengambilan", dtshow(o.pickup)],
          ["Prioritas", esc(priorities[o.priority])],
          ["Catatan", esc(o.note)],
          ...(o.cancel_reason
            ? [["Alasan pembatalan", esc(o.cancel_reason)]]
            : []),
        ],
      ),
    ) +
    card(
      "Detail Produk",
      table(
        ["Produk", "Jumlah", "Harga satuan", "Subtotal"],
        o.lines.map((l) => [
          esc(l.name),
          esc(l.qty + " " + l.unit),
          idr(l.price),
          idr(l.qty * l.price),
        ]),
      ),
    ) +
    card(
      "Informasi Produksi",
      table(
        ["Bagian", "PIC", "Jadwal kerja"],
        [
          [
            esc(sections[o.section]),
            esc(o.pic || "Belum ditetapkan"),
            dtshow(o.scheduled),
          ],
        ],
      ),
    ) +
    "</div><div>" +
    card(
      "Aktivitas & Komunikasi",
      o.history
        .map(
          (h) =>
            "<details><summary>" +
            esc(h.action) +
            " · " +
            esc(h.actor_id[1]) +
            "</summary><small>" +
            esc(h.create_date) +
            ' UTC</small><pre class="wrap">' +
            safeText(h.before) +
            " → " +
            safeText(h.after) +
            "</pre></details>",
        )
        .join(""),
    ) +
    card(
      "Riwayat Pembayaran",
      "<p>Total " +
        idr(o.total) +
        " · Dibayar " +
        idr(paid) +
        " · Sisa " +
        idr(o.total - paid) +
        "</p>" +
        table(
          ["Metode", "Jumlah", "Penerima"],
          o.payments.map((p) => [esc(p.method), idr(p.amount), esc(p.by)]),
        ) +
        (sales() && o.state !== "cancel" && paid < o.total
          ? btn("pay", "+ Catat Pembayaran")
          : ""),
    ) +
    '<div id="problem"></div></div></div>';
  act("pay", () =>
    dialog(
      "Catat pembayaran",
      input("amount", "Jumlah dibayar (Rp)", o.total - paid, "number", true) +
        select("method", "Metode", {
          cash: "Tunai",
          transfer: "Transfer",
          qris: "QRIS",
        }) +
        input("ref", "Referensi transaksi"),
      (p) => api("payment", { ...p, id }),
    ),
  );
  if (S.pages.issues && !allowed("admin")) await issueDetail(o);
});
