import { inspectCsv } from "./audit.mjs";

const input = document.querySelector("#source");
const output = document.querySelector("#result");
const status = document.querySelector("#status");
input.addEventListener("change", async () => {
  const file = input.files[0];
  output.textContent = "";
  if (!file) { status.textContent = "Choose a file to begin."; return; }
  input.disabled = true;
  status.textContent = "Checking your file…";
  try {
    if (file.size > 5000000) throw Error("Choose a file of up to 5 MB.");
    const report = await inspectCsv(new Uint8Array(await file.arrayBuffer()));
    output.textContent = JSON.stringify(report, null, 2);
    status.textContent = "Inventory complete. Source and usage checks remain separate.";
  } catch (error) {
    status.textContent = "Unable to verify this file. " + error.message;
  } finally {
    input.disabled = false;
  }
});
