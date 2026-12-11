"use strict";
/* Verifiche deterministiche del confronto locale, senza browser e senza rete. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("site/assets/laboratorio.js", "utf8");
const ctx = vm.createContext({Uint8Array});
vm.runInContext(source, ctx);
const tool = ctx.AlboLaboratorio;
assert.ok(tool && typeof tool.compareTexts === "function");

const ref = Array.from({length: 65}, (_, n) => "parola" + n).join(" ");
const report = tool.compareTexts(ref, ref);
assert.equal(report.cer, 0);
assert.equal(report.wer, 0);
assert.equal(report.referenceWords, 65);
assert.equal(report.firstDifference, null);
assert.equal(report.aligned, true);

const swapped = ref.replace("parola30", "contenutoErrato");
const changed = tool.compareTexts(ref, swapped);
assert.equal(changed.firstDifference, 31);
assert.ok(changed.cer > 0);
assert.ok(changed.wer > 0);

const allWrong = Array.from({length: 65}, () => "inesatto").join(" ");
const bad = tool.compareTexts(ref, allWrong);
assert.ok(bad.wer >= 0.9);
assert.equal(bad.aligned, false);

const appended = tool.compareTexts(ref, ref + " parolaaggiunta");
assert.equal(appended.firstDifference, 66);
assert.equal(appended.referenceWords, 65);

assert.throws(() => tool.compareTexts("troppo corto", "ocr"), /almeno 60/);
assert.throws(() => tool.compareTexts(ref, ""), /testo OCR/);
assert.throws(() => tool.compareTexts("x".repeat(3501), ref), /3.500/);
assert.deepEqual(Array.from(tool.tokens("L'ATTO 42, È STATO")), ["l", "atto", "42", "è", "stato"]);
assert.equal(tool.distance("abc", "ab"), 1);
assert.equal(tool.distance(["a", "b"], ["a", "c"]), 1);

const validHeader = new Uint8Array([37, 80, 68, 70, 45]);
assert.equal(tool.validPdf({name:"esempio.pdf",type:"application/pdf",size:1234},validHeader), true);
assert.equal(tool.validPdf({name:"esempio.pdf",type:"application/pdf",size:9000000},validHeader), false);
assert.equal(tool.validPdf({name:"foto.pdf",type:"image/png",size:1234},validHeader), false);
assert.equal(tool.validPdf({name:"esempio.pdf",type:"application/pdf",size:1234},
                          new Uint8Array([0, 0, 0, 0, 0])),false);
assert.equal(tool.validPdf({name:"documento.html",type:"",size:1234},validHeader),false);

const hash="a".repeat(64);
const output=tool.metadataOnly(report,1,"premesse",hash);
assert.equal(output.stato,"bozza_privata_non_approvata");
assert.equal(output.pubblicazione_autorizzata,false);
assert.equal(output.pagina_pdf_indicata,1);
assert.equal(output.impronta_pdf_sha256,hash);
assert.equal(output.cer,0);
const encoded=JSON.stringify(output);
for(const word of ["titolo", "trascrizione", "testo_ocr", "file_locale", ref]){
  assert.ok(!encoded.includes(word), "Il report non deve includere "+word);
}
assert.throws(()=>tool.metadataOnly(report,0,"premesse",hash),/non validi/);
assert.throws(()=>tool.metadataOnly(report,2,"inventata",hash),/non validi/);
assert.throws(()=>tool.metadataOnly(report,1,"premesse","non-valido"),/non validi/);
for (const forbidden of ["fetch(", "XMLHttpRequest", "localStorage", "sessionStorage",
                         "sendBeacon", "innerHTML", "OPENAI_API_KEY"]) {
  assert.ok(!source.includes(forbidden),"Codice browser non consentito: "+forbidden);
}
console.log("Laboratorio PDF: verifiche locali superate (testi, PDF, report e riservatezza).");
