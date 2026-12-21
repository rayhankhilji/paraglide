const $ = (id) => document.getElementById(id);
document.body.className = eco.platform;
eco.on("place", ({ back, forward }) => {
  $("back").disabled = !back;
  $("forward").disabled = !forward;
});
eco.on("online", (yes) => ($("offline").hidden = yes));
$("back").addEventListener("click", () => eco.send("go", "back"));
$("forward").addEventListener("click", () => eco.send("go", "forward"));
$("retry").addEventListener("click", () => eco.send("retry"));
$("paraglide").addEventListener("click", () => eco.send("paraglide"));
