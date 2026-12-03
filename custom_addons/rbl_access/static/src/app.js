"use strict";
const $ = (s) => document.querySelector(s),
  V = $("#view"),
  M = $("#modal");
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const S = { user: null, pages: {}, memo: {}, ticket: 0 };
const states = {
    new: "Pesanan Baru",
    confirmed: "Dikonfirmasi",
    production: "Dalam Produksi",
    ready: "Siap Diserahkan",
    done: "Selesai",
    cancel: "Dibatalkan",
  },
  channels = { store: "Gerai", wa: "WhatsApp", go: "GoFood" },
  sections = { bakery: "Bakery", kitchen: "Kitchen" },
  priorities = { normal: "Normal", high: "Tinggi" },
  stages = {
    wait: "Menunggu Tindak Lanjut",
    work: "Sedang Ditangani",
    closed: "Selesai Ditangani",
  };
const idr = (n) => "Rp" + Number(n || 0).toLocaleString("id-ID"),
  wib = (n = new Date()) =>
    new Date(n.getTime() + 7 * 3600000).toISOString().slice(0, 16),
  today = () => wib().slice(0, 10);
const allowed = (...r) => r.includes(S.user.role),
  sup = () => allowed("sp", "sb", "sk"),
  ops = () => !allowed("tech");
function notice(t) {
  const n = $("#toast");
  n.textContent = t;
  n.style.display = "block";
  clearTimeout(n.timer);
  n.timer = setTimeout(() => (n.style.display = "none"), 3800);
}
async function api(name, p = {}) {
  const r = await fetch("/rbl/api/" + name, {
    method: "POST",
    body: new URLSearchParams({
      csrf_token: $("meta[name=csrf-token]").content,
      payload: JSON.stringify(p),
    }),
  });
  if (r.redirected || r.status === 401) {
    location.assign("/web/login?redirect=/rbl");
    throw Error("Sesi berakhir.");
  }
  let j;
  try {
    j = await r.json();
  } catch {
    throw Error("Permintaan gagal. Muat ulang atau masuk kembali.");
  }
  if (!r.ok || j.error) throw Error(j.error || "Gagal memproses data.");
  return j.result;
}
function page(id, title, section, can, draw) {
  S.pages[id] = { title, section, can, draw };
}
const screenTop = (t, sub = "", actions = "") =>
  '<div class="top"><div><h1>' +
  esc(t) +
  '</h1><p class="sub">' +
  esc(sub) +
  '</p></div><div class="row">' +
  actions +
  "</div></div>";
const card = (t, x) =>
  '<section class="card">' +
  (t ? "<h2>" + esc(t) + "</h2>" : "") +
  x +
  "</section>";
const btn = (id, t, soft = true) =>
  '<button type="button" data-act="' +
  esc(id) +
  '" class="' +
  (soft ? "soft" : "") +
  '">' +
  esc(t) +
  "</button>";
const link = (id, t) =>
  '<a class="link" href="#' + esc(id) + '">' + esc(t) + "</a>";
const badge = (s, c = "") =>
  '<span class="badge ' + esc(c) + '">' + esc(s) + "</span>";
const table = (cols, rows) =>
  '<div class="scroll"><table><thead><tr>' +
  cols.map((x) => "<th>" + esc(x) + "</th>").join("") +
  "</tr></thead><tbody>" +
  rows
    .map((r) => "<tr>" + r.map((c) => "<td>" + c + "</td>").join("") + "</tr>")
    .join("") +
  "</tbody></table>" +
  (rows.length ? "" : '<div class="empty">Tidak ada data yang sesuai.</div>') +
  "</div>";
const kpis = (ls) =>
  '<div class="kpis">' +
  ls
    .map(
      ([a, b]) =>
        '<div class="kpi"><small>' +
        esc(a) +
        "</small><b>" +
        esc(b) +
        "</b></div>",
    )
    .join("") +
  "</div>";
const input = (k, t, v = "", type = "text", required = false, step = "any") =>
  "<label>" +
  esc(t) +
  '<input name="' +
  esc(k) +
  '" type="' +
  esc(type) +
  '" value="' +
  esc(v) +
  '" ' +
  (required ? "required" : "") +
  (type === "number" ? ' step="' + esc(step) + '" min="0"' : "") +
  "/></label>";
const options = (opts, v) =>
  Object.entries(opts)
    .map(
      ([k, n]) =>
        '<option value="' +
        esc(k) +
        '" ' +
        (String(k) === String(v) ? "selected" : "") +
        ">" +
        esc(n) +
        "</option>",
    )
    .join("");
const select = (k, t, opts, v = "") =>
  "<label>" +
  esc(t) +
  '<select name="' +
  esc(k) +
  '">' +
  options(opts, v) +
  "</select></label>";
const fields = (f) => Object.fromEntries(new FormData(f));
let actions = {};
function act(k, fn) {
  actions[k] = fn;
}
function dialog(title, body, submit, ok = "Simpan") {
  M.innerHTML =
    "<form><h2>" +
    esc(title) +
    "</h2>" +
    body +
    '<p class="formerror" role="alert"></p><div class="row"><button>' +
    esc(ok) +
    '</button><button type="button" class="soft" data-close>Batal</button></div></form>';
  M.showModal();
  M.querySelector("[data-close]").onclick = () => M.close();
  const form = M.querySelector("form");
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    const b = ev.submitter;
    b.disabled = true;
    try {
      await submit(fields(ev.target));
      M.close();
      notice("Perubahan disimpan.");
      await draw();
    } catch (e) {
      M.querySelector(".formerror").textContent = e.message;
    } finally {
      b.disabled = false;
    }
  };
  return form;
}
function defaultPage() {
  return S.pages.dashboard && ops()
    ? "dashboard"
    : allowed("tech")
      ? "users"
      : S.pages.orders
        ? "orders"
        : S.pages.products
          ? "products"
          : "profile";
}
async function draw() {
  const [key, id] = (location.hash.slice(1) || defaultPage()).split("/");
  const item = S.pages[key];
  if (!item || !item.can()) {
    V.innerHTML = screenTop("Akses tidak tersedia");
    return;
  }
  actions = {};
  document
    .querySelectorAll("nav a")
    .forEach((a) => a.classList.toggle("sel", a.hash === "#" + key));
  $("#crumb").textContent = "SIP3T-RBL　/　" + item.title;
  V.setAttribute("aria-busy", "true");
  try {
    await item.draw(id);
  } catch (e) {
    V.innerHTML = screenTop("Tidak dapat membuka layar", e.message);
  } finally {
    V.removeAttribute("aria-busy");
  }
}
document.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-act]");
  if (!b || !actions[b.dataset.act]) return;
  try {
    await actions[b.dataset.act](b);
  } catch (err) {
    notice(err.message);
  }
});
const safeText = (x) => esc(x === false ? "" : x);
page(
  "profile",
  "Profil Saya",
  "Pengaturan",
  () => true,
  async () => {
    const u = await api("boot");
    V.innerHTML =
      screenTop(
        "Profil Saya",
        "Kelola informasi akun dan keamanan akses Anda.",
      ) +
      '<div class="cols">' +
      card(
        "Identitas akun",
        "<h2>" +
          esc(u.name) +
          "</h2><p>" +
          esc(u.roles[u.role]) +
          "</p>" +
          input("display", "Nama pengguna", u.login).replace(
            "<input",
            "<input readonly",
          ) +
          "<p>" +
          esc(u.email) +
          "</p>" +
          btn("edit", "Edit profil"),
      ) +
      card(
        "Keamanan Akun",
        "<p>Sesi berakhir setelah 15 menit tanpa aktivitas.</p>" +
          btn("pw", "Ubah kata sandi") +
          ' <a class="btn danger" href="/web/session/logout?redirect=/web/login">Keluar</a>',
      ) +
      "</div>";
    act("edit", () =>
      dialog(
        "Edit profil",
        input("name", "Nama lengkap", u.name, "text", true) +
          input("email", "Email", u.email, "email"),
        (p) => api("profile", p),
      ),
    );
    act("pw", () =>
      dialog(
        "Ubah kata sandi",
        input("old", "Kata sandi lama", "", "password", true) +
          input("new", "Kata sandi baru", "", "password", true),
        (p) => api("password", p),
      ),
    );
  },
);
page(
  "users",
  "Pengguna dan Hak Akses",
  "Pengaturan",
  () => allowed("tech"),
  async () => {
    const rows = await api("users"),
      roles = S.user.roles;
    function edit(u = {}) {
      dialog(
        "Kelola pengguna",
        input("name", "Nama lengkap", u.name, "text", true) +
          input("login", "Nama pengguna", u.login, "text", true) +
          input("email", "Email", u.email || "", "email") +
          select("role", "Peran", roles, u.rbl_role) +
          select(
            "active",
            "Status akun",
            { yes: "Aktif", no: "Nonaktif" },
            u.active === false ? "no" : "yes",
          ) +
          input(
            "password",
            u.id ? "Kata sandi baru (opsional)" : "Kata sandi awal",
            "",
            "password",
            !u.id,
          ),
        async (p) => {
          p.active = p.active === "yes";
          p.id = u.id;
          if (!u.id || u.rbl_role !== p.role) {
            if (!confirm("Penetapan peran ini sudah disetujui?"))
              throw Error("Penetapan peran dibatalkan.");
            p.approved = true;
          }
          if (u.active && !p.active) {
            if (!confirm("Nonaktifkan akun " + u.name + "?"))
              throw Error("Akun tidak diubah.");
            p.confirmed = true;
          }
          await api("user_save", p);
        },
      );
    }
    V.innerHTML =
      screenTop(
        "Pengguna dan Hak Akses",
        "Kelola akun internal dan peran yang telah disetujui.",
        btn("new", "+ Tambah Pengguna", false),
      ) +
      card(
        "",
        table(
          [
            "Nama lengkap",
            "Nama pengguna",
            "Peran",
            "Status akun",
            "Login terakhir",
            "Aksi",
          ],
          rows.map((u) => [
            esc(u.name),
            esc(u.login),
            esc(roles[u.rbl_role]),
            badge(u.active ? "Aktif" : "Nonaktif"),
            safeText(u.login_date),
            btn("u" + u.id, "Edit"),
          ]),
        ),
      );
    V.insertAdjacentHTML(
      "beforeend",
      card(
        "Hak akses per peran",
        table(
          ["Peran", "Fungsi utama"],
          Object.entries(roles).map(([k, v]) => [
            esc(v),
            esc(
              {
                head: "Pantau toko, batalkan pesanan, tinjau eskalasi dan laporan.",
                sp: "Kelola pesanan, serahkan pesanan, tugaskan PIC dan tinjau laporan.",
                sb: "Kelola pengerjaan, penugasan dan kapasitas Bakery.",
                sk: "Kelola pengerjaan, penugasan dan kapasitas Kitchen.",
                cp: "Catat, ubah dan serahkan pesanan pelanggan.",
                cb: "Perbarui pengerjaan Bakery sesuai penugasan.",
                ck: "Perbarui pengerjaan Kitchen sesuai penugasan.",
                admin: "Kelola produk, kategori, stok manual dan data acuan.",
                tech: "Kelola akun, peran dan riwayat teknis.",
              }[k],
            ),
          ]),
        ),
      ),
    );
    act("new", () => edit());
    rows.forEach((u) => act("u" + u.id, () => edit(u)));
  },
);
page(
  "logs",
  "Riwayat Aktivitas",
  "Analisis",
  () => sup() || allowed("head", "tech"),
  async () => {
    const p = S.memo.logs || {},
      r = await api("logs", p);
    V.innerHTML =
      screenTop(
        "Riwayat Aktivitas",
        "Telusuri aktivitas sesuai cakupan hak akses Anda.",
      ) +
      card(
        "",
        '<form id="filters" class="tools">' +
          input("q", "Nomor / objek", p.q) +
          input("actor", "Pengguna", p.actor) +
          input("module", "Modul", p.module) +
          input("since", "Dari", p.since, "date") +
          input("until", "Sampai", p.until, "date") +
          "<button>Terapkan</button></form>" +
          table(
            [
              "Waktu (UTC)",
              "Pengguna",
              "Aktivitas",
              "Modul",
              "Objek",
              "Detail",
            ],
            r.map((x) => [
              esc(x.create_date),
              esc(x.actor_id[1]),
              esc(x.action),
              esc(x.module),
              esc(x.reference),
              '<details><summary>Lihat</summary><pre class="wrap">' +
                safeText(x.before) +
                " → " +
                safeText(x.after) +
                "</pre></details>",
            ]),
          ),
      );
    $("#filters").onsubmit = (e) => {
      e.preventDefault();
      S.memo.logs = fields(e.target);
      draw();
    };
  },
);
