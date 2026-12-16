/* FINTRIX front end. Forms marked class="api-form" are sent to the JSON API.
 *
 * - Inputs named *_pkr are entered in rupees and sent as paisa (name *_paisa, value x 100).
 * - The CSRF token is read from the csrftoken cookie and sent as X-CSRFToken.
 * - Each form shows a short message in its .form-feedback element.
 */
(function () {
  function getCookie(name) {
    var parts = document.cookie ? document.cookie.split("; ") : [];
    for (var i = 0; i < parts.length; i++) {
      var idx = parts[i].indexOf("=");
      if (idx > -1 && decodeURIComponent(parts[i].slice(0, idx)) === name) {
        return decodeURIComponent(parts[i].slice(idx + 1));
      }
    }
    return "";
  }

  function feedback(form, text, ok) {
    var box = form.querySelector(".form-feedback");
    if (!box) { return; }
    box.textContent = text;
    box.className = "form-feedback " + (ok ? "feedback-ok" : "feedback-error");
  }

  function formatPkr(paisa) {
    return "PKR " + (Number(paisa) / 100).toLocaleString("en-PK", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function transferMessage(tx) {
    var amount = formatPkr(tx.amount_paisa);
    if (tx.status === "FLAGGED") {
      return "Transfer of " + amount + " to " + tx.receiver + " received and held for review. Reference " + tx.reference + ".";
    }
    return "Money transferred: " + amount + " to " + tx.receiver + ". Approved. Reference " + tx.reference + ".";
  }

  function cell(text, className) {
    var td = document.createElement("td");
    if (className) { td.className = className; }
    td.textContent = text;
    return td;
  }

  // Adds the new transfer to the activity log on the same page, so the user sees it without reloading.
  function addLogRow(form, tx) {
    var log = document.getElementById(form.getAttribute("data-log") || "");
    if (!log) { return; }
    var empty = log.querySelector(".empty-state");
    if (empty) { empty.parentNode.remove(); }
    var row = document.createElement("tr");
    var now = new Date();
    row.appendChild(cell(now.toLocaleString("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }), "date-cell"));
    var description = document.createElement("td");
    var strong = document.createElement("strong");
    strong.textContent = tx.description || "Transfer";
    description.appendChild(strong);
    row.appendChild(description);
    row.appendChild(cell("To " + tx.receiver));
    row.appendChild(cell(tx.reference, "reference-cell"));
    row.appendChild(cell("- " + formatPkr(tx.amount_paisa), "amount-cell outgoing"));
    var statusCell = document.createElement("td");
    var pill = document.createElement("span");
    var label = tx.status === "FLAGGED" ? "Flagged" : "Completed";
    pill.className = "status-pill status-" + label.toLowerCase();
    pill.textContent = label;
    statusCell.appendChild(pill);
    row.appendChild(statusCell);
    log.insertBefore(row, log.firstChild);
  }

  function removePopups() {
    var old = document.querySelectorAll(".fx-modal-backdrop");
    for (var k = 0; k < old.length; k++) { old[k].remove(); }
  }

  function popupElement(tag, text, style) {
    var node = document.createElement(tag);
    node.textContent = text;
    node.setAttribute("style", style);
    return node;
  }

  // Asks for the transfer PIN in a popup. Approve sends the form with the PIN; a wrong PIN reopens this popup.
  function openPinPopup(form, errorText) {
    ensurePopupStyles();
    removePopups();
    var amountField = form.querySelector('input[name="amount_pkr"]');
    var receiverField = form.querySelector('input[name="receiver_username"]');
    var amountPaisa = Math.round(parseFloat((amountField && amountField.value) || "0") * 100);
    var summary = formatPkr(amountPaisa) + " to " + ((receiverField && receiverField.value) || "the recipient") + ".";

    var backdrop = document.createElement("div");
    backdrop.className = "fx-modal-backdrop";
    backdrop.setAttribute("style", "position:fixed;inset:0;background:rgba(15,23,42,.45);display:flex;" +
      "align-items:center;justify-content:center;z-index:9999;");
    var box = document.createElement("div");
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("style", "background:#fff;border-radius:14px;padding:28px;max-width:380px;width:90%;" +
      "animation:fx-pop .35s ease-out;border:2px solid rgba(79,109,245,.9);box-shadow:0 0 28px rgba(79,109,245,.45);");

    var badge = popupElement("div", "CONFIRM TRANSFER", "font-size:11px;letter-spacing:.08em;font-weight:700;" +
      "color:#4f6df5;margin-bottom:8px;");
    var title = popupElement("h3", "Enter your transfer PIN", "margin:0 0 10px;font-size:20px;");
    var body = popupElement("p", summary, "margin:0 0 14px;font-size:15px;");
    var input = document.createElement("input");
    input.type = "password";
    input.inputMode = "numeric";
    input.maxLength = 12;
    input.autocomplete = "off";
    input.placeholder = "Transfer PIN";
    input.setAttribute("style", "width:100%;box-sizing:border-box;padding:11px;border:1px solid #cbd5e1;" +
      "border-radius:10px;font-size:16px;margin-bottom:10px;");
    var error = popupElement("p", errorText || "", "margin:0 0 10px;font-size:13px;color:#c45467;");
    var row = document.createElement("div");
    row.setAttribute("style", "display:flex;gap:10px;");
    var cancel = popupElement("button", "Cancel", "flex:1;padding:11px;border:1px solid #cbd5e1;border-radius:10px;" +
      "background:#fff;color:#334155;font-weight:600;cursor:pointer;");
    cancel.type = "button";
    var approve = popupElement("button", "Approve", "flex:1;padding:11px;border:0;border-radius:10px;" +
      "background:#4f6df5;color:#fff;font-weight:600;cursor:pointer;");
    approve.type = "button";

    function submitPin() {
      if (!input.value) {
        error.textContent = "Enter your transfer PIN.";
        input.focus();
        return;
      }
      var hidden = form.querySelector('input[name="pin"]');
      if (!hidden) {
        hidden = document.createElement("input");
        hidden.type = "hidden";
        hidden.name = "pin";
        form.appendChild(hidden);
      }
      hidden.value = input.value;
      backdrop.remove();
      form.dataset.pinReady = "1";
      form.requestSubmit();
    }
    approve.addEventListener("click", submitPin);
    input.addEventListener("keydown", function (event) {
      if (event.key === "Enter") { event.preventDefault(); submitPin(); }
    });
    cancel.addEventListener("click", function () { backdrop.remove(); });

    row.appendChild(cancel);
    row.appendChild(approve);
    box.appendChild(badge);
    box.appendChild(title);
    box.appendChild(body);
    box.appendChild(input);
    box.appendChild(error);
    box.appendChild(row);
    backdrop.appendChild(box);
    document.body.appendChild(backdrop);
    input.focus();
  }

  // Shows a popup confirming the transfer. Built with textContent, so the reference and names are shown as text.
  function ensurePopupStyles() {
    if (document.getElementById("fx-popup-style")) { return; }
    var style = document.createElement("style");
    style.id = "fx-popup-style";
    style.textContent = "@keyframes fx-pop{0%{opacity:0;transform:scale(.85)}100%{opacity:1;transform:scale(1)}}" +
      "@keyframes fx-glow{0%,100%{box-shadow:0 0 18px rgba(22,139,105,.45)}50%{box-shadow:0 0 42px rgba(22,139,105,.9)}}";
    document.head.appendChild(style);
  }

  function showTransferPopup(tx) {
    ensurePopupStyles();
    removePopups();
    var held = tx.status === "FLAGGED";
    var glow = held ? "rgba(183,121,31,.9)" : "rgba(22,139,105,.9)";
    var backdrop = document.createElement("div");
    backdrop.className = "fx-modal-backdrop";
    backdrop.setAttribute("style", "position:fixed;inset:0;background:rgba(15,23,42,.45);display:flex;" +
      "align-items:center;justify-content:center;z-index:9999;");
    var box = document.createElement("div");
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("style", "background:#fff;border-radius:14px;padding:28px;max-width:380px;width:90%;" +
      "animation:fx-pop .35s ease-out, fx-glow 1.6s ease-in-out infinite;border:2px solid " + glow + ";");

    var badge = document.createElement("div");
    badge.textContent = held ? "HELD FOR REVIEW" : "APPROVED";
    badge.setAttribute("style", "font-size:11px;letter-spacing:.08em;font-weight:700;color:" +
      (held ? "#b7791f" : "#168b69") + ";margin-bottom:8px;");
    var title = document.createElement("h3");
    title.textContent = held ? "Transfer received" : "Money transferred";
    title.setAttribute("style", "margin:0 0 10px;font-size:20px;");
    var body = document.createElement("p");
    body.textContent = formatPkr(tx.amount_paisa) + " to " + tx.receiver + ".";
    body.setAttribute("style", "margin:0 0 6px;font-size:15px;");
    var ref = document.createElement("p");
    ref.textContent = "Reference " + tx.reference;
    ref.setAttribute("style", "margin:0 0 20px;font-size:13px;color:#64748b;");
    var done = document.createElement("button");
    done.type = "button";
    done.textContent = "Done";
    done.setAttribute("style", "width:100%;padding:11px;border:0;border-radius:10px;background:#4f6df5;" +
      "color:#fff;font-weight:600;cursor:pointer;");
    done.addEventListener("click", function () { backdrop.remove(); });

    box.appendChild(badge);
    box.appendChild(title);
    box.appendChild(body);
    box.appendChild(ref);
    box.appendChild(done);
    backdrop.appendChild(box);
    document.body.appendChild(backdrop);
    done.focus();
  }

  function describeError(data, status) {
    if (data && typeof data === "object") {
      if (data.detail) { return String(data.detail); }
      var keys = Object.keys(data);
      if (keys.length) {
        var first = data[keys[0]];
        return keys[0] + ": " + (Array.isArray(first) ? first[0] : first);
      }
    }
    return "The request could not be completed (" + status + ").";
  }

  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!form || !form.classList || !form.classList.contains("api-form")) { return; }
    event.preventDefault();
    if (form.getAttribute("data-pin-popup") === "1" && form.dataset.pinReady !== "1") {
      openPinPopup(form, "");
      return;
    }
    form.dataset.pinReady = "";

    var method = form.getAttribute("data-method") || "POST";
    var headers = { "X-CSRFToken": getCookie("csrftoken") };
    var body;
    var hasFile = form.querySelector('input[type="file"]');

    if (hasFile) {
      body = new FormData(form);
    } else {
      var data = {};
      form.querySelectorAll("input[name], select[name], textarea[name]").forEach(function (field) {
        var value = field.value;
        if (value === "") { return; }
        if (field.name.slice(-4) === "_pkr") {
          data[field.name.slice(0, -4) + "_paisa"] = Math.round(parseFloat(value) * 100);
        } else {
          data[field.name] = value;
        }
      });
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(data);
    }

    feedback(form, "Working...", true);
    fetch(form.getAttribute("action"), {
      method: method, headers: headers, body: body, credentials: "same-origin"
    }).then(function (res) {
      return res.text().then(function (text) {
        var parsed = null;
        try { parsed = JSON.parse(text); } catch (e) { parsed = null; }
        if (res.ok) {
          var message = form.getAttribute("data-success") || "Saved.";
          if (parsed && parsed.reference) {
            message = transferMessage(parsed);
            addLogRow(form, parsed);
            showTransferPopup(parsed);
          }
          feedback(form, message, true);
          if (form.getAttribute("data-reload") === "1") {
            setTimeout(function () { window.location.reload(); }, 700);
          }
        } else {
          var errText = describeError(parsed, res.status);
          feedback(form, errText, false);
          if (form.getAttribute("data-pin-popup") === "1") { openPinPopup(form, errText); }
        }
      });
    }).catch(function () {
      feedback(form, "The request could not be completed. Check your connection and try again.", false);
    });
  });
})();
