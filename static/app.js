const form = document.getElementById("prediction-form");
const submitButton = document.getElementById("submit-button");
const formMessage = document.getElementById("form-message");
const resultPanel = document.getElementById("result-panel");
const resultPrice = document.getElementById("result-price");
const resultAnnouncement = document.getElementById("result-announcement");
const warningBox = document.getElementById("warning-box");
const warningList = document.getElementById("warning-list");
const fields = ["luas_bangunan", "luas_tanah", "kamar_tidur", "kamar_mandi", "kecamatan"];
const numericFields = fields.slice(0, 4);
const areaFields = new Set(["luas_bangunan", "luas_tanah"]);
const fieldLabels = {
  luas_bangunan: "Luas bangunan",
  luas_tanah: "Luas tanah",
  kamar_tidur: "Jumlah kamar tidur",
  kamar_mandi: "Jumlah kamar mandi",
  kecamatan: "Kecamatan",
};
let inputRevision = 0;
const rupiah = new Intl.NumberFormat("id-ID", {
  style: "currency",
  currency: "IDR",
  maximumFractionDigits: 0,
});

function setFieldError(field, message) {
  const input = form.elements[field];
  const error = document.getElementById(`error-${field}`);
  input.setAttribute("aria-invalid", message ? "true" : "false");
  error.textContent = message || "";
  error.hidden = !message;
}

function clearMessage() {
  formMessage.textContent = "";
  formMessage.hidden = true;
}

function showMessage(message) {
  formMessage.textContent = message;
  formMessage.hidden = false;
}

function validateForm() {
  const errors = {};
  const payload = {};
  for (const field of numericFields) {
    const input = form.elements[field];
    const raw = input.value.trim();
    const number = Number(raw);
    if (!raw) {
      errors[field] = `${fieldLabels[field]} wajib diisi.`;
    } else if (!Number.isFinite(number)) {
      errors[field] = `${fieldLabels[field]} harus berupa angka yang valid.`;
    } else if (areaFields.has(field) && number <= 0) {
      errors[field] = `${fieldLabels[field]} harus lebih dari nol.`;
    } else if (!areaFields.has(field) && (!Number.isInteger(number) || number < 0)) {
      errors[field] = `${fieldLabels[field]} harus bilangan bulat tidak negatif.`;
    } else {
      payload[field] = number;
    }
  }
  const district = form.elements.kecamatan.value;
  if (!district) {
    errors.kecamatan = "Kecamatan wajib dipilih.";
  } else {
    payload.kecamatan = district;
  }
  return { errors, payload };
}

function showErrors(errors) {
  for (const field of fields) setFieldError(field, errors[field] || "");
  const first = fields.find((field) => errors[field]);
  if (first) {
    showMessage("Periksa kolom yang ditandai, lalu hitung kembali.");
    form.elements[first].focus();
  } else {
    clearMessage();
  }
}

function showResult(data) {
  if (!Number.isFinite(data.prediksi_rupiah) || data.prediksi_rupiah < 0) {
    showMessage("Model menghasilkan harga yang tidak layak ditampilkan.");
    return;
  }
  resultPrice.textContent = rupiah.format(data.prediksi_rupiah);
  resultAnnouncement.textContent = `Estimasi harga penawaran: ${resultPrice.textContent}.`;
  warningList.replaceChildren();
  for (const warning of data.peringatan || []) {
    const item = document.createElement("li");
    item.textContent = warning;
    warningList.append(item);
  }
  warningBox.hidden = warningList.children.length === 0;
  resultPanel.hidden = false;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  resultPanel.scrollIntoView({ behavior: reducedMotion ? "auto" : "smooth", block: "nearest" });
}

for (const field of fields) {
  form.elements[field].addEventListener("input", () => {
    inputRevision += 1;
    setFieldError(field, "");
    clearMessage();
    resultPanel.hidden = true;
    resultAnnouncement.textContent = "";
  });
  form.elements[field].addEventListener("change", () => {
    inputRevision += 1;
    setFieldError(field, "");
    clearMessage();
    resultPanel.hidden = true;
    resultAnnouncement.textContent = "";
  });
}

form.addEventListener("reset", () => {
  inputRevision += 1;
  for (const field of fields) setFieldError(field, "");
  clearMessage();
  resultPanel.hidden = true;
  resultPrice.textContent = "";
  resultAnnouncement.textContent = "";
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (submitButton.disabled) return;
  resultPanel.hidden = true;
  resultAnnouncement.textContent = "";
  const { errors, payload } = validateForm();
  showErrors(errors);
  if (Object.keys(errors).length) return;
  const submittedRevision = inputRevision;

  submitButton.disabled = true;
  submitButton.textContent = "Menghitung…";
  form.setAttribute("aria-busy", "true");
  try {
    const response = await fetch("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (submittedRevision !== inputRevision) return;
    if (response.status === 422) {
      showErrors(data.kesalahan || {});
    } else if (!response.ok) {
      showMessage(data.pesan || "Prediksi gagal diproses. Coba lagi nanti.");
    } else {
      showResult(data);
    }
  } catch (error) {
    if (submittedRevision === inputRevision) {
      showMessage("Koneksi ke aplikasi terputus. Periksa jaringan lalu coba lagi.");
    }
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = "Hitung estimasi";
    form.removeAttribute("aria-busy");
  }
});
