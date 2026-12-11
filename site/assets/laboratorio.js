"use strict";
/* Laboratorio locale: nessuna API, fetch, cookie, storage o OCR cloud. */
(function(global) {
  const MAX_PDF_BYTES = 8_000_000;
  const MAX_TEXT_CHARS = 3500;
  const MIN_REFERENCE_WORDS = 60;
  const CER_LIMIT = 0.10;
  const WER_LIMIT = 0.20;

  function tokens(value) {
    if (typeof value !== "string" || value.length > MAX_TEXT_CHARS) {
      throw new Error("Ogni testo deve contenere al massimo 3.500 caratteri.");
    }
    const normalized = value.normalize("NFKC").toLocaleLowerCase("it-IT");
    return normalized.match(/[\p{L}\p{N}]+/gu) || [];
  }

  function distance(first, second) {
    let a = first, b = second;
    if (b.length > a.length) { const swap = a; a = b; b = swap; }
    let previous = Array.from({length: b.length + 1}, (_, n) => n);
    for (let i = 1; i <= a.length; i++) {
      const row = [i];
      for (let j = 1; j <= b.length; j++) {
        row.push(Math.min(row[j - 1] + 1, previous[j] + 1,
          previous[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)));
      }
      previous = row;
    }
    return previous[b.length];
  }

  function compareTexts(reference, recognized) {
    const expected = tokens(reference);
    const actual = tokens(recognized);
    if (expected.length < MIN_REFERENCE_WORDS) {
      throw new Error("La trascrizione corretta deve contenere almeno 60 parole per questa prova.");
    }
    if (actual.length === 0) {
      throw new Error("Incolla il testo OCR da confrontare.");
    }
    const a = expected.join(" "), b = actual.join(" ");
    const cer = distance(a, b) / a.length;
    const wer = distance(expected, actual) / expected.length;
    let firstDifference = null;
    const max = Math.min(expected.length, actual.length);
    for (let i = 0; i < max; i++) {
      if (expected[i] !== actual[i]) { firstDifference = i + 1; break; }
    }
    if (firstDifference === null && expected.length !== actual.length) {
      firstDifference = max + 1;
    }
    return {
      cer: Number(cer.toFixed(4)),
      wer: Number(wer.toFixed(4)),
      referenceWords: expected.length,
      recognizedWords: actual.length,
      firstDifference,
      aligned: cer <= CER_LIMIT && wer <= WER_LIMIT
    };
  }

  function validPdf(file, header) {
    const nameOk = typeof file?.name === "string" && /\.pdf$/i.test(file.name);
    const mimeOk = !file?.type || file.type === "application/pdf";
    return Boolean(file && nameOk && mimeOk && file.size > 0 &&
      file.size <= MAX_PDF_BYTES && header instanceof Uint8Array &&
      header.length >= 5 && [37,80,68,70,45].every((v, i) => header[i] === v));
  }

  function metadataOnly(result, page, section, fingerprint) {
    if (!result || !Number.isInteger(page) || page < 1 || page > 3 ||
        !["premesse", "motivazioni", "dispositivo", "quadro economico", "allegato", "tabella"].includes(section) ||
        typeof fingerprint !== "string" || !/^[0-9a-f]{64}$/.test(fingerprint)) {
      throw new Error("Dati del riscontro non validi.");
    }
    return {
      schema: 1,
      tipo: "riscontro_ocr_locale",
      stato: "bozza_privata_non_approvata",
      pubblicazione_autorizzata: false,
      pagina_pdf_indicata: page,
      sezione: section,
      impronta_pdf_sha256: fingerprint,
      cer: result.cer,
      wer: result.wer,
      parole_riferimento: result.referenceWords,
      parole_ocr: result.recognizedWords,
      prima_differenza_parola: result.firstDifference,
      allineamento_indicativo: result.aligned,
      pagina_verificata_dal_revisore: true,
      verifica_privacy_dichiarata: true,
      nota: "Dati tecnici dichiarati dal revisore. Non certificano il testo originale o l'atto amministrativo."
    };
  }

  global.AlboLaboratorio = {tokens, distance, compareTexts, validPdf, metadataOnly};
  if (typeof document === "undefined") return;

  const el = (id) => document.getElementById(id);
  const input = el("lab-file");
  const fileStatus = el("lab-file-status");
  const previewWrap = el("lab-preview-wrap");
  const preview = el("lab-preview");
  const open = el("lab-open-pdf");
  const ocr = el("lab-ocr");
  const reference = el("lab-reference");
  const page = el("lab-page");
  const section = el("lab-section");
  const results = el("lab-results");
  const error = el("lab-error");
  const visual = el("lab-visual-check");
  const privacy = el("lab-privacy-check");
  const exportButton = el("lab-export");
  let objectUrl = null;
  let fingerprint = null;
  let fileReady = false;
  let lastResult = null;
  let loadId = 0;

  function clearPreview() {
    preview.removeAttribute("data");
    open.removeAttribute("href");
    open.hidden = true;
    previewWrap.hidden = true;
    if (objectUrl !== null) {
      URL.revokeObjectURL(objectUrl);
      objectUrl = null;
    }
    fileReady = false;
    fingerprint = null;
  }

  function invalidate() {
    lastResult = null;
    results.hidden = true;
    visual.checked = false;
    privacy.checked = false;
    exportButton.disabled = true;
    error.hidden = true;
    error.textContent = "";
  }

  function downloadReady() {
    exportButton.disabled = !(
      fileReady && lastResult && fingerprint &&
      visual.checked && privacy.checked &&
      Number.isInteger(Number(page.value)) &&
      Number(page.value) >= 1 && Number(page.value) <= 3
    );
  }

  async function chooseFile() {
    const currentId = ++loadId;
    clearPreview();
    invalidate();
    const file = input.files && input.files[0];
    if (!file) {
      fileStatus.textContent = "Nessun PDF selezionato.";
      return;
    }
    fileStatus.textContent = "Verifica del file locale in corso…";
    try {
      if (file.size > MAX_PDF_BYTES || file.size === 0) {
        throw new Error("Il PDF deve essere valido e non superare 8 MB.");
      }
      const signature = new Uint8Array(await file.slice(0, 5).arrayBuffer());
      if (currentId !== loadId) return;
      if (!validPdf(file, signature)) {
        throw new Error("Seleziona un PDF valido (.pdf, massimo 8 MB).");
      }
      if (!global.crypto?.subtle?.digest) {
        throw new Error("Il browser non supporta l'impronta SHA-256 necessaria al test.");
      }
      const hash = await global.crypto.subtle.digest("SHA-256", await file.arrayBuffer());
      if (currentId !== loadId) return;
      fingerprint = Array.from(new Uint8Array(hash), (byte) => byte.toString(16).padStart(2, "0")).join("");
      objectUrl = URL.createObjectURL(file);
      preview.setAttribute("data", objectUrl);
      open.href = objectUrl;
      open.hidden = false;
      previewWrap.hidden = false;
      fileReady = true;
      fileStatus.textContent = "PDF aperto sul dispositivo (" +
        (file.size / (1024 * 1024)).toFixed(2).replace(".", ",") +
        " MB). Nessun caricamento effettuato.";
    } catch (exc) {
      if (currentId !== loadId) return;
      clearPreview();
      fileStatus.textContent = exc instanceof Error ? exc.message : "Impossibile aprire il PDF.";
      input.value = "";
    }
  }

  input.addEventListener("change", chooseFile);
  for (const field of [ocr, reference, page, section]) {
    field.addEventListener("input", invalidate);
    field.addEventListener("change", invalidate);
  }
  for (const check of [visual, privacy]) {
    check.addEventListener("change", downloadReady);
  }

  el("lab-compare").addEventListener("click", () => {
    invalidate();
    if (!fileReady) {
      error.textContent = "Seleziona prima un PDF locale.";
      error.hidden = false;
      return;
    }
    const pageValue = Number(page.value);
    if (!Number.isInteger(pageValue) || pageValue < 1 || pageValue > 3) {
      error.textContent = "Indica una pagina da 1 a 3 e verifica che sia presente nel PDF.";
      error.hidden = false;
      return;
    }
    try {
      const result = compareTexts(reference.value, ocr.value);
      lastResult = result;
      el("lab-cer").textContent = (result.cer * 100).toFixed(2).replace(".", ",") + "%";
      el("lab-wer").textContent = (result.wer * 100).toFixed(2).replace(".", ",") + "%";
      el("lab-words").textContent = String(result.referenceWords);
      el("lab-first-difference").textContent = result.firstDifference === null ?
        "Nessuna" : "Parola " + result.firstDifference;
      el("lab-state").textContent = result.aligned ?
        "Allineamento indicativo tra i due testi." :
        "Differenze da ricontrollare sul PDF originale.";
      el("lab-state").dataset.level = result.aligned ? "aligned" : "review";
      el("lab-report").textContent =
        "Riferimento alla pagina " + pageValue + " · " + section.options[section.selectedIndex].text +
        ". Sono state confrontate " + result.recognizedWords +
        " parole OCR con " + result.referenceWords +
        " parole della trascrizione. Il confronto non certifica la corrispondenza col PDF.";
      results.hidden = false;
    } catch (exc) {
      error.textContent = exc instanceof Error ? exc.message : "Impossibile confrontare i testi.";
      error.hidden = false;
    }
    downloadReady();
  });

  el("lab-reset").addEventListener("click", () => {
    ++loadId;
    input.value = "";
    ocr.value = "";
    reference.value = "";
    page.value = "1";
    section.value = "premesse";
    clearPreview();
    invalidate();
    fileStatus.textContent = "Test cancellato da questa pagina. Nessun dato conservato dal laboratorio.";
  });

  exportButton.addEventListener("click", () => {
    downloadReady();
    if (exportButton.disabled) return;
    let summary;
    try {
      summary = metadataOnly(lastResult, Number(page.value), section.value, fingerprint);
    } catch (_) {
      return;
    }
    const url = URL.createObjectURL(new Blob(
      [JSON.stringify(summary, null, 2) + "\n"], {type: "application/json"}
    ));
    const link = document.createElement("a");
    link.href = url;
    link.download = "riscontro-ocr-locale.json";
    document.body.appendChild(link);
    link.click();
    link.remove();
    global.setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  global.addEventListener("pagehide", () => {
    ++loadId;
    clearPreview();
  });
})(globalThis);
