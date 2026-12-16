async function loadCustomerDashboard() {
  const walletRoot = document.getElementById("wallets-root");
  const transactionBody = document.getElementById("transactions-body");
  if (!walletRoot || !transactionBody) return;

  try {
    const [walletResponse, transactionResponse] = await Promise.all([
      fetch("/api/wallets/me", { credentials: "same-origin", headers: { "Accept": "application/json" } }),
      fetch("/api/transactions", { credentials: "same-origin", headers: { "Accept": "application/json" } })
    ]);
    if (!walletResponse.ok || !transactionResponse.ok) throw new Error("API request failed");
    const wallets = await walletResponse.json();
    const transactions = await transactionResponse.json();

    walletRoot.replaceChildren();
    if (!wallets.length) {
      const empty = document.createElement("div");
      empty.className = "col-12";
      empty.textContent = "No wallet is associated with this account yet.";
      walletRoot.append(empty);
    }
    wallets.forEach((wallet) => {
      const col = document.createElement("div");
      col.className = "col-md-6";
      const card = document.createElement("div");
      card.className = "balance-card";
      const label = document.createElement("div");
      label.className = "small opacity-75";
      label.textContent = `AVAILABLE BALANCE · ${wallet.currency}`;
      const balance = document.createElement("div");
      balance.className = "display-5 fw-bold mt-2";
      balance.textContent = wallet.balance;
      const meta = document.createElement("div");
      meta.className = "small opacity-75 mt-2";
      meta.textContent = `Wallet ${wallet.id} · ${wallet.status}`;
      card.append(label, balance, meta);
      col.append(card);
      walletRoot.append(col);
    });

    transactionBody.replaceChildren();
    transactions.slice(0, 8).forEach((tx) => {
      const tr = document.createElement("tr");
      [tx.reference, tx.sender, tx.receiver, tx.amount, tx.status,
       new Date(tx.created_at).toLocaleString()].forEach((value) => {
        const td = document.createElement("td");
        td.textContent = value ?? "";
        tr.append(td);
      });
      transactionBody.append(tr);
    });
    if (!transactions.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 6;
      td.className = "text-secondary";
      td.textContent = "No transactions yet.";
      tr.append(td);
      transactionBody.append(tr);
    }
  } catch (error) {
    console.warn("FINTRIX dashboard API refresh failed; server-rendered data remains visible.", error);
  }
}
document.addEventListener("DOMContentLoaded", loadCustomerDashboard);
