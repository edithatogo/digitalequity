// Parse only one record at a time. Preserve quoted commas, doubled quotes and newlines.
function* records(text) {
  let row = [], field = "", quoted = false, closed = false;
  for (let i = 0; i <= text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === undefined) throw Error("Unterminated quoted field.");
      if (c !== '"') field += c;
      else if (text[i + 1] === '"') { field += '"'; i++; }
      else { quoted = false; closed = true; }
    } else if (c === "," || c === "\r" || c === "\n" || c === undefined) {
      if (c === undefined && !row.length && !field && !closed) return;
      if (row.length >= 100) throw Error("Too many columns.");
      row.push(field);
      field = "";
      closed = false;
      if (c !== ",") {
        yield row;
        row = [];
        if (c === "\r" && text[i + 1] === "\n") i++;
      }
    } else if (closed) throw Error("Unexpected character after a closing quote.");
    else if (c === '"' && field.length === 0) quoted = true;
    else field += c;
  }
}

export async function inspectCsv(data) {
  if (!data.length || data.length > 5000000 || data.includes(0)) {
    throw Error("Choose a non-empty CSV of up to 5 MB.");
  }
  const digest = await crypto.subtle.digest("SHA-256", data);
  const sha256 = Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2, "0")).join("");
  const rows = records(new TextDecoder("utf-8", {fatal: true}).decode(data));
  const columns = rows.next().value || [];
  if (columns.length < 2 || new Set(columns.map(h => h.trim().toLowerCase())).size !== columns.length ||
      columns.some(h => !/^[A-Za-z][A-Za-z0-9_ /.()%-]{0,99}$/.test(h))) {
    throw Error("Expected a CSV with distinct column names.");
  }
  let count = 0;
  for (const row of rows) {
    if (row.length !== columns.length || !row.some(v => v.trim())) {
      throw Error("Check the column count at record " + (count + 1) + ".");
    }
    count++;
  }
  if (!count) throw Error("Missing data records.");
  return {sha256, bytes: data.length, columns, records: count, analytical_admission: false};
}
