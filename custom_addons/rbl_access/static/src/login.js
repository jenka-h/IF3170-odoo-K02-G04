// Remember only the username. Session lifetime remains fifteen minutes.
(() => {
  const name = document.querySelector("[name=login]"),
    check = document.getElementById("remember");
  if (!name || !check) return;
  try {
    const old = localStorage.getItem("rbl.lastLogin");
    if (old) {
      if (!name.value) name.value = old;
      check.checked = true;
    }
    name.form.addEventListener("submit", () => {
      if (check.checked) localStorage.setItem("rbl.lastLogin", name.value);
      else localStorage.removeItem("rbl.lastLogin");
    });
  } catch {}
})();
