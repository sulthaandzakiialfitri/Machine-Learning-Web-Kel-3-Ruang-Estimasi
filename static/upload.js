(() => {
  const form = document.getElementById("dataset-form");
  const file = document.getElementById("dataset");
  const label = document.getElementById("file-name");
  const inspectButton = document.getElementById("upload-button");
  const retrainButton = document.getElementById("retrain-button");
  const status = document.getElementById("upload-status");
  if (!form || !file || !label || !inspectButton || !retrainButton || !status) return;
  file.addEventListener("change", () => {
    label.textContent = file.files.length ? file.files[0].name : "Belum ada file dipilih.";
  });
  form.addEventListener("submit", (event) => {
    if (!file.files.length) return;
    const submitter = event.submitter === retrainButton ? retrainButton : inspectButton;
    inspectButton.disabled = true;
    retrainButton.disabled = true;
    submitter.textContent = submitter === retrainButton ? "Melatih model…" : "Memeriksa…";
    status.textContent = submitter === retrainButton
      ? "Sedang melatih model dari dataset yang dipilih."
      : "Sedang memeriksa dataset yang dipilih.";
    form.setAttribute("aria-busy", "true");
    status.focus();
  });
})();
